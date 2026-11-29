# QuietType development handoff

**Status: resumed and packaged on November 28, 2026.** Release candidate 0.1.0 is built; native production acceptance remains open.

QuietType is a working implementation of the requested offline speech-to-text application. The latest
automated run passed **42 tests**. Real offline recognition and speaker labeling passed smoke tests.
The Windows installer, Windows portable ZIP, full source ZIP and Linux package are complete. ZIP integrity and release checksums were verified. The final Windows bundle passed TXT, DOCX and speaker-labeled SRT tests, and its native compact window, help and settings were inspected. A native shutdown returned exit code 0. Production acceptance on clean machines and Linux Mint remains open.

## Current repository layout

The complete project was copied to `C:\Repos\quiet-type` at the user’s request. Source is at the repository root, installers and archives are in `releases/`, and build tools, downloaded models and the repaired development environment are in `work/`. The original workspace remains intact. `docs/RELOCATION.json` records verification.

## Project location

Workspace:

```text
C:\Repos\quiet-type
```

Application source:

```text
C:\Repos\quiet-type
```

The project is not published. No Git repository, remote repository, public release, or signed release
was created during this work. Keep intermediate files under `work/` and user-facing deliverables under
`releases/`. The Windows development machine has no installed Linux or WSL runtime.

## Requirements agreed with the user

- Windows 11 and Linux Mint, on Ryzen computers; exact CPU models, RAM and graphics hardware are unknown.
- English recognition entirely offline after initial recognition-file downloads.
- Live dictation into a text field in the user’s chosen application.
- A small window with an Activate button and Stop control; recognized text appears while speaking.
- Transcription from imported files, microphone audio, computer audio, or microphone and computer audio together.
- Automatic punctuation and removal of fillers such as “um.”
- Optional timestamps and anonymous speaker labels for recordings and meetings.
- Save audio and transcripts only when the user explicitly chooses Save.
- Export formats that fit the workflow; TXT, DOCX, JSON, SRT and VTT are implemented.
- Voice commands documented inside the application.
- Installation for the user’s own computers and for other people.

The user asked for a production-ready application. The current version is **0.1.0, a release candidate**;
do not describe it as production-certified before the remaining acceptance checks are completed.

## What is implemented

The app uses Python and native PySide6 Qt Widgets, with a compact default dictation window and a
Full app view for recordings, imports and saving. It includes an expandable transcript preview,
audio-level display, settings, diagnostics and a built-in guide. Inter is bundled with its font license
so text renders consistently even when system fonts are unavailable.

Recognition uses faster-whisper and CTranslate2 on the CPU with int8 computation. This avoids a CUDA
or NVIDIA requirement. Streaming uses successive-hypothesis agreement to append stable words in short
bursts. It holds unstable words until they agree or an utterance ends. Default model choices are Tiny,
Base and Small English. The Base download is about 148 MB.

Windows dictation uses Unicode SendInput without the clipboard. Linux dictation uses xdotool on X11.
After loading the model, a five-second countdown lets the user choose the destination text field.
Changing destination windows stops external typing; any undelivered final words remain in the preview.
This behavior and its limits are documented in the app.

Audio capture uses SoundCard over WASAPI or PulseAudio, downmixes/resamples to 16 kHz mono, and uses
bounded queues. Recordings remain in RAM until saved. The default recording/import limit is 90 minutes,
adjustable up to 180. Imported audio/video is decoded through PyAV without a separate ffmpeg executable.
Final transcription refines a recording after Stop. sherpa-onnx supplies local speaker diarization with
separate segmentation and embedding model downloads.

Voice commands require a deliberate “command” prefix and a separate utterance: “command new paragraph,”
“command new line,” “command delete last sentence,” and “command stop listening.” Commands apply only
to live dictation. Deletion assumes the cursor has not moved since dictation; this is documented.

Models use pinned revisions, HTTPS and SHA-256 verification. Failed replacement downloads retain the
old model. Exports use temporary files and atomic replacement. Settings contain no transcript or audio
history. A single-instance lock and orderly worker cancellation are implemented. Completed session
workers are released so discarded recordings do not accumulate through Qt parent ownership.

## Current files and artifacts

Paths in this table are relative to the workspace above.

| Path | Current state |
| --- | --- |
| `.` | Source, tests, packaging scripts, runtime lock and documentation |
| `dist/QuietType/QuietType.exe` | Latest completed Windows directory build; keep its entire adjacent `_internal/` directory |
| `.-0.1.0-Linux-amd64.deb` | About 296 MB; cross-assembled and statically verified; native Mint execution pending |
| `releases/linux-build-manifest.json` | Exact Linux runtime and wheel hashes |
| `.-compact.png` | Preview generated by the actual current app in compact mode |
| `.-full.png` | Full view showing text from the public recognition test fixture |
| `.-0.1.0-Windows-Setup.exe` | Completed per-user Windows installer, unsigned |
| `.-0.1.0-Windows-Portable.zip` | Verified portable app; extract the whole folder |
| `.-0.1.0-Source.zip` | Full maintained source, tests, scripts, docs and notices |
| `releases/SHA256SUMS.txt` | SHA-256 checksums for all four distributables |
| `.-Start-Here.txt` | User installation and usage instructions |
| `work/python-distributions/` | Successfully built Python wheel and source distribution; not the primary desktop installers |
| `work/venv/` | Windows development environment and installed dependencies |
| `work/test-home/data/models/` | Verified Base English and speaker models for local tests |
| `work/jfk.flac` | Public Whisper recognition test audio |
| `work/two-speakers.wav` | Public sherpa-onnx English two-speaker test audio |
| `work/linux-wheels/` | Complete Linux wheel inputs, with Linux dependency markers checked |
| `work/linux-python.tar.gz` | Verified standalone Linux Python runtime |
| `work/inno/tools/ISCC.exe` | Working x64 Inno Setup 7.1 compiler; its Authenticode signature was valid when checked |
| `work/pyinstaller/` | PyInstaller build cache and diagnostic output |

All four distributables and their checksums are present. The old interrupted installer remains quarantined under work/ and is superseded. Clean-machine install/uninstall verification is still pending.

## Verification completed

- **42 automated tests passed** on Windows with Python 3.13.3. They cover streaming agreement,
  command safety, Unicode event encoding, focus guards, audio bounds, resampling, export contents,
  atomic-write failures, model verification, cancellation, partial-result retention and Qt rendering.
- Ruff lint and formatting checks passed. Preserved third-party license material is excluded from formatting.
- With socket connections blocked, Base English recognized the public JFK audio correctly and produced
  streaming text. The same offline integration test produced two speaker labels and four speaker turns
  from the public two-speaker audio fixture.
- The final Windows bundle passed real TXT transcription, DOCX export with timestamps, and SRT output with two speaker labels. Its native compact window, font, help and settings opened correctly, and a final shutdown returned exit code 0. Installer compilation completed successfully.
- A runtime audit checked 35 pinned dependency versions and found no known vulnerabilities. A later
  audit of the larger development environment also passed after upgrading its pip to 26.3.
- The Linux wheel dependency closure contains 35 packages with no unsatisfied Linux/Python 3.13 requirements.
- Debian package inspection verified the ar/control/data structure, Linux ELF Python runtime, current
  application source and font bytes, and launcher permissions. The package has not been executed on Mint.
- Python wheel and source-distribution builds succeeded. The source ZIP should still be produced from
  the full project tree so packaging scripts, documentation and notices are included reliably.

Evidence is saved in `docs/runtime-audit.json`, `offline-integration.json`, `bundle-smoke.json` and `VALIDATION.md`. The integration transcript is from public test audio, not a user recording.

## Remaining production acceptance work

The requested implementation and distributable packaging are complete as a release candidate.
The following checks need native machines, representative hardware or publisher credentials:

1. Install/uninstall on a clean Windows 11 machine and Linux Mint 21/22 Cinnamon X11.
2. Test dictation in office apps, browsers, email and code editors, including focus/cursor changes.
3. Test real microphone, system audio and Both over longer sessions, device changes and sleep/resume.
4. Complete Ryzen latency/memory, 90-minute soak, scaling and screen-reader acceptance checks.
5. Review exact artifact/model redistribution obligations and obtain a publisher signing identity.
6. Fix any resulting issues, rebuild affected artifacts, rerun relevant tests and refresh checksums.

See `docs/RELEASE_CHECKLIST.md`. Do not describe this unsigned, cross-assembled candidate as a
fully validated public production release. For a future chat, begin with the user's observed issue
or the next native acceptance check; do not repeat the completed requirements interview.

## Commands for resuming packaging

Use these PowerShell commands for subsequent builds or fixes. Compiler inputs and dependencies are already downloaded. A future chat may need a fresh network grant if it needs additional downloads.

```powershell
Set-Location 'C:\Repos\quiet-type'
$pythonExe = Join-Path (Get-Location) 'work\venv\Scripts\python.exe'
$env:TEMP = Join-Path (Get-Location) 'work\tmp'
$env:TMP = $env:TEMP
$env:HF_HUB_OFFLINE = '1'
$env:HF_HUB_DISABLE_TELEMETRY = '1'
$env:HF_HOME = Join-Path (Get-Location) 'work\hf-build'
```

Recompile the installer from the existing bundle:

```powershell
$bundleDirectory = (Resolve-Path 'dist\QuietType').Path
$outputDirectory = (Resolve-Path 'releases').Path
& 'work\inno\tools\ISCC.exe' --quiet-progress `
    "--define=BuildDir=$bundleDirectory" `
    "--define=OutputDir=$outputDirectory" `
    'packaging\windows.iss'
```

If source code changes, regenerate the directory build before recompiling the installer:

```powershell
& $pythonExe 'scripts\make_icon.py'
& $pythonExe 'scripts\collect_licenses.py'
& $pythonExe -m PyInstaller 'packaging\quiettype.spec' `
    --noconfirm --distpath 'dist' --workpath 'work\pyinstaller'
```

Useful verification commands:

```powershell
& $pythonExe -m pytest '.' -q --basetemp='work\pytest'
& $pythonExe -m ruff check '.'
& $pythonExe -m ruff format --check '.'
& $pythonExe -m pip_audit --no-deps --disable-pip `
    -r 'requirements.lock' `
    --cache-dir 'work\audit-cache' --timeout 10 --progress-spinner off
& $pythonExe 'work\integration_check.py'
```

The `work/integration_check.py` harness blocks sockets during recognition. Its public test files are
already present. To use the installed test models with the packaged executable, set:

```powershell
$env:QUIETTYPE_HOME = Join-Path (Get-Location) 'work\test-home'
```

The packaged CLI accepts `--transcribe`, `--output`, `--model`, `--speaker-labels`, `--speakers` and
`--report`. Run the GUI executable through a waiting subprocess when testing CLI completion, since
PowerShell may return immediately from a graphical executable. Keep temporary exports under `work/`.

If the Linux package needs rebuilding after source changes:

```powershell
& $pythonExe 'scripts\build_linux.py' `
    --runtime 'work\linux-python.tar.gz' --wheels 'work\linux-wheels' --output 'releases'
& $pythonExe 'scripts\verify_linux_package.py' `
    '.-0.1.0-Linux-amd64.deb'
```

## Important limitations and implementation notes

Cross-app dictation is currently X11-only on Linux. Windows elevation boundaries and apps that reject
synthetic input limit universal compatibility. Focus guards operate on windows, not every caret move;
the user must reactivate after manually editing or moving the insertion point before using deletion.

Streaming commits short groups of words after agreement, not individual tokens immediately. Accuracy
and latency on the user’s Ryzen systems are not yet measured. Continuous speech crosses a 16-second
utterance boundary; decoder revisions after commitment are not rewritten into destination apps.

Real microphone/loopback device matrices, long recording clock drift, sleep/resume, headset changes,
90-minute soak tests, scaling and screen-reader acceptance are still open. Both-mode capture does not
claim acoustic echo cancellation; headphones are recommended. Speaker labels are estimates and are
computed after capture, not in real time.

Only explicit saves persist audio or text. OS swap and crash dumps are outside the app’s control.
No automatic crash recovery is implemented. Models/settings persist locally. Uninstall is designed
to preserve the user’s exports and separately stored models/settings.

The installer and app are unsigned. Before public redistribution, review Qt, PyAV/FFmpeg and model
license obligations for the exact artifacts. Bundled notices are under `packaging/licenses/` and the
font license is under `src/quiettype/assets/`. Do not run formatters over preserved third-party notices.

Some build tools need explicit workspace-local cache and temporary directories in this environment.
The default sandbox temporary path caused a setuptools variable-expansion error; the `TEMP`/`TMP`
settings above avoid it. Default pip-audit cache access also stalled; its explicit `--cache-dir` worked.
The old 32-bit NSIS compiler failed here. Use the working x64 Inno Setup compiler and `.iss` script.

## Source map

| File | Main responsibility |
| --- | --- |
| `src/quiettype/ui.py` | Desktop controls, setup, help, preview, saving and worker lifecycle |
| `src/quiettype/theme.py` | Theme, bundled font setup and built-in guide |
| `src/quiettype/jobs.py` | Capture/transcription worker orchestration and cancellation |
| `src/quiettype/audio.py` | Devices, loopback, mixing, bounded queues and RAM recordings |
| `src/quiettype/engine.py` | Local recognition, streaming, media decoding and diarization |
| `src/quiettype/domain.py` | Transcript data, agreement, commands and speaker alignment |
| `src/quiettype/injection.py` | Windows Unicode typing, X11 typing and focus guards |
| `src/quiettype/models.py` | Verified model downloads and installation |
| `src/quiettype/storage.py` | Settings, atomic writes and transcript exports |
| `src/quiettype/cli.py` | Offline file transcription CLI |
| `packaging/quiettype.spec` | Windows PyInstaller bundle |
| `packaging/windows.iss` | Windows installer definition |
| `scripts/build_linux.py` | Self-contained Debian package assembly |
| `scripts/verify_linux_package.py` | Debian artifact inspection without running Linux binaries |
| `docs/ARCHITECTURE.md` | Design and operating boundaries |
| `docs/RELEASE_CHECKLIST.md` | Remaining production release gates |

To resume in a future chat, provide this file and say: **“Resume QuietType from this handoff.”**
