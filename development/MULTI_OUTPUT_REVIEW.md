# Current source review: one scope, multiple outputs

Publication remains STOPPED. No new installer, CI run, release, main/manifest or
deployment is authorized by this review. Earlier beta10 and category-mode
screenshots are superseded and do not represent acceptance.

The default desktop entry uses the canonical application factory. The download
screen now has only Whole/Cuts (Turkish: Tamamı/Kesitler), with format checkboxes
for MP4, MOV, MKV, WebM, MP3, WAV, FLAC and AAC. Each chosen format exposes
compatible codec settings; audio exposes bitrate or sample rate. Optional PNG
uses the source thumbnail, independent of time cuts, not a video frame.

One inspected source and one durable queue entry serve the selected formats.
Existing joined/separate cut groups expand for every audio/video format.
Completed outputs have hashes and resume skips them. Exclusive publication
preserves colliding files. Thumbnail fetch failure does not fail the video.
No new per-format quota reservation was introduced; existing quota policy is
unchanged, not a new claim of download quota enforcement.

The centered content cap is 820 logical units. The existing rail marker remains
3×24 at x=0, with only its neutral theme color applied. Cut Save Studio and the
existing slogan remain; the Turkish heading is exactly Video İndir.
Scope and thumbnail copy have explicit entries for all 31 existing locales.

## Evidence

- `test_multi_output` plus `test_audio_scope`: 7 passing tests. Real local media,
  selected ranges, MP3/WAV/MP4/MOV + PNG, invalid options, collisions,
  cancellation/resume, and audio cuts around hour two of a synthetic 3-hour
  source. This is not a 3-hour network video benchmark.
- `test_multi_output_remote`: real HTTPS MDN flower source, one inspection,
  one prepare call and one queue entry; four formats preserve the chosen
  0.5–1.5 + 3–4 second ranges (2.000/2.002 seconds).
- `test_unified_metadata_ui`: real HTTPS link entered in the canonical native
  UI; Start invoked and four complete formats produced with duration checks.
  A repeated-mainloop test harness timed out once; the final single-loop
  predicate harness passes. Missing test output directory was also corrected.
- `test_unified_download_ui`: six scope/width transitions preserve selection;
  synthetic thumbnail preview/PNG selection and missing-audio state verified.
- `test_unified_locales`: 186 passing combinations, 31 languages × two widths
  × CTk widget scaling 100/125/150%; scope/thumbnail copy and horizontal bounds.
- `test_product_startup`: 15 passing states through `desktop_entry.main` with
  no arguments, including both themes, 1300/1050 widths, three widget scales,
  archive and multiple selected formats. Own-process window captures only.
- 32 regression tests pass: desktop monthly quota, atomic queue writes,
  durable queue, guarded downloads and standalone media export. Existing
  Starlette deprecation/unclosed sqlite ResourceWarnings remain nonfatal.
- `git diff --check` passes.

Evidence JSON and PNG files are under `development/test-outputs/` and excluded
from source control. Product captures are in `product-scope/`, including
13-multi-dark-1300-1.png and 14-multi-light-1300-1.png.

## Limits and remaining acceptance

These are source-running Windows/Tk checks, not new packaged runtime acceptance,
physical monitor DPI testing, macOS/Linux device testing or linguistic review.
The real HTTPS fixture provides no thumbnail; thumbnail UI/PNG tests use an
explicit synthetic local image. Real service thumbnail retrieval has not been
accepted end-to-end. User visual acceptance remains pending. No paid service,
Apple membership, new credentials, personal file change or restart was used.

Design references and skill usage are recorded in DEFAULT_DESIGN_REVIEW.md.
Its older category-mode section is historical; this document defines the
current interface and acceptance evidence.
