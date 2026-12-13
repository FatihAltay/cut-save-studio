# AdSense readiness audit — preparation only

Base: `7bea23a` (main, PR #29). Branch: `fix/adsense-readiness-audit`.
No application submission, ad purchase, ad activation, CMP installation, deployment,
DNS change, payment integration or paid CI run is part of this change.

## Findings and scope

- The web product accepts uploaded media. Its old URL download/channel API routes
  return 410 and URL download capability is false. `/uygulama` still describes
  and distributes a desktop application with URL downloading. That scope needs
  a product decision and policy review before advertising. A rights warning does
  not establish compliance. This patch does not hide or remove that functionality.
- Existing conversion tools are functional and have useful technical information.
  Many conversion landing pages share the same format/limits/example template.
  That is an improvement opportunity, not proof of why Google rejected the site.
  No new template pages or unsupported claims about approval are added.
- Two popular pages now have specific TR/EN guidance in the existing collapsed
  details: MP4 audio extraction, absent audio, lossy re-encoding, track limits,
  MKV remux versus this tool's re-encoding, compatibility and output checks.
  Measured synthetic examples are labeled as examples, not compression promises.
  Other languages retain existing content/fallback behavior.
- Raw HTML previously omitted the legal navigation rendered by React. Privacy,
  terms, contact and about links are now present without JavaScript. Legal
  paragraphs also retain their boundaries in the server-rendered document.
- Privacy now explicitly states the implemented retention: queue protection for
  7 days after the record's last update; base cleanup of idle uploads/finished
  jobs outside the queue after 1 hour. Active work/outages can delay cleanup.
  Evidence: `web/durable_queue.py:RETENTION/protected`, `web/server.py:TTL/reap`.
  This does not claim guaranteed storage or access throughout the period.
- Publisher authorization in `ads.txt` is independent of ad activation. The
  parent research task verified the live DIRECT publisher entry matches the
  homepage publisher ID. No publisher or slot value is changed here.
- The existing AdSlot loads code when the environment config and a local ad
  preference are true. That preference is **not a Google-certified CMP**. It
  currently has no supported-language allowlist or page/state policy gate.
  Keep advertising off. Before activation, separately implement/verify CMP,
  applicable privacy disclosures, supported content languages and placements
  away from upload/convert/download controls, status and error screens.
- Canonicals use the validated production origin, robots references the sitemap,
  API paths are disallowed, and unknown pages return HTTP 404 plus noindex.
  Language-query variants currently canonicalize to the same route, with no
  hreflang setup; this is recorded, not changed without a language indexing plan.
- About/contact/privacy/terms exist. No operator biography, corporate identity or
  contact detail was invented. Actual contact email delivery was not exercised.

## Validation

Existing pinned Python environment and unchanged frontend build from the prior
checkout were reused; no package installation or new frontend build was needed
for these server-only content changes. Tests use isolated data directories and
small generated fixtures, not user media or third-party video downloads.

Passed after the changes:

- `test_landing_acceptance.py`: 4 tests; all registered locale contracts,
  focused guide content, legal navigation, real 404 and API error separation.
- `test_seo_production.py`: all 7 groups; public route metadata, discovery,
  default-off ads, host/origin/CSRF, storage/configuration and real MP4 to MP3.
- `test_conversion_walkthroughs.py`: real upload/job/result/full decode for
  MP4 to MP3 and MKV to MP4; silent MP4 to audio rejected with 422.
- `test_web_product_split.py`: retired URL routes, actual PNG to JPEG,
  current platform release redirects and unavailable-platform errors. Its old
  assertion that no packages were published was stale; the test now follows
  the published catalog without fetching packages or changing beta11.
- `test_web_editor.py`: 8 groups; three synthetic sources, seekable previews,
  mixed frame rates, ordered clips, silent source, decoded output colors,
  ownership/invalid cuts, small long-duration fixture, unchanged source hashes.
- `test_web_output_1gb.py`: 48 tests; `test_monthly_usage.py`: 16 tests.
- `test_release_catalog.py`; `test_analytics_server.py`: 3 tests.
- `test_content_browser.py`: 186 pages (31 locales × 3 routes × 2 widths),
  navigation/history/reload, no JS errors or horizontal overflow.
- `test_conversion_guides_browser.mjs` through the local HTTP bridge: 8 focused
  pages (TR/EN × two guides × mobile/desktop); details initially closed, example
  expands, no horizontal overflow/JS errors and no advertising script loaded.
- `git diff --check`; release manifest, version, monthly policy, output policy
  and feature policy have no changes from main.

Measured local samples (160 × 90, 25 fps, 1 second, generated tone/pattern):

| Flow | Input bytes | Output bytes | Output | Full decode |
|---|---:|---:|---|---|
| MP4 → MP3 | 26,896 | 25,491 | MP3 only, 1.000 s | PASS |
| MKV → MP4 | 26,023 | 100,695 | H.264 + AAC, 1.000 s | PASS |
| Silent MP4 → MP3 | tiny generated file | none | HTTP 422 | correctly rejected |

Ignored local evidence is under `development/test-outputs/*-audit.log`, plus
the SEO/editor JSON output directories and `content-browser/results.json`.
The initial sandbox ASGI test stalled and was stopped; the same isolated test
passed outside the sandbox. The first analytics invocation lacked PYTHONPATH;
it passed with the repository on PYTHONPATH. These are environment/invocation
issues, not successful first attempts. Starlette emits an existing httpx
deprecation warning.

Not run: paid CI, fresh frontend dependency installation/build, Docker/release
packaging, production conversion/upload, real email delivery, sign-in, ad
delivery/CMP, billing, full browser media workflow or manual perceptual listening.
Direct live HTTP access from this execution environment failed DNS resolution;
the parent task's live inspection is separate evidence, not a local test pass.

## Before release / application

1. Review this draft and the desktop-download policy scope; retain the user's
   decision over any functional change. Google policy includes facilitating
   downloads prohibited by a streaming content provider.
2. Approve publication separately, then smoke-test the deployed guide/legal
   pages, contact delivery and small owned-media workflows. Confirm publisher
   authorization still matches. No new ads.txt setup is required from this audit.
3. Keep ads off until supported-language, content/state placement, privacy and
   certified CMP requirements are met and verified in a separate activation task.
4. Reapply only when the owner decides the site is ready. Neither these changes
   nor functional tools guarantee AdSense acceptance or revenue.

Policy references supplied by the parallel official-source research:

- https://support.google.com/adsense/answer/10502938
- https://support.google.com/adsense/answer/9727?hl=en-gb
- https://support.google.com/adsense/answer/7299563
- https://support.google.com/publisherpolicies/answer/11035931
- https://support.google.com/adsense/answer/13554116?hl=en
- https://support.google.com/adsense/answer/48182
