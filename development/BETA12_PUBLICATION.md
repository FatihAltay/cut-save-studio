# Windows beta12 publication evidence

- Version: `0.2.0-beta.12`
- Exact installer source: `a89d7a1a218051064e301321b3575d41b9d50e28`
- Installer: `CutSaveStudio-0.2.0-beta.12-windows-x64-setup.exe`
- Bytes: 228926072
- SHA256: `c840688091dfa1ca59ca20cad1b3fe90390d4b6adf3b39ebe8e0f0de2abb5435`
- Candidate CI: https://github.com/FatihAltay/Cut-Save-Studio---GitHub/actions/runs/39400863945
- Package acceptance: 21 checks passed.
- Public download: https://github.com/FatihAltay/cut-save-studio-downloads/releases/download/v0.2.0-beta.12/CutSaveStudio-0.2.0-beta.12-windows-x64-setup.exe
- Public bytes and SHA256 independently match the accepted candidate.

Web CI for the installer source passed, including frontend checks, the 178-case
conversion matrix, Docker build and in-container photo options.
Fresh local evidence covers 61 broad-suite files across initial and corrected
runs, eight editing regressions, 31 JavaScript files, and the production/account
checks. This is not a claim of one uninterrupted 61-file run.

The first candidate was rejected for a missing bundled audio policy and acceptance
fixture defects. The second candidate includes the policy asset and corrected
active-launcher, quota-accounting and Tk initialization checks.

The installer is unsigned. Clean-PC human GUI/audio, physical OS dragging and
real production-account acceptance remain untested. Existing license
corresponding-source/build/relink and native/transitive notice review remains
REVIEW_REQUIRED. macOS and Linux binaries remain unchanged; iOS and Android were
not tested. External download services are not all certified by these checks.
