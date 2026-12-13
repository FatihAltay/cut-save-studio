# Portable web → desktop projects (candidate source)

## User workflow
1. In the web rough editor or converter, download the desktop project file. The browser draft remains unchanged.
2. Run a desktop build containing this importer. Choose **Web projesini aç / Open web project** and open `Cut-Save-project.cssproject.json`.
3. All saved cuts, captions, layer placement/timing, audio mix, source identities and per-file conversion recipes are retained. Missing sources show their original names; an unnamed source shows `Missing file N`.
4. Select one original media file. Other matching regular files in that same folder are relinked automatically, including renamed originals. No subfolders or symlinks are scanned. Matching requires the complete SHA-256 digest and byte size, never a filename alone. Select another source if some remain missing.
5. Choose a local output directory and render. The importer does not adopt any output path from a project file. Original files are not moved, overwritten or deleted.

The portable file contains project metadata only, at most 16 MiB. Existing project archives also contain metadata only; there was no reusable media ZIP/export path. Media must be available locally. No private media downloads, account credentials, browser handles, custom protocol launch or automatic account sync are added. Same-account project synchronization is a separate feature requiring a desktop storage/authentication design.

## Compatibility and limits
- This is new candidate source on the beta.6 source tree. It does not update an installed executable. Installed beta.4 does not contain this importer.
- The import screen supports reviewing and rendering the saved composition/recipes. Missing media is shown as a named list, not as blocks on the existing native timeline. This handoff does not yet support further native trimming, reordering, caption/layer editing, conversion-recipe editing or an imported undo/redo history. Those edits remain available in the original web project; export a fresh project file after changing them. No existing open native project is cleared or overwritten.
- The existing `/uygulama` page remains the download destination. Its published package may predate the importer. The download action must not promise that an older package can open the project.
- Native rendering has no hosted 5 GB output ceiling or fixed web processing timeout. Actual disk/memory, codec availability, image/canvas security budgets and bounded project metadata/indexing still apply.
- Version 1 imports at most 40 sources/conversion items and 200 edit clips, matching the originating web project. Exact indexing has a 2,000,000-frame memory ceiling. Folder matching inspects at most 4,096 entries and never descends recursively.
- A changed or missing source blocks rendering until an exact match is selected. Cancellation keeps the saved composition and prior verified bindings. Every render rehashes the source files; a filename or preserved modification time cannot bypass identity checks.
- Native source timestamps stay exact, including nonzero initial timestamps. They are normalized only for comparison with the web's relative project timestamps.

## Implementation boundaries
- `portable_project.py`: versioned strict JSON allowlist, duplicate-key rejection, full-digest identity, safe same-folder relinking.
- `native_project_render.py`: headless adapter to the existing native render/image engines; native two-pass compression; explicit local output directory.
- `native_project_handoff.py`: file-picker-driven import/relink/render screen with background hashing/rendering and cancellation.
- `modern_workspace.py`: two-line importer installation hook.
- `web/client/src/desktop_handoff.ts`: sanitized metadata-only serialization/download helpers used by the web UI.

## Verification
Run from the source directory:

    python development/test_portable_project.py
    node web/client/test_desktop_handoff.mjs
    node web/client/node_modules/typescript/bin/tsc --noEmit -p web/client/tsconfig.json

The Python suite exercises malformed versions/manifests, path and token fields, duplicate JSON keys, changed content with unchanged filename/size/mtime, missing and renamed originals, same-folder matching, duplicate filenames/content, no recursive scan, symlink rejection, cancel preservation, frame-index mismatches, normalized nonzero timestamps, output folder safety, and real synthetic native renders/conversions.

Actual media verification includes exact mixed photo/caption/layer/music output in MKV/FFV1, target-size/resized H.264 MP4 conversion, 96 kbps MP3 conversion and resized lossless WebP conversion. The JS suite preserves exact project/recipe state and strips paths/tokens. Set `HANDOFF_FIXTURE_DIR` when running it to emit actual TypeScript-generated edit/conversion manifests for Python import interoperability checks.

### Known baseline / unverified stages
The cloud FFmpeg 7.1.5 environment reproduces a pre-existing mixed MP4 final-packet problem: metadata advertises 90 frames while full frame decode returns 89. The importer does not weaken the renderer's exact-frame validator or silently switch the requested codec/container. The mixed-media proof therefore explicitly requests MKV/FFV1; a separate ordinary MP4 two-pass conversion passes. The baseline MP4 issue requires release-engine acceptance.

The GUI module compiles, but desktop GUI execution was not run in this cloud environment (customtkinter is not installed). No Windows/macOS installer was built, installed or signed; no user computer was accessed; no remote deployment or publication was performed.
