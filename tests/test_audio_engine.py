import threading
import wave

import numpy as np
import pytest

from quiettype.audio import Recording, downsample
from quiettype.domain import SAMPLE_RATE, Segment
from quiettype.engine import Streaming, decode_file
from quiettype.models import Cancelled


def test_ram_recording_bounds_and_explicit_wave_export(tmp_path):
    recording = Recording(max_minutes=1)
    recording.append(np.zeros(16000, dtype=np.float32))
    assert list(tmp_path.iterdir()) == []
    path = tmp_path / "recording.wav"
    recording.save(path)
    with wave.open(str(path)) as wav:
        assert wav.getframerate() == 16000
        assert wav.getnchannels() == 1
        assert wav.getnframes() == 16000
    with pytest.raises(RuntimeError, match="limit"):
        recording.append(np.zeros(60 * 16000, dtype=np.float32))


def test_decoding_resamples_and_honors_cancel(tmp_path):
    path = tmp_path / "input.wav"
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(48000)
        wav.writeframes(np.zeros((48000, 2), dtype="<i2").tobytes())
    samples = decode_file(path, 5, threading.Event(), lambda n: None)
    assert abs(len(samples) - 16000) <= 1
    assert samples.dtype == np.float32
    cancel = threading.Event()
    cancel.set()
    with pytest.raises(Cancelled):
        decode_file(path, 5, cancel, lambda n: None)


def test_downmix_does_not_clip_or_change_duration():
    samples = np.full((9600, 2), 0.5, dtype=np.float32)
    mono = downsample(samples)
    assert len(mono) == 3200
    assert abs(float(mono[100:-100].mean()) - 0.5) < 0.001


class FakeEngine:
    def __init__(self, text):
        self.text = text
        self.calls = 0

    def recognize(self, samples, live):
        self.calls += 1
        return [Segment(0, len(samples) / SAMPLE_RATE, self.text)]


def test_stream_ignores_silence_and_flushes_once():
    events = []
    engine = FakeEngine("Hello world.")
    stream = Streaming(engine, 0.006, lambda *e: events.append(e), True)
    for _ in range(10):
        stream.feed(np.zeros(3200, dtype=np.float32))
    assert engine.calls == 0
    for _ in range(13):
        stream.feed(np.full(3200, 0.1, dtype=np.float32))
    for _ in range(5):
        stream.feed(np.zeros(3200, dtype=np.float32))
    assert " ".join(v for k, v in events if k == "words") == "Hello world."
    assert len([1 for k, v in events if k == "segment"]) == 1


def test_stream_does_not_type_partial_voice_commands():
    events = []
    stream = Streaming(
        FakeEngine("Command new paragraph."), 0.006, lambda *e: events.append(e), True
    )
    for _ in range(14):
        stream.feed(np.full(3200, 0.1, dtype=np.float32))
    stream.flush()
    assert not [v for k, v in events if k == "words"]
    assert ("utterance_command", "Command new paragraph.") in events
