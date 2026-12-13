# v5 real GUI acceptance — 2026-11-06

Status: GUI PASS WITH REMAINING RUNTIME/PERFORMANCE RISK.
Code efe7295; isolated frozen v5 package. No installed-app modification or publication.

The user authorized desktop interaction again. Launched the isolated v5 GUI,
entered https://youtu.be/Zy_5LqLx2LU, visually confirmed Full, 1080p, MP4,
FPS Auto, video Auto, audio Auto, and clicked Start once. GUI showed Processing,
then Saved with the final filename. No unexpected user intervention occurred.
The interactive part ended with the success state visible.

Approximate click-to-save time: 7m10s (about 10:53:08–11:00:17 local +03:00).
Queue ID 77efd00a542f48bdb94d1f27437a5403. All output stayed in the test profile.

Output: 239,031,536 bytes; 1920x1080; H264/AAC; 31,643 video frames;
1060.826621 seconds container/audio, 1060.777 seconds video; lossless remux.
SHA256 3f30ddc1ba05b81ef537b0987207b6524fba6fb43525459191ef2c7ed16748f3.
Identical bytes to the previously successful desktop-core output.

Source primary decode failed with 3199971767 (-1094995529), Reference 6 >= 2,
error while decoding MB 43 47, bytestream 1171; portable complete retry passed.
The final output also required the shared fallback (primary log appeared);
queue records full final decode exit 0. Temporary renderer logs were cleaned
by normal queue completion, so its primary exit code was not retained here.

Independent post-save checks:
- ffprobe recognized both complete video and audio streams and duration.
- Normal full decode crashed after 3.62s with 3221225477 (0xC0000005).
  This was NOT counted as a passed validation.
- Independent full decode with -threads 1 -cpuflags 0, -xerror and all video/audio
  streams passed exit 0 in 271.71s, with zero stderr bytes. File hash unchanged.
  No skipped frames/errors or relaxed integrity checks were used.

Evidence under evidence/gui-v5/: queue-final.json, published-acceptance.json,
independent-portable.json, independent-portable.stderr.log, source-diagnostics/,
installed-preservation.json. The original installed beta15 executable and user
settings SHA256 values still match the pre-test baseline.

Limits: one real GUI whole-video case, not universal provider reliability;
no new GUI cut/download matrix or web deployment test. Independent default
FFmpeg remains intermittently unstable. Guarded full fallback can recover this
case but takes minutes; both attempts failing still rejects the output.
No manual playback/listening test was performed; both streams were fully decoded.
44 regression tests and frozen runtime/source-match checks passed earlier.
