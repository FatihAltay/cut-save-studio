# YouTube investigation and recovery candidate — 2026-11-06

Latest result: v3 and v4 are rejected for release acceptance. v4 passed core-path
tests but FAILED real GUI output validation. See YOUTUBE_GUI_V4_ACCEPTANCE.md.
Earlier candidate successes below are historical, scoped evidence, not a complete fix.

## Scope and finding

User confirmed failure occurs in the installed **desktop beta15**; older web
versions also failed. The parent subsequently supplied a URL and 1080p/MP4/Auto
settings from the screenshot. The reported video downloads, and the installed
beta15 validation command fails on that unchanged output (see follow-up below).
The exact GUI session and underlying intermittent decoder defect remain unverified.
Do not describe this candidate as a verified fix for all YouTube failures.

Work is isolated on `fix/youtube-download-resilience`, based on current upstream
`c520f2d`. Original desktop files, installed beta15, production and the separate
C++ migration were not modified. No deployment, publication, merge or PR.

Current upstream already contains the October 22 fresh-YouTube-extraction fix
documented in `YOUTUBE_403_FIX.md`. It must be retained. Global Python lacks EJS,
but the existing development venv has yt-dlp 2026.8.19 / EJS 0.8.0 and Deno 2.9.6
passes diagnostics. Missing global EJS is not evidence of a packaged beta15 bug.

Read-only Railway runtime logs (service Cut-Save-Studio, deployment
55835dd0-c88e-48f0-bfb9-315b37f226ed) contain:

- 2026-11-04 14:58:29 UTC: `extractor_failed`, exit 1.
- 2026-11-05 03:18:28 UTC: `youtube_public_access_blocked`, exit 1.

Old logs do not distinguish bot challenge, authentication, 403 or 429 and do
not include the source. The latter is a recorded category, not proof that the
current desktop issue has that cause. No production download was started.

## Candidate changes

- Primary path: fresh extraction and the existing selected formats.
- Recovery B: after a transient timeout/reset/HTTP 500/502/503/504 only, wait one
  second and resolve/download again. Use distinct partial/output filenames.
- Recovery C: if this also fails transiently, wait two seconds and use the
  remaining already-approved format IDs. At most three extraction attempts;
  single-format and audio-expression requests have at most two. Existing
  per-request HTTP/fragment retries remain one. Parent selection checks remain.
- No retry/fallback after access denial, 401/403/429, private/restricted content,
  policy violations, missing formats or unknown permanent errors. No alternate
  identity, proxy, browser session, CAPTCHA or DRM mechanism.
- Disable yt-dlp's default skipping of unavailable fragments. A missing fragment
  must fail instead of publishing an apparently successful but incomplete file.
- Record an allowlisted failure cause (`http_403`, `bot_challenge`, etc.) in the
  worker error file and server log. Public error categories remain compatible;
  raw signed URLs and extractor errors are never added to server logs.
- Add recovery/guard tests to CI and correct an old regression expectation that
  still expected `extractor_failed` for non-YouTube 403 instead of the newer
  `source_access_blocked` behavior.

## Real-provider evidence

Private artifacts are in the ignored `evidence/` directory. They include resolved
media URLs, so they are deliberately excluded from Git and this report.

| Environment/path | Video | Result |
| --- | --- | --- |
| Original source worker | `aqz-KE-bpKQ` (official Blender Big Buck Bunny) | Inspection and full 144p video + AAC audio succeed before changes |
| Fixed desktop core + DesktopRenderer | `aqz-KE-bpKQ` | 6.88s, merged 14,557,436-byte MKV, 634.624s H.264/AAC, full decode exit 0 |
| Fixed hosted worker rules, **local Windows**, not production | `YE7VzlLtp-4` (Big Buck Bunny) | 5.70s, merged 13,393,785-byte MKV, 596.520s H.264/AAC, full decode exit 0 |
| Installed beta15 EXE `--scs-url-worker` | `YE7VzlLtp-4` | Exit 0, 3,753,637-byte video + 9,655,276-byte audio; worker-only acceptance, not GUI/export acceptance |
| Fixed worker, two injected transport timeouts | `YE7VzlLtp-4`, selector `160/278` | Real third-attempt download selects 278; distinct `recovery-2-download.webm`, AAC audio, merged 14,812,991 bytes; full decode exit 0 |

The fallback test injects the first two errors before any network request. It
proves the recovery path downloads real media; it does not prove these errors
caused the user's failure. No authentication/cookies used. The old yt-dlp test
video `BaW_jenozKc` returned "This video is unavailable"; it was not retried.

## Regression evidence

19 recovery, fresh-selection, diagnostics, runtime and network-policy tests
pass. 20 extended web download and unified desktop download tests pass,
including real synthetic media exports, cancellation, preserved user outputs,
denied-source nonpublication and path containment. A first sandbox run stalled
at Windows TestClient loopback; the owned test process was stopped, then the
unchanged suite passed with local socket access and a 90-second process bound
(8.928s). `git diff --check` passes.

## Alternative engine assessment

- [yt-dlp](https://github.com/yt-dlp/yt-dlp): existing audited integration;
  Unlicense source, bundled dependencies have separate notices. Upstream
  recommends nightly when diagnosing extractor breakage, and documents the
  [EJS/runtime dependency](https://github.com/yt-dlp/yt-dlp/wiki/EJS). Current
  pinned engine passed these real tests, so there is no evidence-based reason
  to change its package/runtime pair in this candidate. Future engine updates
  should be pinned and tested with EJS and the restricted runtime together.
- [pytubefix](https://github.com/JuanBindez/pytubefix): MIT, plausible independent
  YouTube extractor. Not installed/integrated: no reproduced extractor failure
  establishes a benefit, and a second adapter would need the same URL/peer,
  selection, size, lifetime and output validation. It is not a remedy for access
  denial merely because it is another library.
- [cobalt](https://github.com/imputnet/cobalt): separate service architecture;
  repository identifies AGPL-3.0 with component-specific licensing. Not added as
  a public third-party relay or new hosted dependency. That would introduce
  another availability/data-processing dependency without verified benefit.

## Remaining acceptance

See the local package follow-up for subsequent frozen-package and reported-video
tests. No installed replacement or production deployment was performed. Exact
user GUI-session replay, HDR, clean-machine and actual production-provider
acceptance remain unverified. Production access-blocked errors are not solved.

## Local package follow-up

The first isolated onedir build passed frozen runtime and download diagnostics
(UI factory, selection, two-second grouped MP3/WAV/MP4/MOV exports and thumbnail).
Its 360p real-provider test then downloaded format 134 successfully but failed
the final full decode with `download_decode_failed` / H.264 corrupt-frame errors.
This is a newly reproduced failure, not confirmation of the user's missing URL.

On the **same unchanged** downloaded, merged and remuxed files, serial decoder
tests all passed. Auto-threaded full decoding failed again, then passed on the
next identical invocation. This isolates an intermittent FFmpeg 9.0.1 decoding
validation behavior on this host; it does not establish the underlying upstream
decoder defect. Further testing showed serial decoding can also fail intermittently;
the serial-only candidate is not accepted as a complete fix. The final validation
path uses normal decoding first and, on failure, one full `-threads 1 -cpuflags 0`
portable-CPU decode. Both retain `-xerror` and local-protocol restrictions. The
null-output encoder uses the demux time base to avoid rounding variable source
timestamps. Complete decoding must succeed; truncated media is still rejected.
Both attempt exit codes and original failure stderr are retained privately.
Rendering quality, requested resolution and encoding settings are unchanged.

The replacement local package and acceptance results are recorded separately in
`../youtube-local-test-v3/acceptance-summary.json`. No installer is used and no
installed beta15 files are overwritten. Use its `Start-YouTube-Test.ps1` launcher
to isolate USERPROFILE/APPDATA/LOCALAPPDATA/TEMP from real settings and sessions.

The reported URL `https://youtu.be/Zy_5LqLx2LU` was tested with full video, 1080p,
MP4 and Auto codecs. v2's frozen worker plus source validation completed in
223.48 seconds: format 137, 1920x1080, H.264/AAC, 239,031,535 bytes, 1060.826621s,
31,643 frames. Re-running **the installed beta15 FFmpeg and its original validation
arguments** on that unchanged result immediately failed with corrupt decoded
H.264 frame / exit -1094995529. This reproduces a validation failure on the reported
video, not an access/provider failure. It is not a full replay of the user's GUI
session, and the underlying decoder/host cause is not established.

Image inspection is blocked: Library prepare_materialize returned a transfer for
libfile_46de36b272e881919480fc956e8f91cf, but the current official materialization
helper failed on Windows at `os.setxattr` (AttributeError). No final image file was
installed. The screenshot URL/settings therefore come from the parent message,
not my independent visual verification. No alternate download bypass was used.

### Final local candidate acceptance

- Final code commit: `c7588196d49695888532a64848a989e96db73223`.
- `youtube-local-test-v3` built successfully, no installer or publication.
- Frozen runtime and synthetic download/export diagnostic both exit 0.
- Frozen worker 360p + source parent using bundled engines: PASS, format 134,
  640x360 H.264/AAC MP4, 25,589,932 bytes, 596.520408 seconds, 11.97s test time.
- Reported 1080p video's full portable strict decode: exit 0, empty stderr,
  269.678 seconds. The exact same output failed the installed beta15 validation
  command. This fallback is slow but does not skip decoding or ignore errors.
- 41 targeted regression tests pass; missing fragments never complete and
  truncated media fails both validation paths. `git diff --check` passes.
- Embedded bytecode for media validation, recovery, error classification and
  URL worker matches the tested source (order-independent constant comparison).
- Installed beta15 EXE and legacy settings file hashes remain unchanged.

The final package's `acceptance-summary.json` records precise test scopes and
limitations, and `SHA256SUMS.txt` identifies the executable. Use only its isolated
launcher; v1/v2 directories are marked superseded. This is a test build of the
existing Python application, not the separately requested C++ port.

### Superseding final-package 1080p retest: FAILED

The user explicitly confirmed URL Zy_5LqLx2LU. The final v3 executable's frozen
worker was rerun with full video / 1080p / MP4 / Auto codecs and source parent
validation using its bundled FFmpeg. It failed after 127.93 seconds with
`download_decode_failed`. Both primary and portable CPU full decode attempts
returned unsigned 3199971767 (signed -1094995529). Thus the fallback is NOT a
reliable fix on this host, despite earlier passes. Do not release or recommend
v3 as a completed fix; its acceptance summary is now REJECTED_FINAL_1080P_RETEST.

Primary stderr: `Reference 4 >= 2`, `error while decoding MB 82 59, bytestream 382`,
then `corrupt decoded frame` and `Invalid data found when processing input`.
Portable stderr also reports `corrupt decoded frame` / the same invalid-data
exit. Raw logs are under ignored evidence/user-video-v3-final/download.
The final and previous v2 output SHA256 are identical:
B10F735185464FE3C7D90CAA9426ABC1BCE21A999AE8B2B55EC89FFBEA60FEDE.
Therefore no new download-byte difference explains this pass/fail difference.
Decoder/host instability versus stream conformance remains unresolved.

The resulting 239,031,535-byte file has representative decoded pictures at 5,
530 and 1055 seconds (visually inspected), and a 10-second audio sample at 530s
decodes with mean -26.5 dB / peak -10.4 dB. These spot checks do NOT prove complete
playability. Full strict validation failed, so completeness acceptance is withheld.
Earlier v2 metadata: 1920x1080 H264/AAC, 1060.826621s, 31643 frames; identical final
bytes do not supersede the failed final validation.

GUI attempt: bound exact v3 window 598632, raised its empty initial form. Before
URL input, computer-use returned `user input was detected in this window`; the
fresh screenshot showed active DaVinci Resolve work over the test window. Stopped
GUI input to preserve user's work. No final GUI end-to-end pass is claimed. The
isolated test window remains open. Installed beta15 EXE and legacy settings hashes
remain unchanged. No install, publication, or production changes occurred.

### Controlled decoder comparison and v4 compatibility candidate

Test input remained SHA256 B10F735185464FE3C7D90CAA9426ABC1BCE21A999AE8B2B55EC89FFBEA60FEDE.
All commands retain -xerror, local input protocols, full duration, and both video
and audio streams. The desktop remained in ordinary user use; tests are on one
host, not an isolated hardware laboratory. Some later checks ran concurrently.

- FFmpeg 9.0.1 full, automatic decoder threads: 0/2 pass. One process access
  violation (0xc0000005), one invalid-data decode failure.
- FFmpeg 9.0.2 essentials, automatic threads: 0/2 pass; both access violations.
- 9.0.1 single decoder thread: 2/2 pass, 121.92 / 114.99 seconds.
- 9.0.2 single decoder thread: 2/2 pass, 165.82 / 150.18 seconds.
- 8.1.2 essentials, automatic threads: 5/5 pass, about 13-14 seconds.
- 8.1.2 full, automatic threads: 3/3 pass, about 14-15 seconds.

Windows Application event 1000 independently confirms ffmpeg.exe access
violations in 9.0.1 and 9.0.2. The host is i7-14700KF. This is not sufficient to
attribute the issue to hardware: Intel's published 13th/14th-generation
instability advisory is a possible avenue, not a diagnosis. No BIOS, CPU,
security, or system settings were changed. The evidence supports a host-specific
FFmpeg 9 compatibility problem; it does not establish a universal upstream bug.

A separately allowed source format 399 (1080p AV1) was downloaded with the final
v3 worker, merged with AAC into MP4, and completely decoded with both streams:
9.0.1 single-thread 2/2 pass (254.49 / 242.24 seconds); 8.1.2 full automatic 2/2
pass (27.77 / 27.34 seconds). It has 31643 video frames, video duration1060.777741s,
audio duration1060.826848s. This is an alternative tested source, not an access
bypass, and no new automatic fallback after local decoder errors was introduced.

A new isolated package youtube-local-test-v4 uses the existing candidate Python
code plus official-linked Gyan 8.1.2 full ffmpeg/ffprobe. Reproducible archive and
binary hashes are pinned in development/youtube_test_engine.json. Package
licenses are retained by the standard build pipeline. Installed beta15 remains
unchanged. This is a local compatibility candidate, not a production rollback.

Real reported-video test with v4 frozen worker + source parent + bundled 8.1.2
engines: PASS in143.67s; format137; MP4 H264/AAC,1920x1080,1060.826621s,31643frames,
239031536bytes. Downloaded video and audio each have identical hashes to v3;
remuxed container bytes differ due engine metadata. No re-encoding or quality
reduction occurred. This is not a live GUI end-to-end claim.

41 relevant regression tests pass against 8.1.2 (10.800s), including missing
fragment rejection and strict truncated-file rejection. Frozen runtime and
synthetic download/export diagnostics both exit0; grouped 1-2s +4-5s MP4/MOV,
MP3/WAV and thumbnail outputs pass. Embedded core module bytecode matches source.
The actual user-facing GUI test remains blocked by active user work; no further
GUI input was attempted. No production test, installation, publication or C++
migration is included.

Official sources: https://ffmpeg.org/download.html and
https://www.gyan.dev/ffmpeg/builds/ (both release versions and licenses);
https://www.intel.com/content/www/us/en/support/articles/000102331.html
(hardware advisory, not causal proof for this host).

Final v4 output additionally passed three explicit full video+audio strict decodes
(13.06,12.89,12.86 seconds), all exit0, empty stderr. Its 1055-second frame was
visually inspected. These support complete decoding, not a subjective listening
or GUI playback test. The extra old-portable matrix experiment was stopped
incomplete after the useful comparisons; it is counted as neither pass nor
failure. Original installed EXE and legacy settings hashes remain unchanged.
Package README-TEST.txt, acceptance-summary.json and SHA256SUMS.txt are under
../youtube-local-test-v4. Launch only Start-YouTube-Test.ps1 for isolated user
acceptance. v3 remains rejected. No background diagnostic processes are intended
to remain after this investigation.
Clarification: the first old-portable repeat completed successfully in281.07s before shutdown; only the additional second repeat is incomplete. Final process inventory confirmed no test FFmpeg remains.
