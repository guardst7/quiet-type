"""Inspect a .deb without executing Linux binaries or extracting files."""

import argparse
import io
import tarfile
from pathlib import Path


def verify(path: Path, source: Path):
    members = {}
    with path.open("rb") as stream:
        assert stream.read(8) == b"!<arch>\n"
        while header := stream.read(60):
            assert len(header) == 60 and header[-2:] == b"`\n"
            name = header[:16].decode().strip().rstrip("/")
            size = int(header[48:58])
            members[name] = stream.read(size)
            if size % 2:
                stream.read(1)
    assert members["debian-binary"] == b"2.0\n"
    with tarfile.open(fileobj=io.BytesIO(members["control.tar.gz"]), mode="r:gz") as archive:
        control = archive.extractfile("control").read().decode()
        assert "Architecture: amd64" in control and "xdotool" in control
    with tarfile.open(fileobj=io.BytesIO(members["data.tar.gz"]), mode="r:gz") as archive:
        names = set(archive.getnames())
        for name in [
            "opt/quiettype/quiettype",
            "opt/quiettype/runtime/bin/python3.13",
            "opt/quiettype/packages/quiettype/app.py",
            "opt/quiettype/packages/quiettype/assets/Inter.ttf",
            "usr/share/applications/quiettype.desktop",
        ]:
            assert name in names, name
        assert archive.extractfile("opt/quiettype/runtime/bin/python3.13").read(4) == b"\x7fELF"
        assert not any(name.endswith(".pyd") or "win_amd64" in name for name in names)
        for file in (source / "src/quiettype").rglob("*"):
            if file.is_file() and "__pycache__" not in file.parts:
                archived = (
                    "opt/quiettype/packages/quiettype/"
                    + file.relative_to(source / "src/quiettype").as_posix()
                )
                assert archive.extractfile(archived).read() == file.read_bytes(), archived
        assert archive.getmember("opt/quiettype/quiettype").mode & 0o111
        print(
            f"Verified Debian structure, Linux ELF runtime, current source/font, desktop launcher and {len(names)} archive entries."
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("package", type=Path)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    verify(args.package, args.source)
