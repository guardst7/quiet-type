from quiettype.models import ModelStore
from quiettype.storage import Settings
from quiettype.ui import HelpDialog, MainWindow, SettingsDialog


def test_main_window_paints_all_visible_controls(qtbot, tmp_path):
    window = MainWindow(Settings(), ModelStore(tmp_path))
    qtbot.addWidget(window)
    window.show()
    qtbot.waitExposed(window)
    window.meter.level = 0.05
    window.meter.repaint()
    assert not window.grab().isNull()
    window.set_compact(False)
    window.tabs.setCurrentIndex(1)
    window.preview_toggle.setChecked(True)
    assert not window.grab().isNull()


def test_help_and_settings_render(qtbot, tmp_path, monkeypatch):
    monkeypatch.setattr("quiettype.ui.devices", lambda: ([], []))
    for dialog in [HelpDialog(), SettingsDialog(Settings(), ModelStore(tmp_path))]:
        qtbot.addWidget(dialog)
        dialog.show()
        qtbot.waitExposed(dialog)
        assert not dialog.grab().isNull()
        dialog.close()
