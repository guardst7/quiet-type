"""Accessible, keyboard-navigable Qt desktop interface."""

from __future__ import annotations

import os
import platform
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from quiettype import __version__
from quiettype.audio import Recording, devices
from quiettype.domain import Transcript
from quiettype.engine import Engine
from quiettype.injection import InjectionError, Target, support_error
from quiettype.jobs import DownloadJob, SessionJob
from quiettype.models import MANIFEST, ModelStore
from quiettype.storage import Settings, data_dir, export_transcript
from quiettype.theme import HELP, install_font


def app_icon() -> QIcon:
    pixmap = QPixmap(128, 128)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor("#a4edd1"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(4, 4, 120, 120, 28, 28)
    pen = QPen(QColor("#12362c"), 9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    for x, half in [(36, 12), (54, 27), (72, 35), (90, 18)]:
        painter.drawLine(x, 64 - half, x, 64 + half)
    painter.end()
    return QIcon(pixmap)


def label(text: str, name: str = "", wrap: bool = False) -> QLabel:
    widget = QLabel(text)
    widget.setObjectName(name)
    widget.setWordWrap(wrap)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    return widget


class Meter(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.level = 0.0
        self.setFixedHeight(42)
        self.setAccessibleName("Microphone level")

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        count = 45
        width = self.width()
        for i in range(count):
            active = i / count < min(1, self.level * 12)
            painter.setPen(
                QPen(
                    QColor("#a4edd1" if active else "#2e4241"),
                    3,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                )
            )
            height = 5 + (i % 5) * 3
            x = int((i + 0.5) * width / count)
            painter.drawLine(x, 21 - height // 2, x, 21 + height // 2)


class HelpDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("QuietType · Voice commands & guide")
        self.resize(700, 650)
        layout = QVBoxLayout(self)
        browser = QTextBrowser()
        browser.setOpenExternalLinks(False)
        browser.setHtml(HELP)
        browser.setAccessibleName("QuietType user guide and voice commands")
        layout.addWidget(browser)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class SettingsDialog(QDialog):
    def __init__(self, settings: Settings, store: ModelStore, parent=None) -> None:
        super().__init__(parent)
        self.settings = settings
        self.store = store
        self.download: DownloadJob | None = None
        self.closing = False
        self.setWindowTitle("QuietType · Settings")
        self.resize(610, 660)
        root = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        layout = QVBoxLayout(content)
        scroll.setWidget(content)
        root.addWidget(scroll)
        layout.addWidget(label("Your voice. Your computer.", "hero"))
        layout.addWidget(
            label(
                "Download recognition files once. After setup, speech works offline.\nAudio is never uploaded. No account or subscription.",
                "muted",
                True,
            )
        )

        models = QGroupBox("Offline speech model")
        model_layout = QVBoxLayout(models)
        self.model = QComboBox()
        for key, title in [
            ("tiny.en", "Tiny · fastest"),
            ("base.en", "Base · recommended"),
            ("small.en", "Small · higher accuracy, slower"),
        ]:
            size = sum(f["size"] for f in MANIFEST[key]["files"]) / 1_000_000
            self.model.addItem(f"{title} · {size:.0f} MB", key)
        self.model.setCurrentIndex(self.model.findData(settings.model))
        self.model.setAccessibleName("Speech model")
        model_layout.addWidget(self.model)
        self.model_state = label("", "muted", True)
        model_layout.addWidget(self.model_state)
        self.install = QPushButton("Download selected model")
        self.install.clicked.connect(lambda: self.begin_download(self.model.currentData()))
        self.model.currentIndexChanged.connect(self.refresh)
        model_layout.addWidget(self.install)
        self.install_speakers = QPushButton("Download speaker labels · 47 MB")
        self.install_speakers.clicked.connect(lambda: self.begin_download("speakers"))
        model_layout.addWidget(self.install_speakers)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.hide()
        model_layout.addWidget(self.progress)
        self.cancel_download = QPushButton("Cancel download")
        self.cancel_download.clicked.connect(self.abort_download)
        self.cancel_download.hide()
        model_layout.addWidget(self.cancel_download)
        self.download_status = label("", "muted", True)
        model_layout.addWidget(self.download_status)
        layout.addWidget(models)

        audio = QGroupBox("Audio devices")
        form = QFormLayout(audio)
        self.mic = QComboBox()
        self.output = QComboBox()
        self.mic.addItem("System default microphone", "")
        self.output.addItem("System default output", "")
        self.mic.setAccessibleName("Microphone")
        self.output.setAccessibleName("Computer audio output")
        try:
            microphones, speakers = devices()
            for device in microphones:
                self.mic.addItem(device.name, device.id)
            for device in speakers:
                self.output.addItem(device.name, device.id)
        except Exception:
            form.addRow(
                label("Devices unavailable. Check OS audio permissions and drivers.", "muted", True)
            )
        for combo, value in [(self.mic, settings.microphone), (self.output, settings.speaker)]:
            index = combo.findData(value)
            combo.setCurrentIndex(max(0, index))
        form.addRow("Microphone", self.mic)
        form.addRow("Computer audio", self.output)
        self.sensitivity = QSlider(Qt.Orientation.Horizontal)
        self.sensitivity.setRange(1, 50)
        self.sensitivity.setValue(round(settings.threshold * 1000))
        self.sensitivity.setAccessibleName("Speech detection threshold, lower for quieter voices")
        form.addRow("Threshold · lower for quiet voices", self.sensitivity)
        layout.addWidget(audio)

        options = QGroupBox("Dictation & memory")
        options_layout = QVBoxLayout(options)
        self.fillers = QCheckBox("Remove fillers: um, uh, erm")
        self.fillers.setChecked(settings.remove_fillers)
        self.commands = QCheckBox("Enable voice commands · start with “command”")
        self.commands.setChecked(settings.voice_commands)
        self.top = QCheckBox("Keep the small window on top")
        self.top.setChecked(settings.always_on_top)
        for checkbox in [self.fillers, self.commands, self.top]:
            options_layout.addWidget(checkbox)
        duration = QHBoxLayout()
        duration.addWidget(label("Maximum recording/import length"))
        self.minutes = QSpinBox()
        self.minutes.setRange(5, 180)
        self.minutes.setSuffix(" minutes")
        self.minutes.setValue(settings.max_record_minutes)
        duration.addWidget(self.minutes)
        options_layout.addLayout(duration)
        layout.addWidget(options)

        diagnostics = QPushButton("Diagnostics")
        diagnostics.clicked.connect(self.diagnostics)
        layout.addWidget(diagnostics)
        layout.addWidget(
            label(
                f"Models stored in:\n{data_dir() / 'models'}\nNo transcript history or audio logs are kept.",
                "muted",
                True,
            )
        )
        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        root.addWidget(self.buttons)
        self.refresh()

    def refresh(self) -> None:
        ready = self.store.ready(self.model.currentData())
        self.model_state.setText(
            "Installed · ready for offline use"
            if ready
            else "Not installed · download this model to get started"
        )
        self.install.setText("Reinstall selected model" if ready else "Download selected model")
        self.install_speakers.setText(
            "Reinstall speaker-label models · 47 MB"
            if self.store.ready("speakers")
            else "Download speaker labels · 47 MB"
        )

    def begin_download(self, name: str) -> None:
        if self.download and self.download.isRunning():
            return
        self.download = DownloadJob(self.store, name, self)
        self.download.progress.connect(
            lambda done, total: self.progress.setValue(round(100 * done / max(1, total)))
        )
        self.download.outcome.connect(self.download_status.setText)
        self.download.finished.connect(self.download_finished)
        self.progress.setValue(0)
        self.progress.show()
        self.cancel_download.show()
        self.download_status.setText("Downloading recognition files only · your audio stays local")
        for widget in [self.install, self.install_speakers, self.model, self.buttons]:
            widget.setEnabled(False)
        self.download.start()

    def abort_download(self) -> None:
        if self.download:
            self.download.cancel.set()
            self.download_status.setText("Cancelling after the current network read…")

    def download_finished(self) -> None:
        for widget in [self.install, self.install_speakers, self.model, self.buttons]:
            widget.setEnabled(True)
        self.cancel_download.hide()
        self.refresh()
        if self.closing:
            super().reject()

    def diagnostics(self) -> None:
        text = (
            f"QuietType {__version__}\n{platform.system()} {platform.release()} · {platform.machine()}\n"
            f"CPU threads: {os.cpu_count()}\nPython {platform.python_version()}\n"
            f"Cross-app dictation: {support_error() or 'available'}\n"
            f"Model: {self.model.currentData()}\n"
            "Inference: CPU int8 · no cloud services\nNo transcript content is included."
        )
        QMessageBox.information(self, "Diagnostics", text)

    def accept(self) -> None:
        if self.download and self.download.isRunning():
            return
        self.settings.model = self.model.currentData()
        self.settings.microphone = self.mic.currentData()
        self.settings.speaker = self.output.currentData()
        self.settings.threshold = self.sensitivity.value() / 1000
        self.settings.remove_fillers = self.fillers.isChecked()
        self.settings.voice_commands = self.commands.isChecked()
        self.settings.always_on_top = self.top.isChecked()
        self.settings.max_record_minutes = self.minutes.value()
        try:
            self.settings.save()
        except OSError as exc:
            QMessageBox.warning(self, "Settings could not be saved", str(exc))
            return
        super().accept()

    def reject(self) -> None:
        if self.download and self.download.isRunning():
            self.closing = True
            self.abort_download()
            return
        super().reject()

    def closeEvent(self, event) -> None:
        if self.download and self.download.isRunning():
            event.ignore()
            self.reject()
        else:
            super().closeEvent(event)


class MainWindow(QMainWindow):
    def __init__(self, settings: Settings | None = None, store: ModelStore | None = None) -> None:
        super().__init__()
        install_font()
        self.settings = settings or Settings.load()
        self.store = store or ModelStore()
        self.engine = Engine(self.store)
        self.job: SessionJob | None = None
        self.target: Target | None = None
        self.armed = False
        self.countdown = 0
        self.processing = False
        self.transcript = Transcript()
        self.recording = Recording()
        self.dirty = False
        self.saved_text = False
        self.saved_audio = False
        self.pending_close = False
        self.live_rendered = ""
        self.delivery_note = ""
        self.compact = False
        self.setWindowTitle("QuietType · Offline speech to text")
        self.setWindowIcon(app_icon())
        self.setMinimumWidth(510)
        self.resize(550, 500)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, self.settings.always_on_top)
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(12)

        header = QHBoxLayout()
        header.addWidget(label("quiettype", "brand"))
        header.addStretch()
        self.help_button = QPushButton("Voice commands")
        self.help_button.setObjectName("flat")
        self.help_button.clicked.connect(self.open_help)
        header.addWidget(self.help_button)
        self.settings_button = QPushButton("Settings")
        self.settings_button.setObjectName("flat")
        self.settings_button.clicked.connect(self.open_settings)
        header.addWidget(self.settings_button)
        self.view_button = QPushButton("Full app")
        self.view_button.setObjectName("flat")
        self.view_button.setToolTip(
            "Switch between the small dictation window and recordings, imports and saves"
        )
        self.view_button.clicked.connect(lambda: self.set_compact(not self.compact))
        header.addWidget(self.view_button)
        root.addLayout(header)
        self.tagline = label("ON YOUR DEVICE. IN YOUR WORDS.", "eyebrow")
        root.addWidget(self.tagline)

        self.tabs = QTabWidget()
        self.tabs.setAccessibleName("Dictate or transcribe")
        dictate = QWidget()
        dictate_layout = QVBoxLayout(dictate)
        dictate_layout.setContentsMargins(0, 12, 0, 0)
        dictate_layout.addWidget(label("Speak into your next thought.", "hero", True))
        dictate_layout.addWidget(
            label(
                "Click Activate, then choose a text field in another app.\nYou’ll have five seconds to switch. English · offline.",
                "muted",
                True,
            )
        )
        self.tabs.addTab(dictate, "Dictate")
        transcribe = QWidget()
        transcription_layout = QVBoxLayout(transcribe)
        transcription_layout.setContentsMargins(0, 10, 0, 0)
        row = QHBoxLayout()
        row.addWidget(label("Record from"))
        self.source = QComboBox()
        self.source.addItem("Microphone", "microphone")
        self.source.addItem("Computer audio", "system")
        self.source.addItem("Microphone + computer audio", "both")
        self.source.setAccessibleName("Recording audio source")
        row.addWidget(self.source, 1)
        transcription_layout.addLayout(row)
        row = QHBoxLayout()
        self.speakers = QCheckBox("Speaker labels")
        self.speakers.setToolTip(
            "Adds estimated labels after transcription. Requires the speaker-model download in Settings."
        )
        row.addWidget(self.speakers)
        self.speaker_count = QSpinBox()
        self.speaker_count.setRange(0, 20)
        self.speaker_count.setSpecialValueText("Auto detect")
        self.speaker_count.setAccessibleName("Number of speakers, zero for auto detect")
        row.addWidget(self.speaker_count)
        row.addStretch()
        self.import_button = QPushButton("Import file…")
        self.import_button.clicked.connect(self.import_file)
        row.addWidget(self.import_button)
        transcription_layout.addLayout(row)
        transcription_layout.addWidget(
            label(
                "Capture a conversation or import audio/video.\nSpeaker labels and final timestamps are added after recording.",
                "muted",
                True,
            )
        )
        self.tabs.addTab(transcribe, "Transcribe")
        self.tabs.currentChanged.connect(self.tab_changed)
        root.addWidget(self.tabs)

        self.meter = Meter()
        root.addWidget(self.meter)
        self.activate = QPushButton("Activate")
        self.activate.setObjectName("activate")
        self.activate.setMinimumHeight(58)
        self.activate.clicked.connect(self.toggle)
        root.addWidget(self.activate)
        self.status = label("Ready when you are.", "status", True)
        self.status.setAccessibleName("Session status")
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        root.addWidget(self.status)
        self.progress = QProgressBar()
        self.progress.hide()
        root.addWidget(self.progress)

        preview_row = QHBoxLayout()
        self.preview_toggle = QPushButton("Show transcript +")
        self.preview_toggle.setCheckable(True)
        self.preview_toggle.setObjectName("flat")
        self.preview_toggle.toggled.connect(self.toggle_preview)
        preview_row.addWidget(self.preview_toggle)
        preview_row.addStretch()
        self.clock = label("00:00", "muted")
        preview_row.addWidget(self.clock)
        root.addLayout(preview_row)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setAccessibleName("Transcript preview")
        self.preview.setPlaceholderText(
            "Your words will appear here. Nothing is saved automatically."
        )
        self.preview.setMinimumHeight(190)
        self.preview.hide()
        root.addWidget(self.preview)
        self.draft = label("", "muted", True)
        self.draft.setMaximumHeight(70)
        self.draft.hide()
        root.addWidget(self.draft)
        self.actions_container = QWidget()
        actions = QHBoxLayout(self.actions_container)
        actions.setContentsMargins(0, 0, 0, 0)
        self.save_text = QPushButton("Save transcript…")
        self.save_audio = QPushButton("Save audio…")
        self.copy = QPushButton("Copy")
        self.clear = QPushButton("New")
        for button in [self.save_text, self.save_audio, self.copy, self.clear]:
            actions.addWidget(button)
        self.save_text.clicked.connect(self.export)
        self.save_audio.clicked.connect(self.export_audio)
        self.copy.clicked.connect(self.copy_text)
        self.clear.clicked.connect(self.new_session)
        root.addWidget(self.actions_container)
        self.footer = label("LOCAL ONLY  ·  No account  ·  Save only when you choose", "muted")
        root.addWidget(self.footer)
        root.addStretch()

        self.arm_timer = QTimer(self)
        self.arm_timer.setInterval(1000)
        self.arm_timer.timeout.connect(self.arm_tick)
        self.focus_timer = QTimer(self)
        self.focus_timer.setInterval(200)
        self.focus_timer.timeout.connect(self.check_focus)
        self.refresh_actions()
        if not self.store.ready(self.settings.model):
            self.status.setText(
                "Welcome. Open Settings to download your offline speech model once."
            )
        self.set_compact(True)

    def set_compact(self, compact: bool) -> None:
        self.compact = compact
        for widget in [self.tabs, self.tagline, self.actions_container, self.footer]:
            widget.setVisible(not compact)
        self.view_button.setText("Full app" if compact else "Compact")
        self.help_button.setText("Commands" if compact else "Voice commands")
        if compact and not self.busy():
            self.tabs.setCurrentIndex(0)
        height = (
            (500 if self.preview_toggle.isChecked() else 290)
            if compact
            else (780 if self.preview_toggle.isChecked() else 560)
        )
        self.resize(550, height)

    def open_help(self) -> None:
        HelpDialog(self).exec()

    def open_settings(self) -> None:
        dialog = SettingsDialog(self.settings, self.store, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, self.settings.always_on_top)
            self.show()
        if self.store.ready(self.settings.model):
            self.status.setText("Speech model installed. Ready for offline use.")

    def tab_changed(self) -> None:
        if not self.busy():
            self.activate.setText("Activate" if self.tabs.currentIndex() == 0 else "Record")

    def busy(self) -> bool:
        return bool(self.job and self.job.isRunning())

    def refresh_actions(self) -> None:
        busy = self.busy()
        for widget in [self.tabs, self.settings_button, self.clear]:
            widget.setEnabled(not busy)
        has_text = bool(self.transcript.text)
        self.save_text.setEnabled(not busy and has_text)
        self.copy.setEnabled(not busy and has_text)
        self.save_audio.setEnabled(not busy and bool(self.recording.frames))

    def discard_ok(self) -> bool:
        if not self.dirty:
            return True
        answer = QMessageBox.question(
            self,
            "Discard this session?",
            "Audio and text are kept only in memory. Discard any unsaved content from this session?",
            QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        return answer == QMessageBox.StandardButton.Discard

    def new_session(self) -> bool:
        if self.busy() or not self.discard_ok():
            return False
        self.transcript = Transcript()
        self.recording = Recording()
        self.live_rendered = ""
        self.delivery_note = ""
        self.preview.clear()
        self.draft.clear()
        self.clock.setText("00:00")
        self.dirty = False
        self.saved_text = False
        self.saved_audio = False
        self.refresh_actions()
        return True

    def toggle_preview(self, show: bool) -> None:
        self.preview.setVisible(show)
        self.draft.setVisible(show)
        self.preview_toggle.setText("Hide transcript -" if show else "Show transcript +")
        self.set_compact(self.compact)

    def toggle(self) -> None:
        if self.busy():
            self.stop_session()
        else:
            self.start_session()

    def import_file(self) -> None:
        if self.busy():
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Import audio or video",
            "",
            "Audio & video (*.wav *.mp3 *.m4a *.flac *.ogg *.opus *.mp4 *.webm *.mkv *.aac *.wma);;All files (*)",
        )
        if path:
            self.start_session(Path(path))

    def start_session(self, file: Path | None = None) -> None:
        mode = "dictate" if self.tabs.currentIndex() == 0 else "transcribe"
        if mode == "dictate" and support_error():
            QMessageBox.information(self, "Desktop typing setup", support_error())
            return
        if not self.store.ready(self.settings.model):
            self.open_settings()
            return
        labels = self.speakers.isChecked() and mode == "transcribe"
        if labels and not self.store.ready("speakers"):
            QMessageBox.information(
                self,
                "Speaker models needed",
                "Open Settings and download the speaker-label models first.",
            )
            return
        if not self.new_session():
            return
        self.processing = bool(file)
        self.armed = False
        self.target = None
        self.job = SessionJob(
            self.engine,
            self.settings,
            mode,
            "microphone" if mode == "dictate" else self.source.currentData(),
            labels,
            self.speaker_count.value() or -1,
            file,
            self,
        )
        self.job.event.connect(self.on_event)
        self.job.finished.connect(self.finished)
        self.activate.setText("Cancel" if file else "Stop")
        self.activate.setObjectName("stop")
        self.activate.style().unpolish(self.activate)
        self.activate.style().polish(self.activate)
        self.job.start()
        self.refresh_actions()
        self.progress.setRange(0, 0)
        self.progress.show()

    def arm_tick(self) -> None:
        self.countdown -= 1
        if not self.job or self.job.stop.is_set() or self.job.cancel.is_set():
            self.arm_timer.stop()
            return
        if self.countdown > 0:
            self.status.setText(
                f"Choose a text field in another app · listening in {self.countdown}…"
            )
            return
        self.arm_timer.stop()
        try:
            self.target = Target.capture()
            self.armed = True
            self.job.target_ready.set()
            self.focus_timer.start()
        except InjectionError as exc:
            self.status.setText(str(exc))
            self.job.cancel.set()

    def check_focus(self) -> None:
        if self.armed and self.target and not self.target.active():
            self.armed = False
            self.focus_timer.stop()
            if self.job:
                self.job.stop.set()
            self.delivery_note = (
                "Destination changed · typing stopped. Check the preview for any remaining words."
            )
            self.status.setText(self.delivery_note)

    def stop_session(self) -> None:
        self.armed = False
        self.arm_timer.stop()
        self.focus_timer.stop()
        if not self.job:
            return
        if self.processing:
            self.job.cancel.set()
            self.status.setText("Cancelling after the current inference batch…")
        else:
            self.job.stop.set()
            if self.job.mode == "dictate":
                self.delivery_note = "Stopped · check the preview for final words that were not typed into the destination."
            self.status.setText(
                "Finishing captured speech… Any remaining words will be in the preview."
            )
        self.activate.setEnabled(False)

    def on_event(self, kind: str, value) -> None:
        if kind == "status":
            self.status.setText(value)
        elif kind == "arm":
            self.countdown = 5
            self.status.setText("Choose a text field in another app · listening in 5…")
            self.progress.hide()
            self.arm_timer.start()
        elif kind == "phase":
            self.armed = False
            self.processing = True
            self.focus_timer.stop()
            self.activate.setText("Cancel")
            self.activate.setEnabled(True)
        elif kind in {"insert", "erase"}:
            if self.armed and self.target:
                try:
                    if kind == "insert":
                        self.target.write(value)
                    else:
                        self.target.erase(value)
                except InjectionError as exc:
                    self.armed = False
                    if self.job:
                        self.job.stop.set()
                    self.delivery_note = str(exc)
                    self.status.setText(self.delivery_note)
        elif kind == "rendered":
            self.live_rendered = value
            self.preview.setPlainText(value)
            self.preview.verticalScrollBar().setValue(self.preview.verticalScrollBar().maximum())
        elif kind == "draft":
            self.draft.setText(("Recognizing: " + value) if value else "")
        elif kind == "transcript":
            self.transcript = Transcript(value)
            self.preview.setPlainText(self.transcript.text)
        elif kind == "progress":
            self.progress.setRange(0, 100)
            self.progress.setValue(value)
        elif kind == "level":
            self.meter.level = value
            self.meter.update()
            self.progress.hide()
        elif kind == "elapsed":
            seconds = int(value)
            self.clock.setText(f"{seconds // 60:02}:{seconds % 60:02}")
        elif kind == "error":
            self.status.setText("Session stopped: " + value)
            self.preview_toggle.setChecked(True)
        elif kind == "result":
            self.transcript, self.recording = value
            # Keep the preview usable if a capture/refinement error left partial data.
            if not self.transcript.text and self.live_rendered:
                self.transcript.rendered = self.live_rendered
            self.preview.setPlainText(self.transcript.text)
            self.dirty = bool(self.transcript.text or self.recording.frames)
            self.armed = False
            self.draft.clear()
            if self.delivery_note:
                self.status.setText(self.delivery_note)

    def finished(self) -> None:
        finished_job = self.job
        self.job = None
        if finished_job:
            # Release its RAM-only recording when the session is discarded; Qt's
            # parent must not retain completed sessions indefinitely.
            finished_job.deleteLater()
        self.armed = False
        self.processing = False
        self.arm_timer.stop()
        self.focus_timer.stop()
        self.progress.hide()
        self.meter.level = 0
        self.meter.update()
        self.activate.setEnabled(True)
        self.activate.setObjectName("activate")
        self.activate.style().unpolish(self.activate)
        self.activate.style().polish(self.activate)
        self.tab_changed()
        self.refresh_actions()
        if self.pending_close:
            self.dirty = False  # User already chose to discard while stopping.
            self.close()

    def copy_text(self) -> None:
        QApplication.clipboard().setText(self.transcript.text)
        self.status.setText("Transcript copied to the clipboard.")

    def export(self) -> None:
        filters = "Plain text (*.txt);;Word document (*.docx);;JSON with timestamps (*.json)"
        if self.transcript.rendered is None:
            filters += ";;SubRip subtitles (*.srt);;WebVTT subtitles (*.vtt)"
        path, selected = QFileDialog.getSaveFileName(
            self, "Save transcript", "QuietType transcript.txt", filters
        )
        if not path:
            return
        target = Path(path)
        if not target.suffix:
            extension = selected.split("*.")[-1].split(")")[0]
            target = target.with_suffix("." + extension)
        try:
            export_transcript(self.transcript, target)
            self.saved_text = True
            self.dirty = bool(self.recording.frames and not self.saved_audio)
            self.status.setText(f"Transcript saved to {target.name}. Audio is saved separately.")
        except Exception as exc:
            QMessageBox.warning(self, "Could not save transcript", str(exc))

    def export_audio(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Save recording", "QuietType recording.wav", "WAV audio (*.wav)"
        )
        if not path:
            return
        target = Path(path)
        if target.suffix.lower() != ".wav":
            target = target.with_suffix(".wav")
        try:
            self.recording.save(target)
            self.saved_audio = True
            self.dirty = bool(self.transcript.text and not self.saved_text)
            self.status.setText(f"Audio saved to {target.name}. Transcript is saved separately.")
        except Exception as exc:
            QMessageBox.warning(self, "Could not save audio", str(exc))

    def closeEvent(self, event) -> None:
        if self.busy():
            answer = QMessageBox.question(
                self,
                "Stop and close?",
                "Stop processing and discard unsaved audio and text?",
                QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel,
            )
            event.ignore()
            if answer == QMessageBox.StandardButton.Discard:
                self.pending_close = True
                self.armed = False
                self.job.cancel.set()
                self.job.stop.set()
                self.activate.setEnabled(False)
                self.status.setText("Stopping safely before closing…")
            return
        if self.discard_ok():
            event.accept()
        else:
            event.ignore()
