# v5 cut acceptance — 2026-11-06

Five real-source cut cases passed using v5-matched source desktop renderer and
shared download finishing, with the v5 bundled FFmpeg 8.1.2 engine. No code change
was needed in this test round. No mouse/keyboard interaction, installed-app
modification, network redownload, or production deployment was performed.

Source is the exact 1080p H264/AAC MP4 saved by the successful v5 GUI run of
https://youtu.be/Zy_5LqLx2LU. SHA256:
3f30ddc1ba05b81ef537b0987207b6524fba6fb43525459191ef2c7ed16748f3.

| Case | Requested interval(s), seconds | Output | Total test time |
| --- | --- | --- | --- |
| Short | 10.25–11.75 | 45 frames, 1.509s | 107.79s including first source index |
| Long | 120.125–180.125 | 1790 frames, 60.006s | 97.43s |
| Joined | 10.25–15.25 + 60.125–65.125 | 298 frames, 9.990s, single MP4 | 15.94s |
| LUFS normalization | 30.25–40.25 | 298 frames, 9.990s | 16.09s |
| Very short normalization | 40.25–40.45 | 6 frames, 0.202s | 2.39s |

All outputs were 1920x1080 H264/AAC MP4. The real renderer checked exact resolved
frame counts, bounded duration difference, codecs, and strict full video/audio
decode before returning success. All decode exits were 0. Requested timestamps
were mapped to source frame boundaries, not silently treated as integer seconds.
The initial 31,643-frame timeline index took 105.50s and was reused in later cases.
The 60-second output required 97.20s for rendering and verification: performance
remains a limitation even when output is correct.

The 10-second normalized output measured -14.0 LUFS, -1.9 dBTP and -1.949 dBFS;
its configured -1dB ceiling passed verification. The 0.2-second case was reported
as short_or_unmeasurable_loudness: source LUFS null and output meter -70.0 are not
evidence of meeting a -14 LUFS target at that duration. Its decoded audio peak
was -2.0 dBTP and ceiling validation passed. No false loudness claim is made.

Initial harness attempt failed before encoding because the sandbox's default
Temp directory denied FFmpeg capability-probe access (WinError 5). The test-only
TEMP/TMP location was corrected to an owned workspace directory and all five
cases reran successfully. This was a harness/environment failure, not a proven
application defect; the initial evidence is retained separately.

Evidence: evidence/v5-cut-matrix-retry/acceptance.json and per-case output,
edit-logs, filter plans and decoded-media reports. Initial harness evidence:
evidence/v5-cut-matrix/acceptance.json. Test driver: evidence/run_v5_cut_matrix.py.

Limits: no fresh GUI Cuts-tab interaction; no new full network-to-cut GUI run;
no separate ZIP case; long here means 60 seconds, not hours. The user's specific
cut failure had no supplied interval/settings, and was not reproduced by these
five cases. Therefore do not claim its exact cause was found. Earlier intermittent
normal FFmpeg decoder crashes and fallback latency remain unresolved risks.
