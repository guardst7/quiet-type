"""WASAPI/PulseAudio capture with bounded queues and no disk spooling."""

from __future__ import annotations

import queue
import threading
import time
from dataclasses import dataclass

import numpy as np
from scipy.signal import resample_poly

from quiettype.domain import SAMPLE_RATE

CAPTURE_RATE = 48000
BLOCK = 9600  # 200 ms; Windows uses all channels, then downmixes in software.


@dataclass(frozen=True)
class Device:
    id: str
    name: str


def devices() -> tuple[list[Device], list[Device]]:
    import soundcard as sc

    return (
        [Device(m.id, m.name) for m in sc.all_microphones(include_loopback=False)],
        [Device(s.id, s.name) for s in sc.all_speakers()],
    )


def downsample(samples: np.ndarray) -> np.ndarray:
    samples = np.asarray(samples, dtype=np.float32)
    mono = samples.mean(axis=1) if samples.ndim == 2 else samples
    return resample_poly(mono, 1, 3).astype(np.float32)


class Capture:
    """Each recorder owns its OS audio context. The coordinator never silently drops audio."""

    def __init__(self, mode: str, microphone: str = "", speaker: str = "") -> None:
        self.mode = mode
        self.microphone = microphone
        self.speaker = speaker
        self.stop_event = threading.Event()
        self.output: queue.Queue[np.ndarray] = queue.Queue(maxsize=100)  # 20 seconds
        self.errors: queue.Queue[Exception] = queue.Queue()
        self.threads: list[threading.Thread] = []

    def start(self) -> None:
        count = 2 if self.mode == "both" else 1
        queues = [queue.Queue(maxsize=15) for _ in range(count)]
        kinds = ["microphone", "system"] if count == 2 else [self.mode]
        for kind, channel in zip(kinds, queues, strict=True):
            thread = threading.Thread(target=self._record, args=(kind, channel), daemon=True)
            self.threads.append(thread)
            thread.start()
        mixer = threading.Thread(target=self._mix, args=(queues,), daemon=True)
        self.threads.append(mixer)
        mixer.start()

    def _record(self, kind: str, channel: queue.Queue) -> None:
        try:
            import soundcard as sc

            if kind == "system":
                output = sc.get_speaker(self.speaker) if self.speaker else sc.default_speaker()
                if output is None:
                    raise RuntimeError("No computer-audio output is available.")
                recorder_device = sc.get_microphone(output.id, include_loopback=True)
            else:
                recorder_device = (
                    sc.get_microphone(self.microphone, include_loopback=False)
                    if self.microphone
                    else sc.default_microphone()
                )
            if recorder_device is None:
                raise RuntimeError("No microphone is available. Select one in Settings.")
            with recorder_device.recorder(samplerate=CAPTURE_RATE, blocksize=BLOCK) as recorder:
                while not self.stop_event.is_set():
                    block = downsample(recorder.record(numframes=BLOCK))
                    try:
                        channel.put(block, timeout=1)
                    except queue.Full as e:
                        raise RuntimeError(
                            "Audio capture fell behind. Stop and try a faster speech model."
                        ) from e
        except Exception as exc:
            self.errors.put(exc)
            self.stop_event.set()

    def _mix(self, channels: list[queue.Queue]) -> None:
        try:
            while not self.stop_event.is_set():
                blocks = []
                for channel in channels:
                    try:
                        blocks.append(channel.get(timeout=3))
                    except queue.Empty:
                        if self.stop_event.is_set():
                            return
                        raise RuntimeError("An audio device stopped responding.") from None
                length = min(map(len, blocks))
                mixed = np.mean([b[:length] for b in blocks], axis=0).astype(np.float32)
                try:
                    self.output.put(mixed, timeout=1)
                except queue.Full as e:
                    raise RuntimeError(
                        "Transcription cannot keep up with audio. Select Tiny or Base in Settings."
                    ) from e
        except Exception as exc:
            self.errors.put(exc)
            self.stop_event.set()

    def read(self, timeout: float = 0.25) -> np.ndarray | None:
        self.raise_error()
        try:
            return self.output.get(timeout=timeout)
        except queue.Empty:
            return None

    def raise_error(self) -> None:
        try:
            error = self.errors.get_nowait()
        except queue.Empty:
            return
        raise error

    def close(self) -> None:
        self.stop_event.set()
        deadline = time.monotonic() + 4
        for thread in self.threads:
            thread.join(timeout=max(0, deadline - time.monotonic()))
        if any(thread.is_alive() for thread in self.threads):
            raise RuntimeError(
                "An audio driver did not stop cleanly. Restart QuietType before recording again."
            )


class Recording:
    """RAM-only PCM with a hard bound; callers explicitly export WAV if requested."""

    def __init__(self, max_minutes: int = 90) -> None:
        self.limit = max_minutes * 60 * SAMPLE_RATE
        self.parts: list[np.ndarray] = []
        self.frames = 0

    def append(self, block: np.ndarray) -> None:
        if self.frames + len(block) > self.limit:
            raise RuntimeError(
                "Recording limit reached. Save this recording and start a new session."
            )
        self.parts.append(block.copy())
        self.frames += len(block)

    def array(self) -> np.ndarray:
        return np.concatenate(self.parts) if self.parts else np.empty(0, dtype=np.float32)

    def save(self, path) -> None:
        import wave

        from quiettype.storage import atomic_write

        def write(target):
            with wave.open(str(target), "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(SAMPLE_RATE)
                for part in self.parts:
                    wav.writeframes((np.clip(part, -1, 1) * 32767).astype("<i2").tobytes())

        atomic_write(path, write)
