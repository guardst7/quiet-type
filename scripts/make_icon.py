"""Generate an ICO from our own code-native branding; no external art dependency."""

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QSize
from PySide6.QtWidgets import QApplication

from quiettype.ui import app_icon

app = QApplication([])
path = Path(__file__).resolve().parents[1] / "packaging/quiettype.ico"
if not app_icon().pixmap(QSize(128, 128)).save(str(path), "ICO"):
    raise RuntimeError("ICO generation failed")
