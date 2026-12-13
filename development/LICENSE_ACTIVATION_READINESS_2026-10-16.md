# Activation readiness checkpoint

Public key `css-desktop-v1` is now pinned in source. SHA-256 of raw public key:
`d0ab0dc06266d809364d6378cfcf80e52cf9ebd08eed1a185054dc52ae91dbbf`.
Private key is outside this repository in Windows user-scoped DPAPI custody.
No private key was accessed for this checkpoint. Older preparation reports describe
the earlier empty trust registry; this checkpoint supersedes that detail.

Railway read-only metadata verified two STAGED additions, with values redacted:
`SCS_LICENSE_SIGNING_KEY_B64` and `SCS_LICENSE_SIGNING_KEY_ID`.
Patch: `eb98ed91-27c3-4c88-805a-3f972912100c`. This confirms names/pending state,
not private-value correctness. The user's manual transfer is user-reported.
Activation flag is absent from the returned variable-name list; code defaults off.
Current successful deployment: `34e9d476-7c06-4138-97e0-21132fa20844`,
main `6e37c7523e2708c15ed36db3cf521a73412d451d` (PR30).

## Required release sequence

1. Review and separately authorize PR31 publication and its desktop monthly quota
   change from 50/10/10 to 10/3/3 decimal GB. Existing month usage is retained;
   remaining balances clamp to zero. Previously issued offline reservations and
   already admitted work are honored; subsequent allocations use the new limits.
   Web/guest pools and hosted 1 GB output cap remain separate. No retroactive
   reset or subtraction of usage is part of this release.
2. Before applying production changes, preserve a recoverable entitlement database
   backup and review the complete staged patch; keep license activation and checkout
   disabled. Merging main may auto-deploy, so merge/deploy require coordinated approval.
   Validate free flows and migrated records after the authorized deployment.
3. Decide the exact new desktop version, release date and approved feature-release
   mapping. `desktop_license_release.json` intentionally remains null. Sign that
   approved manifest only in a separate authorized release ceremony; do not invent
   metadata or modify existing beta11 downloads. Build/test the new installer locally,
   then obtain separate publication approval. Public-key pinning alone grants no Pro.
4. Before activation, validate server signer/public-key correspondence without
   exporting the private value and validate the release/certificate flow in an isolated
   environment using synthetic accounts. Never grant an unpaid production account Pro.
   Approve production activation independently; subscription offline window is seven
   days, bounded by paid expiry. Eligible perpetual desktop versions remain usable.
5. Prices, payment provider approval/integration and paid product offering still require
   product decisions. Checkout stays disabled. Perpetual desktop never implies unlimited
   hosted web processing. Create the user's password-encrypted recovery backup separately.

No apply, merge, deploy, production entitlement write, release signing or package
publication was performed at this checkpoint.
