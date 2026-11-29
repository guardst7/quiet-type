"""Local inference and bounded, two-pass streaming agreement."""

from __future__ import annotations

import os
import threading
from pathlib import Path

import numpy as np

from quiettype.domain import SAMPLE_RATE, Agreement, Segment, clean_text
from quiettype.models import ModelStore, check_cancel

# Defense in depth: no model library is allowed to opportunistically fetch anything.
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"


class Engine:
    def __init__(self, store: ModelStore) -> None:
        self.store = store
        self.model = None
        self.name = ""

    def load(self, name: str) -> None:
        if self.model is not None and self.name == name:
            return
        self.store.verify(name)
        from faster_whisper import WhisperModel

        self.model = WhisperModel(
            str(self.store.path(name)),
            device="cpu",
            compute_type="int8",
            cpu_threads=max(1, min(8, (os.cpu_count() or 4) - 1)),
            local_files_only=True,
            num_workers=1,
        )
        self.name = name

    def recognize(
        self, samples: np.ndarray, offset: float = 0, live: bool = False
    ) -> list[Segment]:
        if self.model is None:
            raise RuntimeError("The speech model has not been loaded.")
        if len(samples) < SAMPLE_RATE // 5:
            return []
        segments, _ = self.model.transcribe(
            samples,
            language="en",
            task="transcribe",
            beam_size=1 if live else 5,
            condition_on_previous_text=False,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 400},
            word_timestamps=not live,
            temperature=0,
        )
        return [
            Segment(offset + s.start, offset + s.end, s.text.strip())
            for s in segments
            if s.text.strip() and s.no_speech_prob < 0.8 and s.avg_logprob > -1.2
        ]

    def transcribe(
        self,
        samples: np.ndarray,
        cancel: threading.Event,
        emit,
        remove_fillers: bool,
        word_segments: bool = False,
    ) -> list[Segment]:
        # Whisper owns its overlapping windows; never cut words at fixed boundaries.
        if not len(samples):
            return []
        segments, _ = self.model.transcribe(
            samples,
            language="en",
            beam_size=5,
            condition_on_previous_text=False,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 400},
            word_timestamps=True,
            temperature=0,
        )
        result = []
        for s in segments:
            check_cancel(cancel)
            if s.no_speech_prob >= 0.8 or s.avg_logprob <= -1.2:
                continue
            if word_segments and s.words:
                for word in s.words:
                    text = clean_text(word.word, remove_fillers)
                    if text:
                        result.append(Segment(word.start, word.end, text))
            else:
                text = clean_text(s.text, remove_fillers)
                if text:
                    result.append(Segment(s.start, s.end, text))
            emit("transcript", list(result))
            emit("progress", min(100, round(s.end / (len(samples) / SAMPLE_RATE) * 100)))
        return result


def decode_file(path: Path, max_minutes: int, cancel: threading.Event, progress) -> np.ndarray:
    """PyAV bundles decoding libraries; no external ffmpeg executable is required."""
    import av

    chunks = []
    length = 0
    limit = max_minutes * 60 * SAMPLE_RATE
    with av.open(str(path)) as container:
        if not container.streams.audio:
            raise ValueError("This file contains no audio stream.")
        stream = container.streams.audio[0]
        resampler = av.AudioResampler(format="s16", layout="mono", rate=SAMPLE_RATE)
        for frame in container.decode(stream):
            check_cancel(cancel)
            for converted in resampler.resample(frame):
                array = converted.to_ndarray().reshape(-1).astype(np.float32) / 32768
                length += len(array)
                if length > limit:
                    raise ValueError(
                        f"This file exceeds the {max_minutes}-minute memory limit. Split it into shorter recordings."
                    )
                chunks.append(array)
            progress(length / SAMPLE_RATE)
        for converted in resampler.resample(None):
            chunks.append(converted.to_ndarray().reshape(-1).astype(np.float32) / 32768)
    if not chunks:
        raise ValueError("The file contains no decodable audio.")
    return np.concatenate(chunks)


class Streaming:
    """Decode overlapping hypotheses in an utterance, committing only agreed words.

    All buffers are bounded. Speech ends at 0.8 s silence or a 16 s hard boundary.
    A short preroll avoids clipping initial consonants. Silence isn't transcribed.
    """

    def __init__(self, engine: Engine, threshold: float, emit, remove_fillers: bool) -> None:
        self.engine = engine
        self.threshold = threshold
        self.emit = emit
        self.remove_fillers = remove_fillers
        self.clock = 0.0
        self.parts: list[np.ndarray] = []
        self.preroll: list[np.ndarray] = []
        self.frames = 0
        self.silent = 0.0
        self.since_decode = 0.0
        self.start = 0.0
        self.agreement = Agreement()
        self.latest = ""
        self.segments: list[Segment] = []

    def feed(self, block: np.ndarray) -> None:
        duration = len(block) / SAMPLE_RATE
        loud = float(np.sqrt(np.mean(block * block))) >= self.threshold
        self.clock += duration
        if not self.parts and not loud:
            self.preroll = [block]
            return
        if not self.parts:
            self.parts = list(self.preroll)
            self.frames = sum(len(p) for p in self.parts)
            self.start = self.clock - duration - self.frames / SAMPLE_RATE
            self.preroll = []
        self.parts.append(block)
        self.frames += len(block)
        self.silent = 0 if loud else self.silent + duration
        self.since_decode += duration
        if self.silent >= 0.8 or self.frames >= 16 * SAMPLE_RATE:
            self.flush()
        elif self.frames >= SAMPLE_RATE and self.since_decode >= 1.2:
            self._decode(final=False)

    def _decode(self, final: bool) -> None:
        from quiettype.domain import could_be_command

        self.since_decode = 0
        recognized = self.engine.recognize(np.concatenate(self.parts), live=True)
        self.latest = clean_text(" ".join(s.text for s in recognized), self.remove_fillers)
        self.emit("draft", self.latest)
        # Commands are evaluated only as complete, separate utterances.
        if could_be_command(self.latest):
            if final:
                self.emit("utterance_command", self.latest)
            return
        delta = self.agreement.update(self.latest, final)
        if delta:
            self.emit("words", delta)

    def flush(self) -> None:
        if not self.parts:
            return
        self._decode(final=True)
        if self.latest:
            segment = Segment(self.start, self.clock, self.latest)
            self.segments.append(segment)
            self.emit("segment", segment)
        self.parts = []
        self.frames = 0
        self.silent = 0
        self.since_decode = 0
        self.latest = ""
        self.agreement = Agreement()
        self.emit("draft", "")


def diarize(
    samples: np.ndarray, store: ModelStore, cancel: threading.Event, progress, speakers: int = -1
):
    import sherpa_onnx as so

    store.verify("speakers")
    folder = store.path("speakers")
    config = so.OfflineSpeakerDiarizationConfig(
        segmentation=so.OfflineSpeakerSegmentationModelConfig(
            pyannote=so.OfflineSpeakerSegmentationPyannoteModelConfig(
                model=str(folder / "segmentation.onnx")
            ),
            num_threads=2,
        ),
        embedding=so.SpeakerEmbeddingExtractorConfig(
            model=str(folder / "embedding.onnx"), num_threads=2
        ),
        clustering=so.FastClusteringConfig(num_clusters=speakers, threshold=0.5),
        min_duration_on=0.3,
        min_duration_off=0.5,
    )
    if not config.validate():
        raise ValueError("Speaker model configuration is invalid. Reinstall the speaker models.")
    processor = so.OfflineSpeakerDiarization(config)

    def callback(done, total):
        progress(round(100 * done / max(1, total)))
        return 1 if cancel.is_set() else 0

    check_cancel(cancel)
    turns = processor.process(samples, callback=callback).sort_by_start_time()
    check_cancel(cancel)
    return [(s.start, s.end, s.speaker) for s in turns]
