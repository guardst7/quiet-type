"""Settings contain no audio/text. Explicit exports are written atomically."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from platformdirs import user_config_path, user_data_path

from quiettype.domain import Transcript


def data_dir() -> Path:
    if os.environ.get("QUIETTYPE_HOME"):
        return Path(os.environ["QUIETTYPE_HOME"]) / "data"
    return user_data_path("QuietType", appauthor=False)


def config_dir() -> Path:
    if os.environ.get("QUIETTYPE_HOME"):
        return Path(os.environ["QUIETTYPE_HOME"]) / "config"
    return user_config_path("QuietType", appauthor=False)


@dataclass
class Settings:
    model: str = "base.en"
    microphone: str = ""
    speaker: str = ""
    remove_fillers: bool = True
    voice_commands: bool = True
    always_on_top: bool = False
    threshold: float = 0.006
    max_record_minutes: int = 90

    @classmethod
    def load(cls, path: Path | None = None) -> Settings:
        path = path or config_dir() / "settings.json"
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                return cls()
            default = cls()
            values = {}
            for f in fields(cls):
                value = raw.get(f.name, getattr(default, f.name))
                if type(value) is type(getattr(default, f.name)):
                    values[f.name] = value
            result = cls(**values)
            if result.model not in {"tiny.en", "base.en", "small.en"}:
                result.model = "base.en"
            result.threshold = min(0.05, max(0.001, result.threshold))
            result.max_record_minutes = min(180, max(5, result.max_record_minutes))
            return result
        except (OSError, ValueError, TypeError):
            return cls()

    def save(self, path: Path | None = None) -> None:
        path = path or config_dir() / "settings.json"
        atomic_write(
            path, lambda p: p.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        )


def atomic_write(path: Path, write) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=f".{path.stem}-", suffix=path.suffix, dir=path.parent)
    os.close(fd)
    temporary = Path(name)
    try:
        write(temporary)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def timestamp(seconds: float, separator: str = ",") -> str:
    total = max(0, round(seconds * 1000))
    hours, rest = divmod(total, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    secs, millis = divmod(rest, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02}{separator}{millis:03}"


def export_transcript(transcript: Transcript, path: Path) -> None:
    extension = path.suffix.lower()
    if extension == ".txt":
        atomic_write(path, lambda p: p.write_text(transcript.text, encoding="utf-8"))
    elif extension == ".docx":
        from docx import Document

        doc = Document()
        doc.add_heading("QuietType transcript", 0)
        if transcript.rendered is not None:
            for paragraph in transcript.text.split("\n"):
                doc.add_paragraph(paragraph)
        else:
            for s in transcript.segments:
                p = doc.add_paragraph()
                p.add_run(
                    timestamp(s.start, ".") + (f" · {s.speaker}" if s.speaker else "")
                ).bold = True
                p.add_run("\n" + s.text.strip())
        atomic_write(path, lambda p: doc.save(p))
    elif extension in {".srt", ".vtt"}:
        # Commands change word positions, so timing exports are for transcription only.
        if transcript.rendered is not None:
            raise ValueError("Subtitle export is available for recordings and imported files.")
        vtt = extension == ".vtt"
        lines = ["WEBVTT\n"] if vtt else []
        for i, s in enumerate(transcript.segments, 1):
            start = timestamp(s.start, "." if vtt else ",")
            end = timestamp(max(s.end, s.start + 0.001), "." if vtt else ",")
            text = (f"{s.speaker}: " if s.speaker else "") + s.text.strip()
            # Text is plain subtitle content, never HTML or subtitle control markup.
            text = text.replace("-->", "→").replace("<", "‹").replace(">", "›")
            lines.append(f"{i}\n{start} --> {end}\n{text}\n")
        atomic_write(path, lambda p: p.write_text("\n".join(lines), encoding="utf-8"))
    elif extension == ".json":
        payload = {"text": transcript.text, "segments": [asdict(s) for s in transcript.segments]}
        atomic_write(path, lambda p: p.write_text(json.dumps(payload, indent=2), encoding="utf-8"))
    else:
        raise ValueError("Choose .txt, .docx, .srt, .vtt or .json.")
