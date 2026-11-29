# Build with: python -m PyInstaller packaging/quiettype.spec --noconfirm
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, copy_metadata

root = Path(SPECPATH).parent
datas = [(str(root / "src/quiettype/model-manifest.json"), "quiettype")]
datas += [(str(root / "src/quiettype/assets"), "quiettype/assets")]
datas += [(str(root / "packaging/licenses"), "licenses")]
binaries = []
hiddenimports = ["quiettype.cli", "quiettype.app"]
for package in ["faster_whisper", "ctranslate2", "onnxruntime", "soundcard", "sherpa_onnx", "tokenizers"]:
    d, b, h = collect_all(package)
    datas += d
    binaries += b
    hiddenimports += h
for package in ["faster-whisper", "sherpa-onnx", "sherpa-onnx-core", "SoundCard", "python-docx", "PySide6-Essentials", "shiboken6", "av", "numpy", "scipy", "tokenizers", "ctranslate2", "onnxruntime"]:
    datas += copy_metadata(package)
datas += [(str(root / "LICENSE"), "."), (str(root / "THIRD_PARTY_NOTICES.md"), ".")]
a = Analysis(
    [str(root / "src/quiettype/__main__.py")],
    pathex=[str(root / "src")], binaries=binaries, datas=datas,
    hiddenimports=hiddenimports,
    excludes=["PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtPdf", "pytest", "IPython", "matplotlib", "tkinter"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True,
    name="QuietType", debug=False, strip=False, upx=False, console=False,
    icon=str(root / "packaging/quiettype.ico"),
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="QuietType")
