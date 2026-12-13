# Analytics preparation — local validation

Base main: `1d76ca2`. Branch: `feat/consent-only-analytics`, PR #29.
All tests below use isolated local fixtures; no production accounts/files are used.
No paid CI, release build, deployment or real ingestion was triggered by these tests.

## Frozen dependencies and frontend

`pnpm 10.11.0 --dir web/client install --frozen-lockfile` succeeded with the
unchanged repository lockfile. Exact versions: React/DOM 19.3.0, Vite 7.3.6,
TypeScript 5.9.3; Node 24.19.0. TypeScript + Vite build passed. Existing main
chunk size warning (>500 kB) remains; no new dependency is introduced.

All **24** `web/client/test_*.mjs` scripts exited 0. The opt-in
`node web/client/browser_analytics.mjs` passed **10 contract groups**, including
zero analytics traffic before consent/rejection, cancellation of unsaved choices,
SPA push/replace/back and duplicate prevention, exact payload/property allowlist,
referrer/header/query/DOM leakage, withdrawal and aborted in-flight request,
cross-tab withdrawal, expired consent/visitor/session, disabled config/GPC,
blocked storage and failed withdrawal writes.

All **31** language selections are exercised in the consent browser test and in
actual server-rendered privacy/boot tests. Analytics copy is translated in
Turkish, English and Arabic. The other **28** languages deliberately follow the
existing English fallback policy; this is not full 31-language translation.

`python development/test_content_browser.py` also passed **186/186 real local
HTTP pages** (31 languages × 3 routes × 2 viewport sizes), repeated disclosures,
links, history/reload and locale persistence, with no JavaScript errors or
horizontal overflow. Evidence: `development/test-outputs/content-browser/results.json`.

## Server regression suite

Python 3.14.7, task-local venv, repository production/test requirements installed
(FastAPI 0.141.1, Starlette 1.7.0, httpx 0.28.1). **32 test scripts exited 0**:

```
test_analytics_config             test_analytics_server
test_landing_acceptance           test_seo_production
test_release_catalog              test_release_followup
test_output_policy                test_output_budget_boundaries
test_web_output_1gb                test_monthly_usage
test_monthly_web                   test_desktop_monthly
test_session_admission             test_reset_admission
test_upload_admission              test_web_accounts
test_email_accounts                test_auth_continuation
test_guest_store                   test_photo_options
test_codec_selection               test_upload_password_policy
test_admin_entitlements            test_queue_atomic_write
test_resize_conversion             test_source_aspect
test_web_editor                    test_editor_layers
test_workflow_completion           test_source_target_matrix
test_source_target_admission       test_conversion_matrix
```

The unittest-based scripts report **295 tests** in total (some existing suites
include shared cases). Additional custom acceptance scripts passed, including
**178/178 advertised conversion pairs** with real generated fixtures, API
upload/job/download and decoded output checks. SEO production acceptance covers
all public route metadata, host/origin/CSRF security, persistent DB separation,
restart and real MP4→MP3 encoding. The new analytics server test checks default
off, management-key rejection, server route allowlist and absent sensitive query
data in boot JSON, plus all 31 privacy-language selections.

Logs: `development/test-outputs/analytics-validation/*.log` (ignored local
evidence). Conversion evidence:
`development/test-outputs/conversion-matrix-20261016-220224/results.json`.
SEO evidence: `development/test-outputs/seo-production-20261016-220045/results.json`.

Test-environment issues resolved: sandbox TEMP/ASGI restrictions required running
only the task's isolated tests outside the sandbox with TEMP/TMP inside the task.
Three legacy tests require direct file invocation so their sibling imports resolve;
they passed when invoked as `python development/<test>.py`. The content-browser
test now explicitly rejects optional cookies before clicking underlying links,
instead of attempting to click through the taller consent banner. User apps were
not closed; only the task's own stuck sandbox test runner was stopped.

## Unchanged boundaries and live acceptance

Release manifest, app version, monthly policy, output policy and media limits are
unchanged from main. Windows beta11 and the decimal 1 GB web output cap remain.
No DNS, credentials in source, subscription, access-scope or quota changes.

The owner approved the existing public ingestion token, configuration and release
after validation. One authorized retry of project-get succeeded: project 306539,
IP anonymization enabled, autocapture opted out and replay disabled. No token
value is included here. Billing tools require missing `billing:read`; no scope
expansion was attempted. Browser initialization for billing inspection failed
with `MXC requires nonempty Unicode host SystemDrive`. Free-only/$0-limit
confirmation is still required before activation. Real event/CORS/dashboard
acceptance has not happened yet. See `web/ANALYTICS.md` for the exact rollout gate.


## Activation authorization update

The owner states all PostHog spending limits were already set to $0 (2026-10-16).
This is an owner attestation, not independent billing API verification. No limit,
plan, card or scope is changed. Existing token configuration, PR #29 merge,
Railway rollout and controlled-event verification are explicitly approved.
The preceding pending-cost statements record the earlier preparation gate; this
attestation resolves it. Paid GitHub CI is still not authorized; skip markers remain.
