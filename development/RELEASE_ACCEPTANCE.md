# Candidate r3 acceptance and remaining release work

The existing 0.2.0-beta.1 candidate-r3 installer is immutable in this round.
Its SHA256 is 777a8cdeeb7be981181bf4ee16f1b6e769edbb1686b45e7e78ebf122f19e7918.
The old root r2 installer is not the acceptance subject. No artifact is public-approved.

## Clean Windows test

This development host has no Windows Sandbox executable, Docker, or installed WSL.
Do not enable features, buy a VM or disable SmartScreen to obtain a PASS.
Use another clean Windows x64 test PC or an existing disposable Windows VM.
Copy candidate-r3 and the verifier script via trusted storage. Do not install Python,
VLC or FFmpeg. Double-click the candidate installer, use Next, Install, Finish.
If Windows blocks the unsigned package, stop and record BLOCKED; do not bypass it.
Run the installed Start menu entry. Record Windows version and architecture.

On that machine, run the verifier with the actual candidate folder, installed EXE,
and a new evidence folder. It does not install, elevate, uninstall or change policies:

```powershell
.\verify_windows_candidate.ps1 -CandidateDirectory "C:\Test\candidate-r3" -InstalledExecutable "$env:LOCALAPPDATA\Programs\CutSaveStudio\0.2.0-beta.1\CutSaveStudio.exe" -EvidenceDirectory "$env:USERPROFILE\Desktop\SCS-Test-1"
```

If local script policy blocks it, report that blocker; do not relax system policy.
Automated runtime and three-cuts/two-files checks are NOT the following manual tests:

- Hear audio and see embedded video; play, seek, pause, resume.
- Convert a local video and WAV; request target MB and record actual size/duration/decode.
- Three cuts into two outputs: inspect order, first/last frames and audio sync.
- Cancel preparation/render, close and reopen; no orphan worker or lost completed output.
- Unicode/space paths, narrow window, OS DPI, light/dark appearance.
- Place a disposable project outside installation, record hash, uninstall via Settings > Apps > Installed apps > Cut Save Studio > Uninstall; confirm it and settings survive.
- Cross-version upgrade requires a distinct candidate/version; same-version reinstall is not upgrade proof.

## Native private workflow

GitHub Desktop > Push origin (owner action). In the PRIVATE repository:
Actions > Desktop private package candidates > Run workflow > choose ONE platform.
Check included minutes/spending controls first. No workflow publishes releases.
Windows uses the existing builder. macos-arm64, macos-x64 and linux-x86_64 now
attempt native packaging rather than unconditionally reporting BLOCKED. They are
UNEXECUTED preparations, not proven working packages. Download the private artifact
only after success; inspect runtime/media JSON and retain failures. Manual GUI/audio
acceptance remains separate. Public publication fields remain disabled.

macOS uses version-checked FFmpeg@7 bottles, checksummed VLC3.0.24 and Deno2.9.6;
PyInstaller native-library analysis and rejection of Homebrew-only library references.
The app is ad-hoc signed for candidate integrity, NOT Developer ID/notarized.
Linux uses signed Ubuntu24.04 APT packages, transaction-fixed versions and recorded
package inventory, checksummed Deno/appimagetool. The first run must produce a full
reviewable native dependency lock; this is not yet a reproducible approved release.
No FUSE/security workaround is prescribed for end users.

## License findings tied to actual Windows bundle

- 937 files inventoried, 32 Python distributions identified from the exact build PYZ.
  License/notice files for all 32 recovered in supplemental audit folder. This is
  more complete than the previous list of 13; wheel/native transitive review remains.
- CPython license and bundled Tcl/Tk license.terms recovered; Deno2.9.6 MIT text
  downloaded from its pinned upstream tag. Supplemental only: r3 EXE is unchanged.
- FFmpeg9.0.1 full static build is GPLv3, not an LGPL-only binary. Actual -buildconf,
  -L and version outputs retained. Exact core commit bf1b838f2a source downloaded.
  Full corresponding sources/patches/build recipes for its statically linked
  third-party libraries (including x264/x265 and other enabled libraries) remain
  missing. A core tarball alone DOES NOT resolve that obligation.
- VLC3.0.24 source downloaded with official SHA256 match. libVLC and plugin bundle
  must be reviewed separately; copied VLC folder includes full VLC executables,
  plugins and upstream uninstaller. Their source/contrib build provenance and GPL
  versus LGPL component obligations are not yet closed. Do not call the whole tree LGPL.
- Deno MIT text does not replace notices for V8/Rust/transitive runtime components.
- NSIS installer/bootloader and Pillow/native codec plus Python/Tk dependency notices
  require completeness verification. No blanket legal clearance was issued.

Engineering next step: obtain exact upstream corresponding-source/build closure,
or build approved dependencies from a recorded source set. Do not merely delete codec
libraries to change licensing: that can break promised codecs. Have any proprietary
license/EULA and distribution obligations reviewed before public distribution.
No certificate purchase or source-publication decision is made here.
