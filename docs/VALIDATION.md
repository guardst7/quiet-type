# Validation record

Date: 2026-11-28. Host: Windows 11 x64, Python 3.13.3. Version: 0.1.0 release candidate.

## Executed checks

- The automated suite passed all 42 tests. Tests cover transcript agreement, decoder revisions, deliberate commands, deletion bounds,
  speaker alignment, settings validation, atomic export recovery, real DOCX/JSON/SRT/VTT output,
  model hash rejection, download cancellation, preservation of installed models, audio bounds,
  WAV decoding/resampling, streaming silence/command behavior, worker errors/cancellation,
  late queued insertion after disarming, native Windows Unicode event encoding, held modifiers,
  literal xdotool stdin, and actual Qt window/dialog rendering.
- Ruff lint and formatting checks pass for maintained source, excluding preserved third-party notices.
- Model downloads were verified against pinned SHA-256 checksums before inference.
- Recognition ran with Python socket connections blocked. The Base English model correctly recognized
  the public [Whisper JFK test fixture](https://github.com/openai/whisper/blob/main/tests/jfk.flac).
- Streaming committed the same public sample as short stable word groups; no network call occurred.
- Local diarization on sherpa-onnx's public English two-speaker sample produced two speaker labels and
  four detected turns. This is a smoke test, not a diarization accuracy benchmark.
- The final bundled Windows executable passed three real-audio checks: TXT transcription, DOCX output
  with timestamps, and SRT output with two speaker labels. Its native compact window, bundled font,
  built-in command guide and settings were inspected on Windows. A final native GUI shutdown returned
  exit code 0. Machine-readable results are in `bundle-smoke.json`.
- Inno Setup 7.1 completed compilation of the per-user Windows installer. This establishes that the
  installer was built; clean-machine installation and uninstallation are still separate acceptance checks.
- A runtime lock audit covered 35 dependency versions and found no known advisories. A superset audit
  of the development environment also passed after updating the build environment's pip. These checks
  are a snapshot of the advisory database, not a guarantee that software is vulnerability-free.
- Linux wheel metadata was checked for a complete dependency closure against Linux/Python 3.13 markers.
  The pinned standalone Linux Python archive was checksum-verified. Package verification checks Debian
  ar/control/data structure, Linux ELF runtime, current source/font bytes and desktop launcher permissions.

Machine-readable runtime audit and offline integration results accompany this source under `docs/`.
The integration transcript is a public test fixture; no user recording is included.

## Not yet established

The .deb has not executed on native Linux Mint in this environment. There is no WSL/Linux runtime here.
Windows clean-machine install/uninstall, broad destination-app typing, real microphone/loopback device
matrices, long-session drift, 90-minute soak tests, and accessibility/scaling acceptance are pending.
The installer/executable are unsigned. No performance or accuracy service-level claim is made.

See `RELEASE_CHECKLIST.md` before treating this candidate as a public production release.
