"""All device I/O, downloads and inference run outside the GUI thread."""

from __future__ import annotations

import queue
import threading
import time
from pathlib import Path

import numpy as np
from PySide6.QtCore import QThread, Signal

from quiettype.audio import Capture, Recording
from quiettype.domain import DictationText, Transcript, attach_speakers, command_for
from quiettype.engine import Engine, Streaming, decode_file, diarize
from quiettype.models import Cancelled, ModelStore, check_cancel
from quiettype.storage import Settings


class DownloadJob(QThread):
    progress = Signal(int, int)
    outcome = Signal(str)

    def __init__(self, store: ModelStore, name: str, parent=None) -> None:
        super().__init__(parent)
        self.store = store
        self.name = name
        self.cancel = threading.Event()

    def run(self) -> None:
        try:
            self.store.install(self.name, self.cancel, self.progress.emit)
            self.outcome.emit("Installed and verified. Ready for offline use.")
        except Cancelled:
            self.outcome.emit("Download cancelled. Any previously installed model was kept.")
        except Exception as exc:
            self.outcome.emit(f"Download failed: {exc}")


class SessionJob(QThread):
    event = Signal(str, object)

    def __init__(
        self,
        engine: Engine,
        settings: Settings,
        mode: str,
        source: str,
        label_speakers: bool = False,
        speaker_count: int = -1,
        file: Path | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.engine = engine
        self.settings = settings
        self.mode = mode
        self.source = source
        self.file = file
        self.label_speakers = label_speakers
        self.speaker_count = speaker_count
        self.cancel = threading.Event()
        self.stop = threading.Event()
        self.target_ready = threading.Event()
        self.recording = Recording(settings.max_record_minutes)
        self.transcript = Transcript()
        self.text = DictationText()

    def _stream_event(self, kind, value) -> None:
        if kind == "words":
            addition = self.text.append(value)
            if self.mode == "dictate":
                self.event.emit("insert", addition)
            self.event.emit("rendered", self.text.text)
        elif kind == "utterance_command":
            command = (
                command_for(value)
                if self.settings.voice_commands and self.mode == "dictate"
                else None
            )
            if command in {"paragraph", "newline"}:
                self.event.emit("insert", self.text.newline(command == "paragraph"))
            elif command == "delete":
                count = self.text.delete_sentence()
                self.event.emit("erase", count)
            elif command == "stop":
                self.stop.set()
                self.event.emit("status", "Stopped by voice command.")
            else:
                addition = self.text.append(value)
                if self.mode == "dictate":
                    self.event.emit("insert", addition)
            self.event.emit("rendered", self.text.text)
        elif kind == "segment":
            self.transcript.segments.append(value)
        else:
            self.event.emit(kind, value)

    def _capture(self) -> None:
        capture = Capture(self.source, self.settings.microphone, self.settings.speaker)
        stream = Streaming(
            self.engine, self.settings.threshold, self._stream_event, self.settings.remove_fillers
        )
        try:
            capture.start()
            self.event.emit("status", "Listening · audio stays on this computer")
            started = time.monotonic()
            while not self.stop.is_set():
                check_cancel(self.cancel)
                block = capture.read()
                if block is None:
                    continue
                self.recording.append(block)
                self.event.emit("level", float(np.sqrt(np.mean(block * block))))
                self.event.emit("elapsed", time.monotonic() - started)
                stream.feed(block)
        finally:
            capture.close()
        check_cancel(self.cancel)
        # Drain queued audio so Stop does not lose speech buffered during inference.
        while True:
            check_cancel(self.cancel)
            try:
                block = capture.output.get_nowait()
            except queue.Empty:
                break
            self.recording.append(block)
            stream.feed(block)
        # Finish any speech already consumed. Do not type after the GUI disarms a target.
        stream.flush()

    def _transcription_event(self, kind, value) -> None:
        if kind == "transcript":
            self.transcript.segments = value
        self.event.emit(kind, value)

    def run(self) -> None:
        try:
            self.event.emit("status", "Loading your offline speech model…")
            self.engine.load(self.settings.model)
            check_cancel(self.cancel)
            if self.mode == "dictate":
                self.event.emit("arm", None)
                while not self.target_ready.wait(0.1):
                    check_cancel(self.cancel)
                    if self.stop.is_set():
                        raise Cancelled()
            if self.file:
                self.event.emit("status", "Reading audio locally…")
                audio = decode_file(
                    self.file,
                    self.settings.max_record_minutes,
                    self.cancel,
                    lambda seconds: self.event.emit("elapsed", seconds),
                )
                self.recording.append(audio)
            else:
                self._capture()
            check_cancel(self.cancel)
            if self.mode == "dictate":
                self.transcript.rendered = self.text.text
            else:
                self.event.emit("phase", "processing")
                self.event.emit("status", "Refining transcript locally…")
                audio = self.recording.array()
                self.transcript.segments = self.engine.transcribe(
                    audio,
                    self.cancel,
                    self._transcription_event,
                    self.settings.remove_fillers,
                    word_segments=self.label_speakers,
                )
                if self.label_speakers and len(audio):
                    self.event.emit("status", "Identifying speakers locally…")
                    turns = diarize(
                        audio,
                        self.engine.store,
                        self.cancel,
                        lambda percent: self.event.emit("progress", percent),
                        self.speaker_count,
                    )
                    self.transcript.segments = attach_speakers(self.transcript.segments, turns)
            self.event.emit("status", "Finished · choose Save to keep your transcript or audio")
        except Cancelled:
            if self.mode == "dictate":
                self.transcript.rendered = self.text.text
            self.event.emit(
                "status", "Cancelled · any captured audio and partial text remain available to save"
            )
        except Exception as exc:
            if self.mode == "dictate":
                self.transcript.rendered = self.text.text
            self.event.emit("error", str(exc))
        finally:
            self.event.emit("result", (self.transcript, self.recording))
