# YouTube cached inspection failure — 2026-10-22

Installed beta14 (yt-dlp 2026.8.19) successfully inspected public video
`rz1B4B2yBZY`, then failed twice downloading selection `313/401/625` with HTTP
403. Its saved inspection metadata was reused by the media worker.

Controlled tests used the existing audited Urllib transport and Deno, no
browser cookies, no authentication, no access fallback, bounded downloads and
sequential execution. Official PyPI yt-dlp 2026.10.21 was installed only into an
isolated comparison directory, not into the app or its environment.

| Extraction path | 2026.8.19 | 2026.10.21 |
| --- | --- | --- |
| Saved inspection data, original format selector, first media chunk | HTTP 403 | HTTP 403 |
| Fresh metadata, original format selector, first media chunk | PASS (313, 10241 bytes) | PASS (313, 10241 bytes) |
| Fresh metadata, smallest video | PASS (270019 bytes) | PASS (270019 bytes) |

Direct 1KB range probes of saved format URLs also succeeded. Therefore this is
not proof of URL expiry or a removed/private video. The demonstrated failing
path is reuse of resolved inspection state; the precise upstream rejection
mechanism remains unknown. Updating yt-dlp alone did not fix that path, so
production dependency pins remain unchanged.

The worker now performs a fresh YouTube extraction for video and separate audio
downloads. Generic-source reuse remains. This happens before downloading and
does not retry denied access. Existing selection validation, network guards,
limits and cleanup remain. HTTP 403/429 classification receives the original
source context, so errors without the word 'YouTube' reach the existing explicit
access-denied UI message rather than the generic source error.

Validation: five new regression tests PASS; complete web-output/admission suite
48 tests PASS; git diff --check PASS. The earlier admission stall was isolated
with a 35-second faulthandler trace to Windows asyncio socketpair/accept before
route execution. A single bounded run with local socket access passed in 0.921s;
no test assertion was weakened.

The actual fixed worker ignored a deliberately unusable saved inspection file
and downloaded the full 90-second source twice: low-resolution VP9 256x144 and
original selection `313/401/625`, which selected 313 (VP9 3840x2160 at 30fps,
135292533 bytes) plus Opus audio (1418547 bytes). High-resolution download took
7.38s. Copy-remux produced a 136712219-byte MKV. Full single-thread FFmpeg decode
with -xerror and demux time base exited zero without warnings. Its 2700 video
and 4501 audio packets had no backward PTS or non-increasing DTS; video end
89.999s and audio end90.014s differ by15ms (audio preroll -7ms).
The earlier low-resolution null-output timestamp warnings also disappeared when
the diagnostic preserved the demux time base; the downloaded media was unchanged.
This is packet/decode evidence, not a subjective lip-sync/playback assertion.
Long videos, changing YouTube responses, other formats, restricted videos and
intermittent network failures are not covered by this single 90-second source.
Frozen-package acceptance is run by the beta15 private Windows candidate workflow.

No merge, publication, installation, restart or user-file deletion. A new EXE is
required to deliver the fix to frozen desktop installations. Disk free space
remained above 818 GB, well over the 100 GB floor.
