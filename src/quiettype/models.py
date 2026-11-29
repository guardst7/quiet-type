"""The only application module allowed to access the network.

Downloads occur only after an explicit button click. Speech inference is always local.
Every model file has a pinned source revision and a SHA-256 checksum.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tarfile
import tempfile
import threading
import urllib.request
from pathlib import Path

from quiettype.storage import data_dir

MANIFEST = json.loads(Path(__file__).with_name("model-manifest.json").read_text())
SEGMENTATION = {
    "name": "segmentation.tar.bz2",
    "url": "https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-segmentation-models/sherpa-onnx-pyannote-segmentation-3-0.tar.bz2",
    "sha256": "24615ee884c897d9d2ba09bb4d30da6bb1b15e685065962db5b02e76e4996488",
    "size": 6958444,
}
EMBEDDING = {
    "name": "embedding.onnx",
    "url": "https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/nemo_en_titanet_small.onnx",
    "sha256": "ad4a1802485d8b34c722d2a9d04249662f2ece5d28a7a039063ca22f515a789e",
    "size": 40257283,
}


class Cancelled(Exception):
    pass


def check_cancel(cancel: threading.Event) -> None:
    if cancel.is_set():
        raise Cancelled()


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def download_file(spec: dict, folder: Path, cancel: threading.Event, progress) -> Path:
    target = folder / spec["name"]
    request = urllib.request.Request(spec["url"], headers={"User-Agent": "QuietType/0.1"})
    size = 0
    checksum = hashlib.sha256()
    with urllib.request.urlopen(request, timeout=30) as response, target.open("wb") as out:
        if not response.url.startswith("https://"):
            raise ValueError("The model server redirected to an insecure connection.")
        while True:
            check_cancel(cancel)
            block = response.read(256 * 1024)
            if not block:
                break
            size += len(block)
            if size > spec["size"]:
                raise ValueError("Model size did not match the trusted manifest.")
            checksum.update(block)
            out.write(block)
            progress(len(block))
    if size != spec["size"] or checksum.hexdigest() != spec["sha256"]:
        raise ValueError("Model verification failed. Please retry the download.")
    return target


class ModelStore:
    def __init__(self, root: Path | None = None) -> None:
        self.root = root or data_dir() / "models"

    def path(self, name: str) -> Path:
        if name not in {*MANIFEST, "speakers"}:
            raise ValueError("Unknown model")
        return self.root / name

    def ready(self, name: str) -> bool:
        folder = self.path(name)
        try:
            if name == "speakers":
                files = json.loads((folder / ".verified.json").read_text())
                if set(files) != {"segmentation.onnx", "embedding.onnx"}:
                    return False
                return all((folder / f).stat().st_size == info["size"] for f, info in files.items())
            return (
                all(
                    (folder / f["name"]).stat().st_size == f["size"]
                    for f in MANIFEST[name]["files"]
                )
                and (folder / ".verified.json").exists()
            )
        except (OSError, ValueError, TypeError, KeyError):
            return False

    def verify(self, name: str) -> None:
        if not self.ready(name):
            raise ValueError("Install the speech model from Settings before starting.")
        folder = self.path(name)
        if name == "speakers":
            expected = json.loads((folder / ".verified.json").read_text())
        else:
            expected = {f["name"]: f for f in MANIFEST[name]["files"]}
        for filename, spec in expected.items():
            if digest(folder / filename) != spec["sha256"]:
                raise ValueError("A model file is damaged. Reinstall it from Settings.")

    def install(self, name: str, cancel: threading.Event, progress) -> None:
        destination = self.path(name)
        self.root.mkdir(parents=True, exist_ok=True)
        specs = [SEGMENTATION, EMBEDDING] if name == "speakers" else MANIFEST[name]["files"]
        total = sum(s["size"] for s in specs)
        if shutil.disk_usage(self.root).free < total * 2 + 50_000_000:
            raise OSError("Not enough free disk space to safely install this model.")
        downloaded = 0

        def tick(count):
            nonlocal downloaded
            downloaded += count
            progress(downloaded, total)

        with tempfile.TemporaryDirectory(prefix=".download-", dir=self.root) as staging:
            folder = Path(staging)
            for spec in specs:
                download_file(spec, folder, cancel, tick)
            if name == "speakers":
                # Read a single known regular file. Never extract archive paths to disk.
                with tarfile.open(folder / SEGMENTATION["name"], "r:bz2") as archive:
                    member = archive.getmember("sherpa-onnx-pyannote-segmentation-3-0/model.onnx")
                    if not member.isfile() or member.size > 100_000_000:
                        raise ValueError("Unexpected segmentation archive.")
                    with (
                        archive.extractfile(member) as source,
                        (folder / "segmentation.onnx").open("wb") as out,
                    ):
                        shutil.copyfileobj(source, out)
                (folder / SEGMENTATION["name"]).unlink()
            verified = {
                p.name: {"sha256": digest(p), "size": p.stat().st_size}
                for p in folder.iterdir()
                if p.is_file()
            }
            (folder / ".verified.json").write_text(json.dumps(verified), encoding="utf-8")
            check_cancel(cancel)
            # Keep the previous working copy if a replacement download fails.
            backup = self.root / f".{name}.previous"
            if backup.exists():
                shutil.rmtree(backup)
            if destination.exists():
                os.replace(destination, backup)
            try:
                os.replace(folder, destination)
            except OSError:
                if backup.exists():
                    os.replace(backup, destination)
                raise
            # TemporaryDirectory tolerates a directory moved out of its original path.
            if backup.exists():
                shutil.rmtree(backup)
