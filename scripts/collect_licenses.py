"""Preserve the exact installed runtime packages' supplied license notices."""

from importlib.metadata import distribution
from pathlib import Path

root = Path(__file__).resolve().parents[1]
destination = root / "packaging/licenses"
for line in (root / "requirements.lock").read_text().splitlines():
    if not line or line.startswith("#"):
        continue
    name = line.split("==")[0]
    package = distribution(name)
    output = destination / name
    output.mkdir(parents=True, exist_ok=True)
    metadata = package.metadata
    summary = f"{name} {package.version}\nLicense: {metadata.get('License-Expression') or metadata.get('License', '')}\n"
    summary += "\n".join(metadata.get_all("Project-URL", [])) + "\n"
    (output / "METADATA-LICENSE.txt").write_text(summary, encoding="utf-8")
    for file in package.files or []:
        if any(
            part.lower() in {"license", "licenses", "copying", "copyright"} for part in file.parts
        ) or file.name.lower().startswith(("license", "copying", "notice")):
            source = Path(package.locate_file(file))
            if source.is_file() and ".." not in file.parts:
                target = output / str(file)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(source.read_bytes())
print(f"Collected runtime license notices into {destination}")
