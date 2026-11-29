"""Optional local file-transcription CLI, also used to smoke-test packaged builds."""

from __future__ import annotations

import argparse
import json
import threading
from pathlib import Path

from quiettype.domain import Transcript, attach_speakers
from quiettype.engine import Engine, decode_file, diarize
from quiettype.models import ModelStore
from quiettype.storage import Settings, atomic_write, export_transcript


def run(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="QuietType offline file transcription")
    parser.add_argument("--transcribe", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", choices=["tiny.en", "base.en", "small.en"], default="base.en")
    parser.add_argument("--speaker-labels", action="store_true")
    parser.add_argument("--speakers", type=int, default=-1)
    parser.add_argument(
        "--report",
        type=Path,
        help="Write a success/error report without audio or transcript content",
    )
    args = parser.parse_args(argv)
    try:
        cancel = threading.Event()
        engine = Engine(ModelStore())
        engine.load(args.model)
        samples = decode_file(
            args.transcribe, Settings.load().max_record_minutes, cancel, lambda _: None
        )
        segments = engine.transcribe(samples, cancel, lambda *_: None, True, args.speaker_labels)
        if args.speaker_labels:
            turns = diarize(samples, engine.store, cancel, lambda _: None, args.speakers)
            segments = attach_speakers(segments, turns)
        export_transcript(Transcript(segments), args.output)
        report = {"ok": True, "segments": len(segments), "offline": True}
        code = 0
    except Exception as exc:
        report = {"ok": False, "error": str(exc)}
        code = 1
    if args.report:
        atomic_write(
            args.report, lambda p: p.write_text(json.dumps(report, indent=2), encoding="utf-8")
        )
    return code
