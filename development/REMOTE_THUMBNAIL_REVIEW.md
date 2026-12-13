# Real remote thumbnail verification

Source: https://archive.org/details/BigBuckBunny_328
The source page identifies the work as Big Buck Bunny and links CC BY 3.0 US:
https://creativecommons.org/licenses/by/3.0/us/

`development/test_remote_thumbnail.py` passed twice against the live service.
No synthetic image or substituted metadata was used. The guarded existing
worker returned title Big Buck Bunny, duration 596.45 seconds, extractor
ArchiveOrg and a decoded 160×110 JPEG from:
https://archive.org/download/BigBuckBunny_328/BigBuckBunny_328.thumbs/BigBuckBunny_000001.jpg

PNG-only export produced a 380-byte PNG with identical decoded RGB pixels and
dimensions. SHA256:
`e70ee708fc58dc214de32f1dfb6ae10c6399e8a387417166c829e2e4423f2b04`
The second run preserved the first file and published `Thumbnail (1).png`.
Measured worker operations: one `inspect`; video `prepare` calls: zero;
durable queue additions: one. Full evidence is in the ignored
`development/test-outputs/remote-thumbnail/results.json`.

## Read-only implementation review

`web/url_worker.py` performs one extractor analysis and derives the title,
duration, formats and thumbnail candidate from that same result. Downloading
the image requires its own guarded HTTP request; one analysis does not mean
one HTTP request. The sanitized extractor result is retained in the owned
session directory. `DesktopJob` maps the downloaded image to an owned path.
`WorkspaceSession` reuses cached extractor information when video preparation
is required, and PNG-only exports bypass video preparation. Generic sources
without a reported duration can require one bounded local preparation/probe
in the same session; this ArchiveOrg test did not need it.

## Quality limitation and presentation proposal

The actual service image is nearly black. The current shared `best` selector
ranks preference and area, with first candidate winning equal scores. Here
that chooses the first-second thumbnail. Retrieval and PNG conversion are
correct, but this is not useful-poster visual acceptance. Do not claim that
every provider supplies a good cover. No frame extraction, substitute image,
production code or layout change was made for this test.

Suggested checkbox copy for the user's next review:
- Turkish: **Kapak görselini de indir (PNG)**
- English: **Also download the thumbnail (PNG)**

Keep this as the existing optional checkbox, not a media category. If accepted,
apply a concise equivalent in all 31 locales and recheck narrow/RTL layouts.
Current submitted screenshots and production UI remain unchanged.

No package, paid CI, release, main/manifest or deployment action was taken.
