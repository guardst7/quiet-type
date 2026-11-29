"""Audio-independent transcript, streaming agreement and command rules."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

SAMPLE_RATE = 16000


@dataclass(frozen=True)
class Segment:
    start: float
    end: float
    text: str
    speaker: str = ""


@dataclass
class Transcript:
    segments: list[Segment] = field(default_factory=list)
    # Dictation commands change the rendered text; source timestamps remain in segments.
    rendered: str | None = None

    @property
    def text(self) -> str:
        if self.rendered is not None:
            return self.rendered
        return "\n".join(
            f"{s.speaker + ': ' if s.speaker else ''}{s.text.strip()}" for s in self.segments
        )


COMMANDS = {
    "new paragraph": ("paragraph", "Start a new paragraph."),
    "new line": ("newline", "Start a new line."),
    "delete last sentence": ("delete", "Delete the last sentence dictated in this session."),
    "stop listening": ("stop", "Stop microphone capture and dictation."),
}


def normalized(text: str) -> str:
    return re.sub(r"[^a-z ]", "", text.lower()).strip()


def command_for(text: str) -> str | None:
    """A deliberate prefix and a whole utterance avoid accidental destructive commands."""
    phrase = normalized(text)
    if not phrase.startswith("command "):
        return None
    entry = COMMANDS.get(phrase.removeprefix("command "))
    return entry[0] if entry else None


def could_be_command(text: str) -> bool:
    phrase = normalized(text)
    return bool(phrase) and ("command".startswith(phrase) or phrase.startswith("command"))


def clean_text(text: str, remove_fillers: bool = True) -> str:
    if remove_fillers:
        text = re.sub(r"(?i)\b(?:um+|uh+|erm+)\b[, ]*", "", text)
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def _word_key(word: str) -> str:
    return re.sub(r"[^\w']", "", word.casefold())


class Agreement:
    """Append words only after two decodes agree; hold the unstable final word.

    Hypotheses refer to the same bounded utterance. Committed text is never rewritten
    in a destination application. Finalization appends only the uncommitted tail.
    """

    def __init__(self) -> None:
        self.previous: list[str] = []
        self.committed: list[str] = []

    def update(self, text: str, final: bool = False) -> str:
        words = text.split()
        common = 0
        for left, right in zip(self.previous, words, strict=False):
            if _word_key(left) != _word_key(right):
                break
            common += 1
        limit = len(words) if final else min(common, max(0, len(words) - 1))
        # If a decoder revises an already committed prefix, do not duplicate/rewrite it.
        prefix_ok = len(words) >= len(self.committed) and all(
            _word_key(a) == _word_key(b) for a, b in zip(self.committed, words, strict=False)
        )
        self.previous = words
        if not prefix_ok or limit <= len(self.committed):
            return ""
        fresh = words[len(self.committed) : limit]
        self.committed.extend(fresh)
        return " ".join(fresh)


class DictationText:
    """Track only our own inserted text, so deletion never reaches pre-existing text."""

    def __init__(self) -> None:
        self.text = ""

    def append(self, text: str) -> str:
        if not text:
            return ""
        separator = "" if not self.text or self.text.endswith((" ", "\n")) else " "
        addition = separator + text
        self.text += addition
        return addition

    def newline(self, paragraph: bool = False) -> str:
        addition = "\n\n" if paragraph else "\n"
        self.text += addition
        return addition

    def delete_sentence(self) -> int:
        if not self.text:
            return 0
        stripped = self.text.rstrip()
        # Ignore the final sentence terminator, then find the preceding boundary.
        body = stripped[:-1] if stripped.endswith((".", "!", "?")) else stripped
        boundaries = list(re.finditer(r"[.!?](?:\s+|$)|\n+", body))
        cut = boundaries[-1].end() if boundaries else 0
        # Remove whitespace introduced between the previous and deleted sentence.
        while cut and self.text[cut - 1] == " ":
            cut -= 1
        count = len(self.text) - cut
        self.text = self.text[:cut]
        return count


def attach_speakers(
    segments: list[Segment], turns: list[tuple[float, float, int]]
) -> list[Segment]:
    """Choose greatest temporal overlap, with deterministic speaker numbering."""
    labels: dict[int, str] = {}
    result = []
    for s in segments:
        best = max(
            turns,
            key=lambda t: max(0, min(s.end, t[1]) - max(s.start, t[0])),
            default=None,
        )
        speaker = ""
        if best and min(s.end, best[1]) > max(s.start, best[0]):
            speaker = labels.setdefault(best[2], f"Speaker {len(labels) + 1}")
        if (
            result
            and result[-1].speaker == speaker
            and s.start - result[-1].end < 1.0
            and s.end - result[-1].start < 12
        ):
            previous = result.pop()
            result.append(Segment(previous.start, s.end, previous.text + " " + s.text, speaker))
        else:
            result.append(Segment(s.start, s.end, s.text, speaker))
    return result
