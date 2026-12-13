# Unified download fix — local review, not a release

Branch: codex/unified-download-fix-20261016. Base: 268b55a (same integrated content used by PR27).

## Confirmed baseline

The supplied beta7 screenshot text matches download_preferences.py's enabled-cookie + empty/missing file precheck, not evidence of a locked browser database. Beta9 still has the separate Audio / Photo / Queue entry and the legacy precheck. Beta9's main video workspace already uses a cookie-free guarded worker; it must not be described as requiring browser cookies.

## Changes

- Four choices within the existing download panel: full video, video cuts, audio and image. The source entry and output directory stay shared. Existing left navigation is untouched.
- Audio and image use the same isolated public-URL worker, with cookiefile/cookiesfrombrowser disabled, public-address validation and the audited transport preserved. Access-denied or login-required responses remain failures; no credential fallback.
- Audio exports MP3/WAV/FLAC/AAC. Image saves a direct image or the source's cover image as PNG. This is **not** multi-image social-gallery selection; the UI hint explicitly says direct/cover image.
- Missing optional cookie files no longer block the legacy public download precheck. Explicit cookie configuration in Settings remains strict. No settings or cookie files are rewritten by this fallback.
- Reuse the existing bundled app_icon.ico for the root and inherited windows, with a delayed reassignment after titlebar construction. No replacement logo was invented.
- New outputs are rendered in owned scratch, then exclusively created with the existing collision-safe publisher. Existing files cannot be overwritten.

## Local evidence

- development/test_unified_download.py: 13 passing tests. Real local MP3/WAV/FLAC/AAC encoding is ffprobe-verified; also PNG dimensions, stale cookies, strict settings, active cancellation, denied sources without fallback, output path confinement and collisions. Cover selection/gallery rejection uses synthetic extractor metadata, not a remote cover-page acceptance claim.
- development/test_unified_remote.py: 5 passing real public HTTPS cases: metadata, full video, one-second cut, MP3 audio and direct PNG image output. MDN shared-assets flower.mp4 (5.055 seconds, 960x540) and balloon-small.jpg are test fixtures; repository license is recorded alongside evidence. No user URL, credentials or personal media were used.
- development/test_unified_locales.py: 248 passing native widget assertions (31 languages, two sizes, audio/image modes, both default production and design-preview startup), with live labels, hints and selector bounds. Translation wording is not native-speaker certified.
- Existing tests: test_desktop_monthly.py 13 PASS; test_queue_atomic_write.py 3 PASS; test_native_durable.py 3 PASS; test_download_guard.py 3 PASS (landscape/portrait 8K locks and active encoder cancellation). Quota initially stalled in sandbox socketpair creation; approved local socket execution passed. SQLite resource/deprecation warnings remain, with no failed assertions.
- development/test_unified_download_ui.py: four modes at 1300x880 and 1050x720; correct control visibility, old panel hidden, shared URL retained, mode selector bounded; no callback errors. Metadata network work is mocked/excluded. Production startup uses the actual constructor; applying the preview-only hidden constructor to production originally left its pane canvas at 1px and produced a failed geometry assertion. The corrected production test passes. Mode selection now uses two columns in both surfaces.
- Web 1 GB output/admission regression suite: 48 PASS. Existing release-catalog synthetic gates PASS; no claim of real release approval from synthetic records.
- Existing prepared-video queue recovery remains verified. New audio/image jobs currently support active cancellation but do not provide a persistent recovery queue.
- Logo provenance: initial production commit c691795, current root and Classic icons share Git blob 6b0de6374c244ef377c317cca008b9de92137aa5; SHA256 80aa1a4547a14a1c45618ddf4ecd25d75079a89dc454a32bce6adde9a6511b24. This proves reuse of the repository brand asset, not independent ownership certification. build_desktop.py now includes the root icon needed by the window-icon helper.
- Screenshot capture returns black frames in this environment. Widget assertions are **not** a visual acceptance pass. Screenshot/icon appearance remains NOT_VERIFIED.

## Remaining before any release

1. Review the actual UI and titlebar logo on an interactive Windows desktop. The supplied screenshot's old generic icon and this change cannot yet be visually compared here.
2. Real-metadata native UI passes in both default production and preview startup: real HTTPS metadata reaches native controls, duration/resolution are available and Start is enabled without callback errors. Earlier 100 ms test-driver mainloop cycles timed out; the established 350 ms driver passes. Mode-only checks still exclude metadata. No claim that the user's original URL now downloads.
3. Native-speaker review remains separate from completed 31-language copy and widget checks. The initial new translation file had encoding corruption and was replaced with UTF-8 before passing tests.
4. Confirm desired image scope: direct/cover is implemented; multi-image galleries are not silently claimed supported.
5. The coordinator conveyed user authorization to publish after checks. The verified free local beta10 Windows candidate is ready with PARTIAL acceptance; source branch is pushed, but no PR, merge, release upload or deployment has occurred. No paid CI or previous-task budget was used. Existing main b37307e1 and published beta9 downloads remain unchanged. Branch Actions API confirms zero runs. PR + main would trigger two 20-minute ubuntu-24.04 jobs; at GitHub's published $0.006/min rate, compute exposure is at most $0.24 for these two runs. Included-minute balance is unavailable with the current credential (billing usage API HTTP 404, user scope required); no credential scope was changed. Approval for this new task's $0.24 cap is pending.

Alternative desktop-coordinate capture showed an occluding unrelated application, not this test window. It was discarded and removed; no personal file was changed. Nonblack pixels are not visual approval. Native window capture remains black, and the computer-use launcher fails with HRESULT 0x80070003. No session/security settings were changed.

## Final local Windows candidate

- Source commit: e224a0d4a58711c1c005aefca5a7ca4250ac5459.
- Version / architecture: 0.2.0-beta.10 / Windows x64.
- Artifact: development/build/beta10-final/candidate/CutSaveStudio-0.2.0-beta.10-windows-x64-setup.exe.
- Bytes: 237032193.
- SHA256: eb75eeeaf3e8f8aff820ce56a24c4a0b48aa8cc53f1ec8c16d183631e7e0611a.
- Authenticode: NotSigned. OS requirement remains Windows x64, clean-system acceptance pending; this host is Windows 11 10.0.26200. No unsupported clean-PC claim.
- Python 3.14.7 / PyInstaller 6.22.3 (matching CI); pinned FFmpeg/FFprobe 9.0.1, VLC 3.0.24, Deno 2.9.6, EJS 0.8.0; all native archive hashes checked.
- Frozen runtime (Tk 9, VLC, media engines, EJS, DPAPI), offline three-cuts/two-files decoding, six quota checks, and synthetic TkDnD checks PASS. Frozen public HTTPS audio and direct artwork worker checks PASS. Source adapter's 13 tests also pass using the exact bundled media engines.
- Installer archive test PASS. All 1014 payload files SHA256-match the built onedir. Extracted EXE runtime/media checks PASS. Installer was not executed; no system installation.
- Human visual/icon/audio, physical OS drag gesture, real production account and clean-system acceptance remain NOT_TESTED. License closure remains REVIEW_REQUIRED, preserving the existing beta disclosure. New audio/image persistent recovery is not implemented.
- Evidence: development/build/beta10-final/candidate-evidence.json, installer-verification.json, runtime.json, media-check/results.json, quota-check/results.json, drop-check/results.json, remote-audio/download-result.json and remote-artwork/download-result.json.
- Older candidate folders development/build/ci/candidate and development/build/beta10-r2 are explicitly marked DO_NOT_PUBLISH.

Pricing source checked: https://docs.github.com/en/billing/reference/actions-runner-pricing

## Visual capture follow-up and approved CI cap

The coordinator relayed explicit user approval for at most USD 0.24 total GitHub CI cost, including retries. This replaces the pending-cost note above. No CI has been started; the full budget remains available. Publication still requires completion of the requested visual acceptance.

Only the test app's own PID-verified HWNDs were inspected. They were mapped, alpha 1, not fullscreen, and returned the correct Cut Save Studio title. After a continuous Tk event loop with delayed capture, window-client captures contained the actual app UI rather than all-black pixels. This separates rendering from the earlier capture failure; the precise cause of earlier black frames is not conclusively established. Pillow's window capture uses a window client device context, not an occlusion-independent Windows Graphics Capture stream.

The live window returned nonzero WM_GETICON handles. Rendering its actual large HICON into a blank bitmap produced the existing silver/blue brand logo, visually reviewed; no generic Tk icon was present in that icon resource. This is native icon-assignment evidence, not a physical titlebar screenshot.

Images: development/test-outputs/own-window-capture/1300-video.png, 1300-audio.png, 1300-artwork.png, 1300-cuts.png and corresponding 1050 files; live-window-icon.png; HWND/PID/geometry evidence in results.json. Client captures show the four shared-URL modes, but some captures have black subregions, so complete visual acceptance remains NOT_VERIFIED. An attempted nonclient frame capture exposed underlying application pixels and was removed, never used as acceptance evidence.

The supported computer-use path is still blocked: no node_repl callable is exposed for @oai/sky, and resetting/retrying cua.getState exits the trusted Node kernel before any app inventory. No helper protocol, security setting change, other-app closure, or desktop/session reconfiguration was used.

Single remaining user action: provide a screenshot of the beta10 application window in the foreground, including its Windows titlebar and four download choices. This will permit actual titlebar/layout review; it will not certify clean-PC, audio, or physical drag/drop acceptance.

Design: installed ui-ux-pro-max was read and used. Two focused searches did not return a precise progressive-disclosure match; context-only controls follow its general forms/feedback and navigation guidance. No new skill was installed.
