# Desktop revenue foundation — initial checkpoint

This document records checkpoint `10194e5`. The subsequent signed activation
implementation and current evidence are in [SIGNED_LICENSE_PREPARATION_2026-10-16.md](SIGNED_LICENSE_PREPARATION_2026-10-16.md).

Base requested: `7bea23a`; compatibility target: main `6e37c75` (PR30).
No deployment, package publication, live account writes, payment provider calls,
private signing keys or CI execution are part of this delivery.

## Prepared behavior

- Free signed-in desktop monthly source allowance: decimal 10 GB video, 3 GB photos,
  3 GB audio. Guest and web pools, source accounting, and 1 GB hosted output guard
  stay independent. These are cumulative UTC monthly quotas, not per-file limits.
- Additive desktop license and provider/event receipt tables in the existing account
  database. A pre-schema SQLite backup is made; existing assignments are not converted.
- Monthly/yearly terms extend from max(payment time, existing subscription expiry),
  using UTC calendar months with end-of-month clamping. The internal verified-event
  command is disabled by default; no HTTP endpoint calls it. Receipt and entitlement
  writes share BEGIN IMMEDIATE. Same provider/event replay returns the stored result;
  changed payload fails. Future adapters must canonicalize settlement IDs so different
  webhook types for one purchase do not create different grants.
- Perpetual desktop ownership and its 12-month update window are separate from the
  subscription. Releases strictly before the update cutoff remain eligible forever.
  Newer releases/features need a valid subscription or update coverage. Publication
  dates MUST come from a trusted immutable manifest, never client input. Repeat
  perpetual grants currently extend update coverage; sellable renewal SKU/price is
  still a product decision, not an enabled offer.
- Approved Pro resolver removes desktop product quotas and premium feature restrictions
  for eligible releases/features, preserving technical/safety checks and granting no
  web entitlement. This is a server-side preparation API, not a live desktop unlock.
  It does not turn the legacy admin plan into a commercial license.
- Draft product prices are null; checkout/payment remain false. No free feature was
  randomly locked. Beta11 manifests, downloads and PostHog consent code are unchanged.

## Existing-user transition (deployment decision still pending)

Prefer an announced UTC month-boundary rollout. If deployed mid-month, preserve every
committed byte, file count and issued reservation. Existing offline slices remain
spendable until their original month expiry, including slices above the new cap;
late sync still charges the original month. Thus temporary total use can exceed the
new cap. This is honoring an already-issued right, not granting a new quota bonus.
New allocation balance is max(0, cap - committed - reserved); no negative balance or
reset. In-flight accepted work finishes using its captured reservation. Do not delete
old reservations or revoke them on a timer merely to force the new number. Back up
accounts and quota databases before any separately approved rollout. Rollback must
preserve current ledgers; never restore an old usage snapshot over newer consumption.

## Focused defensive source review

This is a scoped source review and local regression validation, not penetration testing
of the published beta11 binary, deployed server, payment provider, or all application code.

1. **Unsigned local accounting remains a sales blocker.** `desktop_quota.py` stores
   snapshots/leases/events in user-writable SQLite; `Wallet.accept` trusts those fields.
   The code explicitly describes honest-client accounting. A local modification can
   bypass local metering; server sync independently bounds events to server-owned
   reservations, so editing a wallet does not create hosted capacity. Copying local
   device state is not hardware-backed identity. Do not use this wallet as proof of Pro.
2. **Packaged authority override hardened.** Previously `service_url` accepted
   `SCS_DESKTOP_ACCOUNT_URL`; HTTPS authenticated any chosen host, while frozen health
   checks compared a public product string. The draft pins the packaged account origin
   and rejects explicit alternate origins. Source development keeps loopback support.
   A patched executable can still remove the check; this is not crack-proof DRM.
3. **Clock/cache limitations remain.** Existing wallet rollback checks catch ordinary
   backward clock movement and stale/reordered responses, but their anchors are local
   mutable state. They cannot prove time against a machine owner. A subscription needs
   a signed bounded offline certificate plus a reasonable renewal/grace policy; a
   perpetual license for an eligible old release must not expire merely for being offline.
4. **Package authenticity needs owner follow-up.** Checked beta11 evidence and manifest
   declare UNSIGNED. A SHA-256 digest detects mismatch against a trusted digest, not
   publisher authenticity if both package and metadata are replaced. No actual binary
   unpacking, signature verification, or package penetration test was performed here.
5. **New commerce boundary stays server-only.** Event application has no public route,
   is off by default, uses owner foreign keys and atomic receipts. The authenticated
   account read only exposes that account's license. Existing admin authorization and
   CSRF controls remain. No signing secret was introduced or key generated. Reviewed
   package inputs are allowlisted; absence of secrets in a real binary is unverified.

Low-cost order before sales: server-side settlement verification/canonical idempotency;
asymmetric signed entitlement documents with only public verification keys in clients;
trusted release/feature dates; revocation/refund and offline subscription grace design;
OS package signing and a verified update channel. Obfuscation is optional friction,
not an authorization boundary. No permanent-online rule or aggressive DRM is added.

## Remaining product and implementation decisions

Prices/currencies/tax and provider approval; renewals/refunds/chargebacks; device transfer
and offline subscription grace; Plus versus Pro positioning; signed license format/key
management and trusted release dates; customer-facing purchase/license UI. Iyzico and
Lemon Squeezy are candidates only. The draft deliberately does not connect paid rights
to the desktop admission path until authenticity and release metadata are available.
This must be completed before accepting payment; current beta11 stays free as published.
Legacy admin-assigned non-free plans keep their existing semantics; migrating those
manual assignments requires a separate explicit decision.

## Local validation

Results are recorded in the PR and completion message. Tested fixtures use temporary
accounts/media and no production identities. Initial sandbox attempts hit Windows temp
ACL/TestClient restrictions; using an allowed temporary directory and local test process
resolved them. A SQLite connection-close regression found during cleanup was fixed.
Quota text coverage checks 31 supported languages via their existing EN fallback,
and directly checks TR/EN/AR legal text. This does not claim 31 new native translations.

### Final local results

All commands use the existing Python 3.14 test environment, with PYTHONPATH set to
this checkout and TEMP/TMP inside the permitted local temporary directory.

| Script | Result |
|---|---|
| test_commercial_entitlements.py | 10 passed: renewal, replay/concurrency, migration backup, rollback, expiry, scoped Pro |
| test_desktop_license_boundary.py | 2 passed: packaged origin and source-development behavior |
| test_revenue_policy_copy.py | 2 passed: 31 locale fallback cases, TR/EN/AR terms, unchanged web/guest |
| test_monthly_usage.py | 16 passed |
| test_desktop_monthly.py | 14 passed, including 50-to-10 GB reservation transition |
| test_admin_entitlements.py | 6 passed after final schema integration |
| test_monthly_web.py | 10 passed |
| test_web_output_1gb.py | 48 passed (includes inherited storage-capacity cases) |
| test_analytics_server.py | 3 passed, including 31-language fallback subcases |
| test_release_catalog.py | PASS synthetic metadata assertions |
| test_conversion_walkthroughs.py | PASS MP4-to-MP3, MKV-to-MP4 and silent-source rejection |
| git diff --check | PASS |

There were 111 unittest executions in these final passing suites, plus two script
checks. Initial analytics invocation lacked PYTHONPATH; the next attempt lacked dist
and returned 503. It then passed using a copied existing local dist as a static SSR
fixture. Its stored source digest differed from this checkout, so it is NOT claimed
as a freshly built or verified distribution; no frontend code changed in this branch.
No live analytics traffic, browser/native-GUI acceptance, signed-license verification,
real payment, package rebuild or published-binary penetration test is claimed.
