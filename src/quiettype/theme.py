"""A quiet, high-contrast native desktop theme."""


def install_font() -> None:
    from pathlib import Path

    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is not None and not app.property("quiettypeFontLoaded"):
        font = Path(__file__).parent / "assets" / "Inter.ttf"
        if QFontDatabase.addApplicationFont(str(font)) >= 0:
            app.setFont(QFont("Inter", 10))
        app.setProperty("quiettypeFontLoaded", True)


STYLE = """
QWidget { background: #101719; color: #e9f0ef; font-family: 'Inter'; font-size: 13px; }
QMainWindow, QDialog { background: #101719; }
QLabel#brand { font-size: 24px; font-weight: 700; letter-spacing: -1px; }
QLabel#eyebrow { color: #78d6be; font-size: 11px; font-weight: 700; letter-spacing: 2px; }
QLabel#muted { color: #a5b6b2; }
QLabel#hero { font-size: 27px; font-weight: 600; }
QLabel#status { color: #b8cbc6; padding: 12px; background: #172325; border: 1px solid #2b3b3d; border-radius: 8px; }
QPushButton { background: #233235; border: 1px solid #36484a; padding: 9px 15px; border-radius: 7px; font-weight: 600; }
QPushButton:hover { background: #304548; border-color: #6c978d; }
QPushButton:pressed { background: #152426; }
QPushButton:disabled { color: #667572; background: #192326; border-color: #243235; }
QPushButton#activate { background: #a4edd1; color: #102c24; border: 0; padding: 17px; font-size: 17px; }
QPushButton#activate:hover { background: #c6f8e7; }
QPushButton#activate:disabled { background: #243e37; color: #809c94; }
QPushButton#stop { background: #f0b5a9; color: #361d18; border: 0; padding: 17px; font-size: 17px; }
QPushButton#flat { border: 0; background: transparent; color: #b9ccc6; padding: 5px 8px; }
QComboBox, QSpinBox, QDoubleSpinBox { background: #1a282b; border: 1px solid #36484a; border-radius: 6px; padding: 8px; }
QComboBox QAbstractItemView { background: #1a282b; selection-background-color: #36574e; }
QCheckBox { spacing: 8px; padding: 5px 0; }
QCheckBox::indicator { width: 16px; height: 16px; border: 1px solid #627b74; border-radius: 4px; background: #192628; }
QCheckBox::indicator:checked { background: #a4edd1; border-color: #a4edd1; image: none; }
QPlainTextEdit, QTextBrowser { background: #131e20; border: 1px solid #304043; border-radius: 8px; padding: 12px; selection-background-color: #3e6357; font-size: 14px; }
QProgressBar { background: #223033; border: 0; border-radius: 3px; height: 6px; text-align: center; }
QProgressBar::chunk { background: #9ee5cd; border-radius: 3px; }
QTabWidget::pane { border: 0; padding-top: 8px; }
QTabBar::tab { color: #99afa7; padding: 10px 20px; border-bottom: 2px solid #293b3b; }
QTabBar::tab:selected { color: #b5f0dc; border-bottom-color: #a4edd1; }
QGroupBox { border: 1px solid #304043; border-radius: 8px; margin-top: 16px; padding: 18px 12px 10px; font-weight: 600; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 5px; }
QToolTip { background: #253a35; color: #eef9f4; border: 1px solid #6f9c8b; padding: 6px; }
QScrollArea { border: 0; }
"""

HELP = """
<h1>Make room for your voice.</h1>
<p>QuietType recognizes English on your computer. Audio and transcripts are never sent to a server.</p>
<h2>First-time setup</h2>
<p>The app starts in a compact dictation view. Click <b>Full app</b> for recordings, imports and Save.
Click <b>Compact</b> to return to the small window. The transcript preview expands in either view.</p>
<p>Open Settings and download a speech model. These are recognition files, not a subscription.
Tiny is fastest; Base balances speed and accuracy; Small improves accuracy but needs more CPU time.
Downloads use HTTPS and are checked against pinned SHA-256 checksums. Once installed, no internet is needed.</p>
<h2>Dictate into another app</h2>
<ol><li>Select <b>Dictate</b> and click <b>Activate</b>.</li>
<li>After the model loads, you have five seconds to click a text field in your destination app.</li>
<li>Begin speaking when listening starts. Stable words appear in short bursts as you speak.</li>
<li>Click <b>Stop</b>, or say <b>command stop listening</b>.</li></ol>
<p>Moving to a different window stops external typing. Activate again to choose a new destination.
If you click Stop, any last uncommitted words appear in the preview; copy them manually if needed.
The preview can contain words that weren't delivered after a focus change. Check the destination.</p>
<p>Text is inserted at the current cursor. Click a normal text field; do not use a terminal, password
field, or administrative prompt. QuietType does not press Enter except for explicit newline commands.
Windows administrator-level apps may reject typing. Linux cross-app typing requires X11 and xdotool;
imports and recordings work on Wayland too. Some apps intercept synthesized input.</p>
<h2>Voice commands</h2>
<p>Enable Voice commands in Settings. Pause before and after a command, and say it as a separate phrase.
The word <b>command</b> is required so normal conversation is not mistaken for an action.</p>
<ul><li><b>command new paragraph</b> — insert two line breaks.</li>
<li><b>command new line</b> — insert one line break.</li>
<li><b>command delete last sentence</b> — erase the last sentence typed during this activation.</li>
<li><b>command stop listening</b> — stop capture.</li></ul>
<p>For deletion, leave the cursor at the end of the dictated text and do not edit it manually.
After moving the cursor or making edits, stop and reactivate to reset the deletion boundary.
Commands apply only in Dictate mode; recordings preserve spoken words.</p>
<h2>Recordings and meetings</h2>
<p>Select <b>Transcribe</b>. Choose Microphone, Computer audio, or Both. Use headphones with Both to
avoid recording speaker sound twice. Click Record, then Stop. A live preview appears while recording;
the final pass improves the text after Stop. Import supports common audio and video formats through PyAV.</p>
<p>Enable speaker labels for recordings/imports after downloading the additional speaker models.
Labels are generated after recording, are estimates, and may be less accurate for overlapping or brief speech.
Choose a known speaker count when possible. Speakers are numbered, not personally identified.
Timestamps are available in Word, SRT, VTT and JSON exports.</p>
<h2>Saving and privacy</h2>
<p>Use Save transcript for TXT, DOCX, SRT, VTT or JSON; use Save audio for 16 kHz mono WAV.
Subtitle exports are available for transcription sessions. The preview is read-only to preserve its timings.
Copy can transfer text to your clipboard, but external dictation never uses the clipboard.</p>
<p>Audio and text stay in RAM until you explicitly save them. New session and closing the app discard
unsaved content after a prompt. Settings and downloaded models are stored locally, without transcript history,
analytics or audio logs. Your operating system may page RAM to disk; QuietType cannot control system swap or crash dumps.</p>
<p>Recordings are limited to 90 minutes by default (adjustable to 180), preventing unbounded memory use.
Ninety minutes of mono audio uses about 346 MB before processing overhead. Split longer files.</p>
<h2>Troubleshooting</h2>
<p>No microphone: check OS permissions and select a device in Settings. No system audio: choose the
output device playing the sound. On Mint, PulseAudio or PipeWire's PulseAudio compatibility service is needed.</p>
<p>Slow text: choose Tiny or Base, reduce background CPU work, or speak in shorter phrases.
Speech recognition can make mistakes; review important text. Automatic punctuation comes from the model.
Filler removal targets um/uh/erm, and does not rewrite your meaning.</p>
<p>Linux packages: xdotool, libpulse0, libxcb-cursor0 and the Qt X11 runtime dependencies.
Use Settings → Diagnostics to see platform support without exposing transcripts.</p>
<h2>About</h2><p>QuietType 0.1.0 • CPU inference • English • Offline after setup</p>
"""
