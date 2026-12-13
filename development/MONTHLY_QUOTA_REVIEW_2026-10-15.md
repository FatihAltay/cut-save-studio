# Monthly quota follow-up verification — 2026-10-15

Reviewed PR #24 at `3393ec4688c6c2e21f06a88e281677499ac8722f`, based on
main/merged PR #23 `9c29e5642a9270811d4176ff406085cc08034088`.
Existing quota work was reused rather than reimplemented. This follow-up is
source and test work; it is not a production deployment or Windows release.

## Policy and preservation

- Desktop monthly pools remain video 50,000,000,000 bytes, photo and audio
  10,000,000,000 bytes each, separately. UTC calendar months, decimal units.
- Web per-file input remains video 2 GB, audio/photo 100 MB; video output 5 GB,
  audio/photo output 100 MB. No monthly value is substituted for a technical cap.
- Existing PR #24 monthly web/guest policy is retained (web free 2 GB/100 MB/
  100 MB; guest 200 MB/20 MB/20 MB). File counts are recorded without inventing
  a file-count quota. Guest over-budget admissions require Google login; account
  over-budget admissions fail. Client platform claims cannot raise web quotas.
- Account IDs come from verified server authentication. Guest operational
  cookie hashes and usage survive the short session's expiration/recreation.
  Cookie reset remains a new guest identity; no unique-person guarantee, IP
  tracking or fingerprint is introduced. Desktop offline use is self-reported
  within server-issued allocations and is not tamper-proof.
- Tests use temporary databases and generated tiny media. Existing user media,
  account databases, production settings and credentials were not modified.

## Fixed reservation failure window

Previously `MonthlyWeb.reserve()` committed `operations`/`amounts` before writing
`quota_uploads` in a separate transaction. A crash or storage failure between
commits left an open reservation with no expiry record, so expiry recovery could
never release it. The new adapter supplies its active SQLite transaction to the
ledger and writes both records before a single commit. Existing standalone
ledger callers retain their own transaction behavior. No schema migration or
data deletion is required.

The regression installs a SQLite BEFORE INSERT trigger that aborts upload
metadata insertion. On the original adapter it fails because the orphan
operation remains. With the fix neither operation nor amounts remain, and the
same request ID can reserve the full budget successfully on retry.

## Independent local results

| Command | Tests | Result |
|---|---:|---|
| `python development/test_monthly_usage.py` | 16 | PASS |
| `python development/test_monthly_web.py` | 10 | PASS |
| `python development/test_desktop_monthly.py` | 13 | PASS |
| `python development/test_output_policy.py` | 40 | PASS |
| `python development/test_upload_password_policy.py` | 9 | PASS |
| `python development/test_session_admission.py` | 22 | PASS |
| Total | 110 | PASS |

Four new HTTP/integration regressions cover the atomic rollback/retry, reopening
the persistent guest ledger with a new media session, incomplete-only expiry
after reopening, and two actual worker failures without double charging the
completed source upload. Existing suites cover monthly boundaries, concurrent
quota admission, login-required thresholds, account/guest transfer, multi-device
allocation, lost synchronization responses, month rollover, clock rollback,
CSRF/ownership, failed/cancelled work and unchanged per-file/output limits.
The new HTTP tests are already included in the existing PR #24 web CI command.

Environment: Python 3.12.14, FastAPI 0.141.1, Starlette 1.7.0, httpx 0.28.1,
Pydantic 2.13.5, Pillow 12.3.0, FFmpeg 6.1.1 (Ubuntu). The TestClient deprecation
warning is non-fatal; the project's pinned HTTP compatibility stack was retained.
Initial source-snapshot runs missing test fixtures were rerun after retrieving
the exact-head fixtures; these setup failures were not counted as passing tests.
The intentional original-code regression failure is separate from the 110 passes.

## Skills and dependencies

PR #24 already integrates project-scoped documentation subsets with pinned
upstream commits, hashes and licenses in `.agents/skills/PINNED-SOURCES.json`:
Supabase short-transaction/indexing guidance, OpenAI security best practices,
OWASP ASVS guidance and wshobson Python testing patterns. Their four upstream
SKILL.md sources were retrieved again for provenance verification. This review
applied the Python testing guidance for isolated state, failures and retries.
PostgreSQL guidance is design guidance only: the application remains on SQLite.
No executable third-party skills, hooks, new runtime packages, paid service,
Redis/PostgreSQL deployment or dependency upgrades were added by this follow-up.
SQLite transactions, hashlib/secrets, existing FastAPI/Pydantic validation and
the existing test stack suffice.

## Release limitations

Before this follow-up, GitHub web CI for `3393ec4` passed (run 38798422440),
while Windows run 38798413143 was still running when inspected. Those checks
do not validate this new commit. The updated PR must pass its own CI before
merge/release. No new frontend build, Docker build, native Windows package or
real production Google OAuth acceptance is claimed by this local review.
Provider exchange in the local Google tests is mocked. Large-file boundaries
are tested without transferring multi-GB user files. Production persistent-volume
backup/restore and deployment acceptance remain release responsibilities.
