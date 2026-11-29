"""Desktop entry point. No audio/text logging or background network activity."""

from __future__ import annotations

import os
import sys


def main() -> None:
    # Set before loading any inference runtime or Hugging Face dependencies.
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["DO_NOT_TRACK"] = "1"
    if "--transcribe" in sys.argv:
        from quiettype.cli import run

        sys.exit(run(sys.argv[1:]))
    from PySide6.QtCore import QLockFile
    from PySide6.QtWidgets import QApplication, QMessageBox

    from quiettype.storage import config_dir
    from quiettype.theme import STYLE
    from quiettype.ui import MainWindow, app_icon

    app = QApplication(sys.argv)
    app.setApplicationName("QuietType")
    app.setOrganizationName("QuietType")
    app.setWindowIcon(app_icon())
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    directory = config_dir()
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError:
        QMessageBox.critical(None, "QuietType", "Cannot open the local configuration folder.")
        return
    lock = QLockFile(str(directory / "quiettype.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        QMessageBox.information(
            None,
            "QuietType is already open",
            "Close the other QuietType window before starting another session.",
        )
        return
    window = MainWindow()
    window.show()
    result = app.exec()
    lock.unlock()
    sys.exit(result)


if __name__ == "__main__":
    main()
