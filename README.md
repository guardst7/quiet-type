# QuietType

The complete project is located in `C:\Repos\quiet-type`. Installers and archives are in `releases/`; build tools, existing offline models and the development environment are in `work/`. See `START_HERE.txt` and `docs/HANDOFF.md`.

Private English dictation and transcription for **Windows 11 x64** and **Linux Mint 21+ x64**.
Speech runs on the CPU, including Ryzen processors. No account, cloud transcription, subscription,
analytics, transcript history, or automatic recording saves.

**Release status: 0.1.0 release candidate.** This is a working implementation with Windows tests
and real offline inference validation. The Linux artifact is cross-assembled and requires native
Mint validation. It has not been certified for unrestricted public production release; see
`docs/RELEASE_CHECKLIST.md` for concrete remaining checks.

## Install

### Windows

Run `QuietType-0.1.0-Windows-Setup.exe`. Installation is per user and does not require administrator
access. Open QuietType from the Start menu. Windows builds are not code-signed yet; do not distribute
them as a signed/verified publisher release. The portable ZIP is an alternative: extract the whole
folder, then run `QuietType.exe`. Keep `_internal/` beside it.

### Linux Mint

Open `QuietType-0.1.0-Linux-amd64.deb` in the Software Installer, or run:

```sh
sudo apt install ./QuietType-0.1.0-Linux-amd64.deb
```

The package includes its own Python and recognition libraries; apt installs desktop/audio libraries
and xdotool. Launch QuietType from the applications menu. **Cross-app typing requires X11/Xorg**;
recording and file transcription also work on Wayland. Use a Cinnamon on Xorg session for dictation.
The minimum glibc is 2.34, suitable for Mint 21/22. Native Mint execution remains a release gate.

### First run

1. Open **Settings**.
2. Download **Base** (about 148 MB). Tiny (78 MB) is faster; Small (486 MB) favors accuracy.
3. Optionally download **Speaker labels** (about 47 MB).
4. Select microphone/output devices, then Save.

The download supplies recognition files that run on your own computer. Internet is needed only
for this explicit setup step. Files use pinned source revisions and SHA-256 verification; failed
downloads do not replace an existing working model. Recording and recognition never upload audio.

## Use

The app starts in a small dictation view. Click **Full app** for recording, imports and save controls;
click **Compact** to return to the small window. The transcript preview expands in either view.

### Dictate into another app

Click **Activate**. After the model loads, switch to a text field in your chosen application during
the five-second countdown. Stable text appears in short bursts while you speak. Recognition latency
depends on the model and CPU; words are committed only after successive decodes agree.

Click **Stop**, or say **command stop listening**. Changing destination windows stops external
typing. The final words after a stop/focus change remain in the preview if they were not typed;
review the destination and copy any missing tail. Activate again to choose a different window.

Windows uses Unicode SendInput without touching the clipboard. Windows can reject typing into
administrator-level apps. Linux uses xdotool on X11. Input compatibility varies by app; a text field
must have focus. Don't use password fields or terminals for ordinary dictation. The application only
sends Enter for deliberate newline/paragraph commands.

### Voice commands

Use a short pause before and after commands, as separate utterances. **The word “command” is required.**
These are documented under **Voice commands** inside the application:

| Say | Result |
| --- | --- |
| command new paragraph | Two line breaks |
| command new line | One line break |
| command delete last sentence | Backspace the last sentence typed in the current activation |
| command stop listening | Stop capture |

Deletion assumes the cursor is still at the end of our inserted text. After moving the cursor or
editing manually, stop and reactivate. Deletion is bounded by the text inserted in that activation.
Commands can be disabled in Settings. Recordings/imports always preserve spoken command phrases.

### Record meetings or import files

Choose **Transcribe**, then Microphone, Computer audio, or Both. Use headphones with Both to prevent
duplicate pickup from speakers. Click **Record**, then **Stop**. A live preview is refined in a final
local pass. Use **Import file** for common audio/video formats; PyAV provides decoding without a
separate ffmpeg executable. Speaker labels are computed after capture/import. A known speaker count
can improve labels; auto detection and overlapping voices are approximate.

### Save

- **Save transcript**: TXT, Word/DOCX, JSON; SRT and VTT for transcription sessions.
- **Save audio**: 16 kHz mono WAV.
- **Copy**: explicitly put the text on your clipboard.
- **New** or closing discards unsaved session data after a prompt.

Audio and transcript saves are separate. A saved transcript does not imply a saved recording.
The preview is read-only so its source timings remain meaningful. DOCX and subtitle exports include
timestamps; speaker-label exports preserve estimated speaker turns.

## Privacy and limits

Audio/text remain in RAM until Save. Settings and model files are persisted locally. No content
logs are written. OS swap, crash dumps, clipboard history and other applications are outside this
policy's control. The default recording/import limit is 90 minutes, configurable from 5 to 180.
Ninety minutes of raw float PCM uses about 346 MB, with additional decode/inference overhead.
Use 8 GB RAM minimum, preferably 16 GB, and start with Base on Ryzen. This is a practical target,
not a measured hardware compatibility guarantee. Split long recordings.

Models: `%LOCALAPPDATA%/QuietType/models` on Windows; `~/.local/share/QuietType/models` on Linux.
Configuration uses the platform's local config directory. `QUIETTYPE_HOME` overrides both for
isolated testing or controlled deployments. Uninstall preserves settings/models and user exports.
No crash recovery or autosave is provided because persistence is explicitly opt-in.

## Develop

Python 3.11–3.13, 64-bit. The packaged Linux runtime uses Python 3.13.18. Windows builds were
produced with Python 3.13.3. Native system libraries are required when developing on Linux:

```sh
sudo apt install libpulse0 libgl1 libegl1 libxcb-cursor0 libxkbcommon-x11-0 xdotool
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.lock
python -m pip install -e '.[dev]'
python -m quiettype
```

On Windows, activate with `.venv\Scripts\Activate.ps1` and omit the apt command.

```sh
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
```

The file transcription CLI works offline after model setup:

```sh
python -m quiettype --transcribe meeting.wav --output transcript.docx --speaker-labels --speakers 2 --report result.json
```

The packaged Windows EXE and Linux `quiettype` launcher accept the same options. `--report` contains
success/error metadata, not audio or transcript contents. The chosen output file contains the transcript.

## Build

Windows: install development dependencies and Inno Setup 7.1, then run
`scripts/build_windows.ps1 -InnoCompiler 'C:\path\to\ISCC.exe'`.
Keep the directory build's dynamically linked libraries replaceable for LGPL compliance.

Linux cross-assembly: download the pinned runtime URL in `scripts/build_linux.py`; verify its pinned
hash. Download Linux cp313/abi3 wheels for `requirements.lock` into a clean directory with pip's
`--only-binary=:all: --platform ... --python-version 313 --implementation cp --abi cp313 --abi abi3` options,
then run:

```sh
python scripts/build_linux.py --runtime python-linux.tar.gz --wheels linux-wheels --output dist
```

The script checks the runtime checksum and wheel RECORD contents, retains license metadata, and
generates a .deb plus an exact input manifest. Native Mint install, device and cross-app tests must
follow cross-assembly. CI includes unit tests on Windows and Linux; do not interpret unrun CI as passing.

See `docs/ARCHITECTURE.md`, `docs/VALIDATION.md`, and `THIRD_PARTY_NOTICES.md`.

Create the source ZIP, portable Windows ZIP and final checksums with:

```sh
python scripts/package_release.py --output dist-release --scratch work/release-package
```

Place the completed Windows installer and Linux .deb in that output directory first. The script checks
ZIP contents and CRCs and writes `SHA256SUMS.txt` for the four distributable files. Do not include model
weights, recordings or virtual environments in source archives.
