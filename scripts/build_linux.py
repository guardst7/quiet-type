"""Assemble a self-contained amd64 .deb on Windows or Linux.

No Linux code is executed during cross-assembly. Native Mint validation is still
required. Python runtime and wheel hashes are written into the build manifest.
"""

from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import io
import json
import tarfile
import time
import zipfile
from pathlib import Path, PurePosixPath

RUNTIME_SHA256 = "b56ceb4fc1d8f0c49b7bd4dc91cd176bad7b86a88b9fc509bae6b10b3ee36692"
RUNTIME_URL = "https://github.com/astral-sh/python-build-standalone/releases/download/20261124/cpython-3.13.18%2B20261124-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz"


def sha256(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def add_bytes(archive, name, data, mode=0o644):
    info = tarfile.TarInfo(name)
    info.size = len(data)
    info.mode = mode
    info.mtime = 0
    info.uid = info.gid = 0
    info.uname = info.gname = "root"
    archive.addfile(info, io.BytesIO(data))


def wheel_files(wheel):
    with zipfile.ZipFile(wheel) as archive:
        records = [name for name in archive.namelist() if name.endswith(".dist-info/RECORD")]
        if len(records) != 1:
            raise ValueError(f"Invalid wheel metadata: {wheel}")
        for name, signature, size in csv.reader(io.StringIO(archive.read(records[0]).decode())):
            path = PurePosixPath(name)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("Unsafe wheel path")
            data = archive.read(name)
            if signature:
                algorithm, expected = signature.split("=", 1)
                actual = (
                    base64.urlsafe_b64encode(hashlib.new(algorithm, data).digest())
                    .rstrip(b"=")
                    .decode()
                )
                if actual != expected or len(data) != int(size):
                    raise ValueError(f"Wheel checksum failed: {wheel.name}/{name}")
            if path.parts[0].endswith(".data"):
                if path.parts[1] not in {"purelib", "platlib"}:
                    continue  # Entry-point scripts aren't used by the launcher.
                name = str(PurePosixPath(*path.parts[2:]))
            if name.endswith(".pyc") or "/__pycache__/" in name:
                continue
            yield name, data


def build(runtime: Path, wheels: Path, output: Path):
    project = Path(__file__).resolve().parents[1]
    output.mkdir(parents=True, exist_ok=True)
    if sha256(runtime) != RUNTIME_SHA256:
        raise ValueError("CPython runtime hash mismatch")
    wheel_paths = sorted(wheels.glob("*.whl"))
    if len(wheel_paths) < 20:
        raise ValueError("Download the complete Linux runtime wheel closure first")
    manifest = {
        "runtime": {"url": RUNTIME_URL, "sha256": RUNTIME_SHA256},
        "wheels": {p.name: sha256(p) for p in wheel_paths},
        "native_validation": "pending on Linux Mint",
        "version": "0.1.0",
    }
    data_path = output / "linux-data.tar.gz"
    with tarfile.open(data_path, "w:gz", compresslevel=5, format=tarfile.PAX_FORMAT) as archive:
        with tarfile.open(runtime, "r:gz") as source:
            for member in source:
                original = PurePosixPath(member.name)
                if (
                    original.is_absolute()
                    or ".." in original.parts
                    or original.parts[0] != "python"
                ):
                    raise ValueError("Unsafe runtime path")
                member.name = "opt/quiettype/runtime/" + str(PurePosixPath(*original.parts[1:]))
                member.uid = member.gid = 0
                member.uname = member.gname = "root"
                if member.issym() or member.islnk():
                    if member.linkname.startswith("/"):
                        raise ValueError("Unexpected absolute runtime symlink")
                archive.addfile(member, source.extractfile(member) if member.isfile() else None)
        for wheel in wheel_paths:
            if "win_amd64" in wheel.name or "macosx" in wheel.name:
                raise ValueError("Non-Linux wheel in Linux package")
            for name, content in wheel_files(wheel):
                add_bytes(
                    archive,
                    "opt/quiettype/packages/" + name,
                    content,
                    0o755 if ".so" in name else 0o644,
                )
        for path in (project / "src/quiettype").rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                add_bytes(
                    archive,
                    "opt/quiettype/packages/quiettype/"
                    + path.relative_to(project / "src/quiettype").as_posix(),
                    path.read_bytes(),
                )
        launcher = b"""#!/bin/sh
set -eu
APP_DIR=/opt/quiettype
export PYTHONNOUSERSITE=1
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$APP_DIR/packages"
export HF_HUB_OFFLINE=1
export HF_HUB_DISABLE_TELEMETRY=1
export DO_NOT_TRACK=1
exec "$APP_DIR/runtime/bin/python3.13" -m quiettype "$@"
"""
        add_bytes(archive, "opt/quiettype/quiettype", launcher, 0o755)
        link = tarfile.TarInfo("usr/bin/quiettype")
        link.type = tarfile.SYMTYPE
        link.linkname = "/opt/quiettype/quiettype"
        link.mode = 0o755
        archive.addfile(link)
        add_bytes(
            archive,
            "usr/share/applications/quiettype.desktop",
            (project / "packaging/quiettype.desktop").read_bytes(),
        )
        add_bytes(
            archive,
            "usr/share/icons/hicolor/scalable/apps/quiettype.svg",
            (project / "packaging/quiettype.svg").read_bytes(),
        )
        for filename in ["README.md", "LICENSE", "THIRD_PARTY_NOTICES.md"]:
            add_bytes(
                archive, "usr/share/doc/quiettype/" + filename, (project / filename).read_bytes()
            )
        add_bytes(
            archive,
            "usr/share/doc/quiettype/build-manifest.json",
            json.dumps(manifest, indent=2).encode(),
        )
    control = io.BytesIO()
    with tarfile.open(fileobj=control, mode="w:gz", format=tarfile.USTAR_FORMAT) as archive:
        add_bytes(
            archive,
            "control",
            b"""Package: quiettype
Version: 0.1.0
Architecture: amd64
Maintainer: QuietType contributors
Section: sound
Priority: optional
Depends: libc6 (>= 2.34), libpulse0, libglib2.0-0, libgl1, libegl1, libxcb1, libxcb-cursor0, libxcb-icccm4, libxcb-image0, libxcb-keysyms1, libxcb-render-util0, libxcb-xkb1, libxkbcommon-x11-0, libdbus-1-3, xdotool
Description: Private offline English dictation and transcription
 Self-contained Python and speech runtime. Models download once from Settings.
 Cross-app dictation requires an X11 session. No audio is sent to a server.
""",
        )
    package = output / "QuietType-0.1.0-Linux-amd64.deb"
    with package.open("wb") as stream:
        stream.write(b"!<arch>\n")
        for name, payload in [
            ("debian-binary", b"2.0\n"),
            ("control.tar.gz", control.getvalue()),
            ("data.tar.gz", None),
        ]:
            size = len(payload) if payload is not None else data_path.stat().st_size
            header = f"{name + '/':<16}{0:<12}{0:<6}{0:<6}{'100644':<8}{size:<10}`\n".encode(
                "ascii"
            )
            assert len(header) == 60
            stream.write(header)
            if payload is not None:
                stream.write(payload)
            else:
                with data_path.open("rb") as source:
                    for block in iter(lambda: source.read(1024 * 1024), b""):
                        stream.write(block)
            if size % 2:
                stream.write(b"\n")
    data_path.unlink()
    (output / "linux-build-manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"Built {package} ({package.stat().st_size / 1e6:.1f} MB)", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--wheels", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("dist"))
    args = parser.parse_args()
    started = time.monotonic()
    build(args.runtime, args.wheels, args.output)
    print(f"Elapsed: {time.monotonic() - started:.1f} seconds")
