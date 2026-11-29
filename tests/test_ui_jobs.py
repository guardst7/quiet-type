import threading

from quiettype.domain import Segment
from quiettype.engine import Engine
from quiettype.jobs import SessionJob
from quiettype.models import ModelStore
from quiettype.storage import Settings
from quiettype.ui import MainWindow


def test_first_run_explains_setup_and_disables_empty_exports(qtbot, tmp_path):
    window = MainWindow(Settings(), ModelStore(tmp_path / "models"))
    qtbot.addWidget(window)
    assert "Settings" in window.status.text()
    assert not window.save_text.isEnabled()
    assert not window.save_audio.isEnabled()
    window.preview_toggle.setChecked(True)
    assert not window.preview.isHidden()


def test_missing_model_is_reported_without_crashing(qtbot, tmp_path):
    job = SessionJob(Engine(ModelStore(tmp_path)), Settings(), "transcribe", "microphone")
    events = []
    job.event.connect(lambda *e: events.append(e))
    with qtbot.waitSignal(job.finished, timeout=5000):
        job.start()
    assert any(k == "error" and "model" in v for k, v in events)
    assert events[-1][0] == "result"


def test_cancel_during_arming_never_opens_capture(qtbot, monkeypatch):
    class FakeEngine:
        def load(self, name):
            pass

    opened = threading.Event()
    monkeypatch.setattr("quiettype.jobs.Capture.start", lambda self: opened.set())
    job = SessionJob(FakeEngine(), Settings(), "dictate", "microphone")
    job.cancel.set()
    with qtbot.waitSignal(job.finished, timeout=2000):
        job.start()
    assert not opened.is_set()


def test_partial_file_transcript_survives_cancellation(qtbot):
    job = SessionJob(None, Settings(), "transcribe", "microphone")
    segments = [Segment(0, 1, "Partial transcript.")]
    job._transcription_event("transcript", segments)
    assert job.transcript.segments == segments


def test_commands_are_literal_in_recording_mode(qtbot):
    job = SessionJob(None, Settings(), "transcribe", "microphone")
    job._stream_event("utterance_command", "Command new paragraph.")
    assert job.text.text == "Command new paragraph."


def test_stopped_target_never_receives_queued_text(qtbot, tmp_path):
    class Target:
        def write(self, text):
            raise AssertionError("must not type after disarm")

    window = MainWindow(Settings(), ModelStore(tmp_path))
    qtbot.addWidget(window)
    window.target = Target()
    window.armed = False
    window.on_event("insert", "late text")
