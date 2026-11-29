# Architecture

QuietType is a native Qt Widgets application, implemented in Python/PySide6 Essentials. It does
not start a web server, embed a browser, or use cloud transcription. CPU int8 CTranslate2 inference
via faster-whisper is the default so AMD GPUs or CUDA are not requirements.

## Components

| Module | Responsibility |
| --- | --- |
| `ui.py`, `theme.py` | Native window, setup, help, read-only preview and explicit saves |
| `jobs.py` | Qt worker-thread lifetime, cancellation, capture/transcription orchestration |
| `audio.py` | WASAPI/PulseAudio microphone/monitor capture, mixing, resampling, RAM recording |
| `engine.py` | Local Whisper inference, streaming hypotheses, PyAV decoding, speaker diarization |
| `domain.py` | Stable-word agreement, text formatting, deliberate voice commands, speaker alignment |
| `injection.py` | Windows Unicode SendInput or Linux X11 xdotool; target-window checks |
| `models.py` | Explicit HTTPS downloads, pinned revisions/hashes, transactional installation |
| `storage.py` | Settings validation, atomic exports, subtitle timing, platform directories |
| `cli.py` | Local file transcription for batch use and packaged smoke tests |

## Session lifecycle

Idle → model load → (dictation target countdown) → capture → finalization → optional refinement/
diarization → result. Only one inference session is allowed per app instance. A process lock prevents
duplicate instances sharing a profile. Settings are disabled during sessions. QThreads are retained
until they finish; the window waits asynchronously before closing instead of destroying a running worker.
Completed workers are released so discarded recordings do not accumulate through Qt parent ownership.

Stop finalizes captured speech; Cancel stops further decoding at a safe boundary and preserves partial
results. Close during a session asks to discard, signals cancellation, and waits for the worker.
An inference call in progress is not forcibly terminated; long audio cancellation waits until a segment
finishes. Network cancellation is checked between reads, with a 30-second network timeout.

## Streaming

Audio arrives in 200 ms blocks at 48 kHz, is downmixed and resampled to mono 16 kHz float PCM. A
level threshold and short preroll gate utterances. Local partial decoding runs after about 1.2 seconds
of speech. Two successive hypotheses must agree before words are appended; the unstable final word
is held. An utterance ends after 0.8 seconds of silence or a 16-second maximum. Recognizer-internal
VAD further suppresses silence. No committed destination text is rewritten by a later hypothesis.

This favors predictable append-only typing. It is not token-by-token streaming and cannot promise
zero latency. A changed already-committed prefix is not retyped; a rare revision can leave an incomplete
phrase, visible in the transcript. Hard utterance boundaries can affect continuous speech accuracy.

Each capture source owns its native recorder on a dedicated thread. Bounded queues stop the session
with an actionable error if recognition cannot keep up rather than silently dropping audio. Both mode
averages mic/loopback blocks. Independent hardware clocks may drift over long meetings; no acoustic
echo cancellation is claimed. Already mixed queued audio is drained at Stop.

## Destination typing

After the countdown, the current destination window and process are fixed for that activation. Focus
is checked periodically and before each small injection batch. Switching windows disarms insertion and
stops capture. No text is replayed automatically after focus loss. The complete in-memory preview
remains available; users review for undelivered tails. Native focus checks cannot eliminate all races
or track caret edits inside a window. Deletion assumes the caret remains at the dictated text end.

Commands require a deliberate prefix and whole utterance to avoid interpreting normal text as actions.
Partial command hypotheses are held, not injected. Voice command behavior never applies to meetings.

## Diarization

sherpa-onnx uses local pyannote segmentation ONNX plus NVIDIA TitaNet small embeddings. Word
timestamps are aligned to the greatest-overlap speaker turn and neighboring same-speaker words are
merged. Labels are anonymous and approximate; overlap isn't separated into independent voices.
Model artifacts are distinct from the runtime and require their separate terms to be reviewed.

## Persistence and security boundaries

Only settings, lock files and model weights are written automatically. Audio, draft and final transcripts
are RAM-only. Explicit exports use a same-directory temporary file followed by atomic replacement;
a failed write preserves the prior destination. Failed/rejected downloads preserve the previous model.
Download archive extraction reads one known regular file without extracting paths. Network requests
are confined to `models.py`; inference is set to offline mode and loads an explicit local directory.

The app does not change OS permissions, elevate itself, capture passwords intentionally, update itself,
or send transcripts anywhere. It does not provide memory encryption, OS-swap protection, crash-dump
protection, advanced endpoint-loss recovery, or signed automatic updates. Models are checksum-pinned;
the final application still needs platform code signing and release validation before broad distribution.
