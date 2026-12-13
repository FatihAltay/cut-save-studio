# Shared weekly web conversion and compression allowance

Base main: 5befc1e107cbcc7241f4ebc3df3645d7b3a510d9. PR41 retirement and PR42 beta13 catalog remain intact.

All web video/audio/photo conversion and compression share ONE Free 2 GB / Premium 10 GB source-byte pool per UTC week, resetting Monday 00:00 UTC. There is no additional monthly web product quota. Metadata-only inspection does not charge a successful job. Each successful processing job charges its source bytes; failure/cancellation releases its job hold. Reprocessing the same source as a new successful job counts again.

Every upload, including the legacy direct/unknown-length endpoint, reserves remaining weekly bytes. Unknown-length streaming grows its hold atomically before writing. Upload holds are replaced by job holds within one SQLite transaction. Admission rejection rolls back the replacement. A Monday-crossing upload is re-admitted in the job's week. Completed upload without a job is still a temporary hold, not committed use. Expiry, cancellation and invalid media release it. Restart releases interrupted reservations and preserves committed use. Verified guest/account transfer preserves both usage and holds.

The picker no longer asks for an upload purpose. Old purpose hints are accepted for API compatibility but cannot alter quota accounting. Lossless/fixed-quality conversion, audio extraction, implicit bitrate changes and explicit compression all use the same pool; relabeling a job cannot escape it. Existing durable sources re-admit their job to this pool. Historical monthly records are not deleted or used as a gate. The legacy monthly usage read endpoint is explicitly marked historical/non-enforcing; /api/usage/web reports current shared use and /api/usage/compression remains its compatibility alias. Existing weekly database/key names are retained to preserve previously committed compression usage.

Desktop monthly accounting and policy are unchanged. Per-file inputs remain video 2 GB and audio/photo 100 MB, additionally capped by weekly remaining allowance. Existing output caps, disk reservations, source ownership, queue concurrency, stream timeouts, pixel/index limits and cleanup remain unchanged. No new plan, price, installer, release catalog, credential, security configuration or Railway action.

Public comparison shows 2 GB/week and 10 GB/week in all four web conversion/compression rows, with a short shared-pool note and per-file limits. Web usage UI displays only the shared weekly pool.

Local validation (tiny synthetic media, no large benchmark):
- Weekly HTTP/shared-pool tests: 23 passed, including real lossless audio conversion, mixed-media totals, old monthly exhaustion, unknown-length overage refund, atomic upload/job replacement, concurrency, Monday rollover, restart, account transfer and replay.
- Upload/session/account migration HTTP tests: 10 passed.
- Weekly ledger: 11 passed; legacy monthly ledger: 16 passed.
- Upload admission: 28 passed; output policy: 40 passed.
- Desktop monthly: 14 passed; pricing/presentation: 5 passed.
- All 32 client test files and the weekly quota client test passed.
- TypeScript and Vite production build passed; existing bundle-size advisory remains.
- git diff --check passed.

New exact-head CI and independent parent review are required before merge. No merge or deployment is performed by this change.
