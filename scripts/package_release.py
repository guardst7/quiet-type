"""Create and verify source/portable ZIPs, then checksum the distributable artifacts."""

from __future__ import annotations

import argparse
import hashlib
import os
import tempfile
import zipfile
from pathlib import Path

VERSION = "0.1.0"
EXCLUDED = {".git", ".pytest_cache", ".ruff_cache", "__pycache__", ".venv", "build", "dist"}


def maintained_files(root: Path):
    for current, folders, files in os.walk(root):
        folders[:] = sorted(d for d in folders if d not in EXCLUDED and not d.endswith(".egg-info"))
        for name in sorted(files):
            if name.endswith((".pyc", ".pyo")):
                continue
            yield Path(current) / name


def create_zip(destination: Path, files, root: Path, scratch: Path, extra=None):
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="zip-", dir=scratch) as folder:
        temporary = Path(folder) / destination.name
        with zipfile.ZipFile(
            temporary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6
        ) as archive:
            for path in files:
                archive.write(path, "QuietType/" + path.relative_to(root).as_posix())
            if extra:
                for name, content in extra.items():
                    archive.writestr("QuietType/" + name, content)
        with zipfile.ZipFile(temporary) as archive:
            failed = archive.testzip()
            if failed:
                raise ValueError(f"Corrupt ZIP member: {failed}")
            if any(
                Path(name).is_absolute() or ".." in Path(name).parts for name in archive.namelist()
            ):
                raise ValueError("Unsafe ZIP path")
        os.replace(temporary, destination)
    print(
        f"Verified {destination.name} · {destination.stat().st_size / 1_000_000:.1f} MB", flush=True
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--source-only", action="store_true")
    args = parser.parse_args()
    project = Path(__file__).resolve().parents[1]
    args.output.mkdir(parents=True, exist_ok=True)
    source = args.output / f"QuietType-{VERSION}-Source.zip"
    create_zip(source, maintained_files(project), project, args.scratch)
    with zipfile.ZipFile(source) as archive:
        for required in [
            "pyproject.toml",
            "MANIFEST.in",
            "src/quiettype/app.py",
            "src/quiettype/assets/Inter.ttf",
            "packaging/windows.iss",
            "scripts/build_linux.py",
            "docs/VALIDATION.md",
        ]:
            assert "QuietType/" + required in archive.namelist(), required
    portable = args.output / f"QuietType-{VERSION}-Windows-Portable.zip"
    if not args.source_only:
        bundle = project / "dist/QuietType"
        if not (bundle / "QuietType.exe").is_file():
            raise ValueError("Build the Windows directory bundle first")
        guide = (
            "QuietType 0.1.0\n\nExtract the ENTIRE folder before opening QuietType.exe.\n"
            "Keep _internal beside QuietType.exe. Python is bundled.\n"
            "Open Settings and download Base once (about 148 MB). Speech then works offline.\n"
            "Click Activate, then switch to a text field during the five-second countdown.\n"
            "Click Full app for recording, imports and saving. Open Commands for the guide.\n\n"
            "Release candidate: unsigned. Native Linux and broad hardware/app acceptance remain pending.\n"
        )
        create_zip(
            portable,
            (p for p in sorted(bundle.rglob("*")) if p.is_file()),
            bundle,
            args.scratch,
            extra={"START_HERE.txt": guide},
        )
        with zipfile.ZipFile(portable) as archive:
            for required in [
                "QuietType/QuietType.exe",
                "QuietType/_internal/quiettype/assets/Inter.ttf",
            ]:
                assert required in archive.namelist(), required
    artifacts = [
        args.output / f"QuietType-{VERSION}-Windows-Setup.exe",
        args.output / f"QuietType-{VERSION}-Windows-Portable.zip",
        args.output / f"QuietType-{VERSION}-Linux-amd64.deb",
        source,
    ]
    lines = []
    for artifact in artifacts:
        if not artifact.is_file():
            raise ValueError(f"Missing release artifact: {artifact.name}")
        checksum = hashlib.sha256()
        with artifact.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                checksum.update(block)
        lines.append(checksum.hexdigest() + "  " + artifact.name)
    (args.output / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Wrote SHA256SUMS.txt for four distributables", flush=True)


if __name__ == "__main__":
    main()
