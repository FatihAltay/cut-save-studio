# Windows beta.7 publication — 2026-10-14

Explicit owner approval authorized push, merge, Railway deployment and publication.
PR #20 merged as `994647d8836a8c7f3e75db4f7893559ac2a5d0ec`.
Tested package source: `e49ac1e44c797d51ce1019da939e89b44db5bdca`.

## Published deliverable

- [Windows x64 beta.7](https://github.com/FatihAltay/cut-save-studio-downloads/releases/tag/v0.2.0-beta.7), release ID 413214278.
- Installer: `CutSaveStudio-0.2.0-beta.7-windows-x64-setup.exe`, 225131479 bytes.
- SHA-256: `6fce37b2fc9e8fbeea48d3ab742e3c65843b70bffecdecb5d20b333fc3d16e6a`.
- Uploaded EXE and checksum asset sizes/digests were checked against downloaded CI artifacts before publication and read back afterward.
- Beta.4 and beta.6 catalog records remain unchanged; beta.6 public artifacts remain available for rollback.
- The user's installed application was not installed, uninstalled or automatically updated.

## Validation

- [Web CI 38641251166](https://github.com/FatihAltay/Cut-Save-Studio---GitHub/actions/runs/38641251166): PASS, all 39 steps.
- [Windows CI 38641225560](https://github.com/FatihAltay/Cut-Save-Studio---GitHub/actions/runs/38641225560): PASS, 17 source/frozen runtime/media/DPAPI/installer lifecycle checks.
- Yandex and Edge real DOM file-drop tests: PASS, Turkish/spaced names, multiple files, invalid types, duplicate busy drops, cancellation, relink and internal editor reorder.
- Native source and packaged callback diagnostics: PASS, generated media and Turkish/spaced paths.
- Local release metadata assertions and five follow-up tests: PASS. Initial sandbox temporary-directory denial was resolved by using the workspace test-output directory and the provided runtime; it was not an application failure.
- 24 dependency distributions and 116 runtime/notice hashes match the verified beta.6 baseline.

## Remaining acceptance and risks

Physical Explorer-to-window mouse gestures were NOT_TESTED: no physical desktop interaction tool was exposed. Automated callbacks/DOM events are not equivalent to that acceptance. Clean-PC human GUI/audio and real Google sign-in remain NOT_TESTED. No macOS/Linux package is published here.

The installer remains UNSIGNED. License closure remains REVIEW_REQUIRED: corresponding-source/build/relink and native/transitive notice coverage are incomplete, unchanged from beta.6. No claim of complete license closure or complete security is made.

The download manifest now selects the verified beta.7 record when the production Windows URL override points to beta.7. Final production deployment and endpoint readback evidence is recorded in the execution report after the manifest PR and URL update complete.
