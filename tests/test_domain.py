import pytest

from quiettype.domain import (
    Agreement,
    DictationText,
    Segment,
    attach_speakers,
    clean_text,
    command_for,
)


def test_stream_commits_only_stable_words_and_never_duplicates():
    agreement = Agreement()
    assert agreement.update("I like green") == ""
    assert agreement.update("I like green apples") == "I like green"
    assert agreement.update("I like green apples.") == ""
    assert agreement.update("I like green apples.", final=True) == "apples."
    assert agreement.update("I like green apples.", final=True) == ""


def test_revision_does_not_retype_previously_committed_text():
    agreement = Agreement()
    agreement.update("We can test")
    assert agreement.update("We can test it") == "We can test"
    assert agreement.update("We cannot test it.", final=True) == ""


@pytest.mark.parametrize(
    "text",
    ["new paragraph", "Please command new line", "command delete all", "command new line and more"],
)
def test_ordinary_speech_cannot_trigger_commands(text):
    assert command_for(text) is None


def test_commands_require_deliberate_prefix():
    assert command_for("Command, new paragraph.") == "paragraph"
    assert command_for("command stop listening!") == "stop"


def test_deletion_cannot_extend_before_current_activation():
    text = DictationText()
    assert text.delete_sentence() == 0
    text.append("First sentence.")
    text.append("Second sentence.")
    assert text.delete_sentence() == len(" Second sentence.")
    assert text.text == "First sentence."
    text.delete_sentence()
    assert text.text == ""
    assert text.delete_sentence() == 0


def test_paragraph_spacing_and_fillers():
    text = DictationText()
    text.append(clean_text("Um, hello uh world."))
    text.newline(paragraph=True)
    text.append("Next paragraph.")
    assert text.text == "hello world.\n\nNext paragraph."
    assert clean_text("umbrella and hummingbird") == "umbrella and hummingbird"


def test_speaker_labels_follow_word_overlap_and_merge_turns():
    words = [Segment(0, 0.4, "Hello"), Segment(0.4, 0.8, "there."), Segment(1.2, 1.6, "Hi.")]
    result = attach_speakers(words, [(0, 1, 7), (1, 2, 3)])
    assert result == [
        Segment(0, 0.8, "Hello there.", "Speaker 1"),
        Segment(1.2, 1.6, "Hi.", "Speaker 2"),
    ]
