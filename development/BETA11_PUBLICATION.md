# Windows beta11 publication

The owner accepted the submitted source screenshots and explicitly authorized
publication and deployment. This supersedes the earlier STOPPED statements in
historical design reviews. Rejected beta10 and the first beta11 candidate remain
DO_NOT_PUBLISH. Only the second, corrected beta11 build is used.

Source commit: `3031ed0b73d43916ebfcc1e947460d7e9688df41`.
Version: `0.2.0-beta.11`; architecture: Windows x64; unsigned.
Installer: `CutSaveStudio-0.2.0-beta.11-windows-x64-setup.exe`.
Bytes: `237020505`.
SHA256: `7c662a2407cc33e0538593977ef340d0157ff00033dc06224a15a19ac7bd9859`.

The installer was built locally with existing tools. All 1,014 payload files
match the built bundle by hash. Extracted runtime, media and multi-output
diagnostics pass. Selected 1–2 + 4–5 second ranges produce two seconds in MP3,
WAV, MP4 and MOV, with independent PNG output. Packaged quota/offline,
synthetic drag/drop, optional stale-cookie, remote audio/artwork and DPAPI
roundtrip checks pass. FFmpeg/ffprobe 9.0.1, VLC 3.0.24, Tk 9.0 and Deno/EJS
readiness were measured in the packaged runtime.

Actual no-argument EXE launch was inspected using an isolated profile and an
own-process screenshot. An old delayed Home override was discovered in the
first candidate and corrected before the second build. The final default is
Video İndir, with the approved neutral design, original branding/slogan and
3×24 rail marker. The thumbnail checkbox now has a short action label in all
31 locales; 186 language/width/widget-scale checks pass. The existing icon
assets remain included. These checks do not certify physical monitor DPI.

Web 1,000,000,000-byte video output and monthly quotas are unchanged and their
local regression tests pass. Existing Mac ARM/Linux beta9 and Windows rollback
artifacts are preserved. No new native cloud build or credentials were used.

Physical clean Windows/macOS/Linux acceptance, physical OS drag gestures and
production-account acceptance remain NOT_TESTED. Installer payload extraction
was tested; an installation on a clean personal Windows machine was not.
Existing license corresponding-source/build/relink/transitive notice review
limitations remain REVIEW_REQUIRED, not silently marked complete.

GitHub Actions budget: USD 0.24 total approved, no automatic retries. Standard
Linux rate checked at https://docs.github.com/en/billing/reference/actions-runner-pricing
is USD 0.006 per rounded minute. The web job timeout is 18 minutes; two expected
runs (PR and main) reserve USD 0.216 before any included allowance. Actual run
IDs/durations and final live verification are recorded separately after finish.
