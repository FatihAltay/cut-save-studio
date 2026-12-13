# Signed desktop licensing — draft preparation

PR31 now connects the commercial account records to a signed activation API and
the real desktop source-admission path. Production remains disabled: the pinned
public-key registry is empty, the release certificate is null, and no production
private key or service setting was created. Checkout and prices remain closed/draft.
There is no payment-provider integration, deploy, merge or package publication.

## Implemented boundary

- Ed25519 signatures over a canonical, bounded JSON envelope. The algorithm is fixed;
  key IDs resolve only against release-controlled public keys. License and release
  documents have different signed purposes, strict schemas and a desktop product ID.
- The issuer interface is server-only. An existing 32-byte private key can be supplied
  through exactly one protected file or base64 secret environment variable. Its public
  key must match the pinned key ID. No key-generation fallback exists. Secret parsing
  errors contain fixed messages, not secret values.
- `POST /api/desktop/license/activate` requires the existing authenticated account and
  CSRF token. It reads that account's commercial record; the request accepts only a
  random device ID. Owner, Pro status, expiry and price cannot be supplied by a client.
  Body size/time limits and an account rate limit protect the route; responses are
  no-store. No device-count quota or hardware fingerprint was invented.
- Certificates bind the account and installation ID and carry subscription expiry,
  perpetual ownership, update cutoff, issue time and offline subscription cutoff.
  An unsigned cached `desktop_pro` flag cannot unlock processing.
- The desktop verifies both the certificate and the bundled signed release manifest,
  including exact application version and publication dates. Unknown feature IDs fail
  closed. `development/sign_desktop_release.py` signs explicitly approved release and
  feature dates using an existing key; it neither generates keys nor publishes packages.
- The wallet's source admission bypasses product quota only after valid signed Pro
  verification. Source existence, media validation and technical safety checks remain.
  `has_desktop_pro(feature)` is the common entry for any future local premium gate.
  Existing free features were not restricted. Web entitlements never consume this proof.
- Account panel quota UI provides a background license-sync action and verified Pro
  status in TR/EN, with the existing EN fallback elsewhere. Activation errors preserve
  a valid cached certificate. Identity changes cannot apply a delayed old-account reply.
  Free quota refresh does not depend on successful license activation.

## Offline semantics

An eligible perpetual release has **no offline expiry**. Once activated it continues
without periodic server renewal, including after the update window ends. It is never
downgraded merely for being offline or having an incorrect wall clock. New releases
outside the update window require renewed update rights or an active subscription.

The approved subscription offline default is **7 days (604800 seconds)**.
`SCS_LICENSE_OFFLINE_SECONDS=604800` is the configuration example; the parameter
remains configurable for a separately approved future policy change. The signed offline cutoff is capped by subscription end.
After either cutoff the account uses its remaining free quota; prior usage is not reset.
Normal backward-clock changes are rejected for subscription proof; a monotonic anchor
prevents freezing wall time within a process. Persisted checkpoints reject stale replies.
These are best-effort clock checks: a machine owner who rewrites state and time across
restarts or patches the executable is outside this software-only trust guarantee.

The random installation binding prevents accidental reuse on a different installation,
but copying the whole installation ID and certificate is not hardware protection. No
strict device count, permanent-online requirement or aggressive anti-tamper layer was
added. Immediate offline refund/revocation is not possible while promising perpetual
offline use; refund/revocation and subscription-grace policy still need an explicit
product decision. Existing free unsigned quota slices remain honest-client accounting.

## Production action requiring separate approval — not executed

Proposed target: the existing Railway **production backend serving
`https://www.cutsavestudio.com`**, not a preview service and not a developer workstation.
Read-only Railway discovery confirmed these IDs and the custom domain:
- Project `meticulous-prosperity`: `93a1b8a8-5978-455a-856a-d7e74124f6ee`
- Environment `production`: `2dc87612-2519-4dcf-8b89-ceb946e93a55`
- Service `Cut-Save-Studio`: `284b5f53-eb6f-4a75-9c15-30f7acbb8904`
- Custom domain `www.cutsavestudio.com`, target port 8080.
Reconfirm the target at action time. The seven-day policy is approved for code/test
preparation only; secret creation/transfer, merge and deployment remain unapproved.

Proposed method:

1. After separate action-time approval, generate a new Ed25519 key on the user's
   trusted local computer using the OS cryptographic random source. **User handoff is
   required:** the user enters the private seed through Railway's secure secret input
   into `SCS_LICENSE_SIGNING_KEY_B64` on the confirmed production service. No automatic
   agent upload or secret transfer is authorized. Base64 is encoding, not encryption. Do not print it, pass it on a command line, paste
   it into chat, save it in the repository, put it in a build artifact, or email it.
   Access to the secret variable and service process must be limited to authorized
   production operators. Store an encrypted recovery copy in the owner's secret vault.
2. Return only the public key, its SHA-256 fingerprint and an approved key ID (proposed
   name `css-desktop-v1`). Pin that public key in `license_trust.py` for the server and
   future desktop build. Never send the private seed to the desktop or release archive.
3. After separate configuration approval, set `SCS_LICENSE_SIGNING_KEY_ID` and
   `SCS_LICENSE_OFFLINE_SECONDS=604800` on the
   confirmed backend. Do not enable `SCS_LICENSE_ACTIVATION_ENABLED=1` until matching
   public keys, the verified release certificate and all sale prerequisites are ready.
   A read-only secret file such as `/run/secrets/cutsavestudio/license-ed25519.key`,
   owner-readable only, is an alternative if the chosen secret infrastructure supports
   it; set `SCS_LICENSE_SIGNING_KEY_FILE` instead of B64, never both.
4. Choose a new release version and its real immutable publication date. Sign its
   metadata in the trusted release environment; include only the public envelope as
   `desktop_license_release.json`. Verify the signature, version and approved feature
   dates before packaging. Do not invent a new publication date for the existing beta11.
5. Separately approve the new free-quota rollout, license activation, package
   publication and eventual paid sales/payment adapter. Storing a key does not authorize
   any of these actions.
   Provider settlement validation, canonical payment IDs, refund policy and prices are
   still prerequisites for accepting money. Neither Iyzico nor Lemon Squeezy is approved.

This is the exact proposed provisioning/handoff procedure, not permission to execute
it now. Rotation requires publishing a new trusted public key before new certificates;
retain old verification keys for already-issued perpetual certificates unless a
separately communicated compromise/revocation policy requires otherwise. The current
release-controlled registry has no remotely downloaded key substitution mechanism.

## Verification and limits

See `REVENUE_LICENSE_TEST_RESULTS_2026-10-16.json` for per-script exit status/counts.
The local aggregate covers cryptographic forgery/tamper rejection, owner/device
binding, receipt rollback/replay, activation auth/CSRF/body/rate limits, current quota
boundaries, old reservations, web 1 GB output checks, 31 locale fallback cases, admin
rights, PostHog configuration/SSR and PR30 conversion scenarios. Synthetic private
keys exist only in test-process memory; they are never trusted by production code.

The perpetual test advances 20 years, restarts the wallet and disconnects the fake
client, then admits local sources with no quota reservation. Subscription tests cover
the exact offline cutoff, exact paid expiry, renewal, rollback and monotonic progress.
Tampered payloads/signatures, foreign keys, wrong versions, changed release dates,
unknown features, stale replies and unsigned cached Pro booleans are rejected.

Fresh frontend TypeScript checking and Vite build passed with locally available locked
dependencies (React 19.3.0, Vite 7.3.6, Rollup 4.63.2); the generated build identity
matches the current client source. The existing >500 kB chunk advisory remains.
The real headless browser quota scenario passed against loopback with external requests
blocked and Google exchange mocked. Its screenshot was inspected: web 2 GB/100 MB
pools and the consent banner are intact. Hidden Tk TR/EN Pro/activation checks passed.
No production service, actual Google login, real payment or published binary was tested.

Initial local dependency copies were incomplete or from a different cached version;
the final build uses the versions in the checked-in lockfile. An activation test's
duplicate fixture username was corrected; these were test setup failures, not hidden
passing results. Historical checkpoint evidence remains in the earlier revenue report.

**EXE publisher signing is explicitly deferred.** No certificate purchase/research or
binary signing was attempted. Beta11 download/catalog files remain unchanged. This
patch cannot retrofit signed licensing into already-distributed beta11 clients and
does not make any desktop application crack-proof. It authenticates license/release
documents in an unmodified new client; executable patching and copied local state remain
known limitations. No production secret was generated or configured in this task.
