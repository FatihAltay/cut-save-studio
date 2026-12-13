# File-drop acceptance — 2026-10-14

Base: `db8ffc9a26ccaec12091ada94617e16f0bf1be89` (fresh main checkout).
Local branch: `feat/file-drop-workspaces`.

## Behavior

- Modern desktop conversion/compression/resize, video-to-audio, frame extraction,
  image/PDF and local document inputs accept a file dropped onto the conversion
  workspace. Picker and drop use the same admission, source analysis and existing
  start/queue path. Dropping never starts a conversion automatically.
- Desktop editor accepts multiple video/photo sources throughout its workspace.
  Existing source probing, deduplication and frame indexing are retained. Busy
  and closed editors ignore additional files.
- Desktop visual/music layer cards accept one matching file. The portable-project
  dialog accepts its JSON manifest and multiple original media files, retaining
  manifest validation and SHA256/size-based relinking.
- Web conversion/compression/resize uses the existing `choose`/upload pipeline for
  dropped batches. Editor drops use its staging/confirmation pipeline; source
  relink, project import and visual/music layers have their own nested drop areas.
- File-only event routing prevents browser navigation without consuming internal
  clip/source or text drags. Nested drops do not also add editor sources. Busy
  operations, invalid media, directories and extra files in single-file areas
  remain guarded. Existing 40-file web limits apply to picker and drop.
- Blue drop feedback and picker alternatives remain available. Missing native
  tkdnd produces a picker fallback message. Video download has no import target.

The packaged Modern desktop is covered. Native conversion remains a single-source workflow; multi-file addition
is available in the existing editor/relink and web batch workflows.

## Validation

| Check | Result |
| --- | --- |
| TypeScript `tsc --noEmit` | PASS |
| `development/build_web.py` | PASS, 89 modules |
| All 18 `web/client/test_*.mjs` suites | PASS |
| `web/client/browser_file_drop.mjs` | PASS, real headless Edge, local React UI |
| `test_native_file_drop.py` | PASS, 3 tests, real Tk registration and Tcl path parsing |
| `test_native_drop_workspaces.py` | PASS, real hidden Modern Tk UI and generated media |
| `test_native_resize_ui.py` | PASS |
| `test_native_source_settings.py` | PASS |
| `test_native_layers_ui.py` | PASS |
| `test_native_workflow_ui.py` | PASS, existing queued export and recovery |
| `test_portable_project.py` | 18 PASS, 1 SKIP (Windows fixture symlink permission) |
| `test_sequence_contract.py` | PASS, 5 tests |
| `test_upload_admission.py` | PASS, 25 tests |
| `git diff --check` | PASS |

Frontend build source digest:
`0702633fe7ea87380ba9323c247face81ec55aa7fba5e82786bf8e0787cd15ae`.

Browser coverage includes multiple files, picker/drop parity, 41-file rejection,
invalid type, repeated drops during upload, cancellation, nested layer routing,
project import, internal clip reorder, relink and prevention of external-file
navigation. The browser fixture uses a fake API; backend admission is independently
covered by the existing 25-test API suite. Native tests exercise real analysis and
hash relinking using synthetic media, with isolated settings and output paths.

Reproduce the optional browser test by running Vite on `127.0.0.1:5179`, then
`node web/client/browser_file_drop.mjs`. `PLAYWRIGHT_MODULE` can point to an existing
Playwright installation and `DROP_TEST_URL` can override the loopback URL. This
browser test is intentionally outside the existing `test_*.mjs` CI glob.
The HTML/TSX fixture is not an entry point in the production build.

## Environment and remaining acceptance

- Default sandbox blocked Vite realpath resolution, Edge startup and native media
  preparation. Narrow, approved executions of these local tests passed. No live
  account or production endpoint was used by the new tests.
- Local test dependencies were installed only under ignored
  `development/test-deps`. The initial Starlette 1.8 TestClient required `httpx2`;
  the upload suite ran with Starlette 0.52.1, FastAPI 0.141.1 and the repository's
  httpx 0.28.1/python-multipart 0.0.32. Repository dependency declarations were not
  changed. First native preview run lacked a VLC path; it passed with the existing
  test runtime configured.
- Explorer-to-window physical mouse gestures, macOS/Linux native drops, packaged
  installer acceptance and manual visual review were not performed. Browser tests
  dispatch real DOM drag events; native tests invoke the registered drop callback
  on real Tk widgets. These are not claims of physical OS drag acceptance.
- No push, merge, deployment, release or installed-app change was performed.

Local native evidence: `development/test-outputs/native-drops-1792012702037068000/results.json`,
`native-resize-1792012705936163500`, `native-source-1792012717527141400`,
`native-layers-1792012719756698400`, and `native-workflow-1792012727262984800`
under the same test-outputs directory. These generated fixtures/results are not committed.


## Authorized beta.7 release preparation

After explicit publication approval, the same DOM regression passed in Yandex
with a fresh temporary profile, including Turkish filenames with spaces. Native
source and packaged-entry diagnostics also passed with Turkish directory/file
names. No physical mouse/Explorer automation tool is exposed.

The verified beta.6 packaging commit `477d7710883806949c469ab981abb9727ce6421f`
contained release protections absent from main. This branch carries forward its
DPAPI dependency/assertions, diagnostic failure protection and exact hash-checked
native notice supplement. The source/output-policy changes from that older branch
were not restored. Version is now `0.2.0-beta.7`; beta.6 remains in the public
manifest until the new installer has been independently checked and published.

The new private Windows workflow tests source drops and the frozen
`--scs-drop-check` entry, in addition to prior runtime/media/source/resize/layer,
DPAPI, installer and uninstall-preservation checks on a disposable CI runner.
Starlette is pinned to the verified beta.6 inventory version 1.7.0; 1.8 requires a
different TestClient dependency. All 25 admission tests pass again on 1.7.0.
Unsigned and license REVIEW_REQUIRED disclosures remain; no claim of license
closure or manual clean-PC acceptance is added.
