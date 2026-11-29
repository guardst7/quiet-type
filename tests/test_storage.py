import json
import zipfile

import pytest

from quiettype.domain import Segment, Transcript
from quiettype.storage import Settings, atomic_write, export_transcript, timestamp


def test_settings_ignore_corrupt_values_and_do_not_store_audio(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(
        '{"model":"unknown","threshold":-4.0,"max_record_minutes":99999,"voice_commands":"yes","text":"secret"}'
    )
    settings = Settings.load(path)
    assert settings.model == "base.en"
    assert settings.threshold == 0.001
    assert settings.max_record_minutes == 180
    assert settings.voice_commands is True
    settings.save(path)
    assert "secret" not in path.read_text()
    assert "text" not in json.loads(path.read_text())


def test_atomic_failure_keeps_original_and_cleans_temporary_file(tmp_path):
    path = tmp_path / "transcript.txt"
    path.write_text("original")

    def fail(p):
        p.write_text("partial")
        raise OSError("disk full")

    with pytest.raises(OSError):
        atomic_write(path, fail)
    assert path.read_text() == "original"
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("extension", ["txt", "docx", "srt", "vtt", "json"])
def test_exports_have_real_content_and_timestamps(tmp_path, extension):
    transcript = Transcript([Segment(1.25, 3.5, "Hello world.", "Speaker 1")])
    path = tmp_path / ("export." + extension)
    export_transcript(transcript, path)
    if extension == "docx":
        with zipfile.ZipFile(path) as archive:
            xml = archive.read("word/document.xml").decode()
            assert "Hello world." in xml and "00:00:01.250" in xml
    else:
        content = path.read_text(encoding="utf-8")
        assert "Hello world." in content
        if extension == "srt":
            assert "00:00:01,250 --> 00:00:03,500" in content
        if extension == "vtt":
            assert content.startswith("WEBVTT\n")


def test_subtitles_cannot_misrepresent_edited_dictation(tmp_path):
    with pytest.raises(ValueError):
        export_transcript(Transcript(rendered="Edited text"), tmp_path / "edited.srt")


def test_timestamps_carry_at_boundaries():
    assert timestamp(59.9996) == "00:01:00,000"
    assert timestamp(-5) == "00:00:00,000"
