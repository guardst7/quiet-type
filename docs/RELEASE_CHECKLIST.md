# Release gates

This checklist is a concrete validation plan, not evidence that unchecked work passed.
Version 0.1.0 should be treated as a release candidate until the relevant native checks are complete.

## Required before public production distribution

- [ ] Install/uninstall on a clean, non-development Windows 11 x64 machine.
- [ ] Install/uninstall the cross-assembled .deb on Linux Mint 21 and 22 Cinnamon X11.
- [ ] Test Unicode dictation in Word/LibreOffice, a Chromium browser, email and a code editor on each OS.
- [ ] Verify target-window changes, cursor edits, partial injection failures and undelivered transcript tails.
- [ ] Confirm mic permissions, mic unplug, output-device change, sleep/resume and default-device changes.
- [ ] Record microphone, loopback and Both with actual hardware; test long-session clock drift and headphones.
- [ ] Measure CPU latency and memory on representative Ryzen systems; tune model/threshold defaults if needed.
- [ ] Run 90-minute and maximum-limit soak tests, including slow disks, full disks and cancellation.
- [ ] Test speaker labels on representative English meetings with short turns and overlapping voices.
- [ ] Test clean first-run model downloads, offline restarts, cancellation and damaged model repair on each OS.
- [ ] Conduct keyboard navigation, screen-reader and 125–200% display-scaling acceptance checks.
- [ ] Review final dependency/model licenses and any FFmpeg/Qt redistribution/source obligations.
- [ ] Acquire a signing identity, sign the Windows installer/executable, and verify signatures after signing.
- [ ] Re-run dependency audit and native smoke checks against the exact final release hashes.

## Optional later work

- Wayland typing through compositor/portal integration (current support is explicitly X11).
- Hardware acceleration selected by benchmark instead of a CPU-only default.
- Streaming speaker labels, acoustic echo cancellation and long-recording drift correction.
- Encrypted opt-in crash recovery and opt-in local model updates.

The app intentionally performs no cloud recognition, no telemetry and no automatic content persistence.
