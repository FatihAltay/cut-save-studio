# Desktop release status

The Web product accepts uploaded files; external URL and channel endpoints are
permanently retired with HTTP 410. The independent Modern URL worker is retained.
Advertising, provider bypass and payment activation are not
part of this change.

## Current candidate

`app_version.py` is the single desktop version source: **0.2.0-beta.1**.
The former frontend `package.json` value 0.1.0 was not a published desktop release.
Windows uses numeric build 0.2.0.1. macOS build metadata is reserved as 0.2.1,
but no macOS bundle has been built or accepted.

Windows onedir and NSIS installer builds have been exercised locally. This is
not a clean-machine, signed, public release. Keep candidate manifests separate
from `release_manifest.json`, which intentionally contains no published packages.

## Manual private build

After an authorized push, open **Actions → Desktop private package candidates →
Run workflow → windows-x64**. It pins/checksums the Windows native downloads,
builds on windows-2025, runs frozen offline checks and retains private artifacts
for seven days. It does not create a public Release. Execution consumes the
private repository's Actions allowance; do not enable paid overages automatically.

The macos-15 (ARM64), macos-15-intel (Intel) and ubuntu-24.04 targets are defined,
but deliberately fail at a cheap prerequisite gate until their native dependency
closures/checksums are validated. They do not produce DMGs/AppImages yet. There
is no local macOS/Linux runtime or Docker/installed WSL distribution in the
current development environment. This remains engineering work, not a claim that
the owner merely needs to press a button to obtain those packages.

Runner reference: https://github.com/actions/runner-images

## Open release gates

* Native macOS Tk NSView binding is implemented but untested. Linux requires X11
  or XWayland; pure Wayland acceptance is not claimed. Native dependency closure,
  minimum OS/glibc, architecture checks, DMG/AppImage packaging and signing remain.
* Windows clean install/update/uninstall, comprehensive packaged media/DPI/audio
  acceptance are not complete. A development-host binary test is not a clean host.
* The legacy Modern **channel** panel still uses the Web service API. With Web
  channel endpoints retired, it needs an independent desktop transport. Do not
  re-enable public Web endpoints to disguise this missing desktop migration.
* Frozen account client uses HTTPS production without embedded secrets. Real
  Google/account acceptance of the packaged application remains untested.
* Complete native/transitive notices and corresponding source/build information
  are required before redistribution. Current collected notices are incomplete.
  FFmpeg GPL components and libVLC plugin licenses must be reviewed separately.
  https://www.ffmpeg.org/legal.html
* Windows trusted publisher certificate and Apple Developer ID/notarization are
  not configured. No ad-hoc signature is described as trusted. Never disable
  Gatekeeper, quarantine, or Windows security checks.

## Publication contract

Only after final binary signing and native acceptance, recompute file SHA256 and
size and update the entry for that architecture. A candidate is not automatically
promoted. `release_catalog.py` requires build PASS, NATIVE_PASS, license PASS,
approved signing status and PUBLISHED, plus an exact versioned GitHub asset URL.
The source manifest is data, not independent evidence; retain acceptance records.

From 0.3.0 upload accepted installers and notices to the public open-source
repository **FatihAltay/cut-save-studio → Releases** (app_version.RELEASE_REPOSITORY).
Versions up to 0.2.0-beta.15 check **FatihAltay/cut-save-studio-downloads**; post the
first 0.3.0 installer there once as a pointer release, then archive that repository.
Never copy private repository history, credentials or workflow evidence into a
public repository. Keep private workflow artifacts private until explicitly approved.

Use the asset's **Copy link address**, not the automatically generated source ZIP.
Set the corresponding optional Railway URL to exactly the manifest URL:

* `SCS_WINDOWS_DOWNLOAD_URL`
* `SCS_MACOS_ARM64_DOWNLOAD_URL`
* `SCS_MACOS_X64_DOWNLOAD_URL`
* `SCS_LINUX_X64_DOWNLOAD_URL`

`SCS_RELEASE_MANIFEST` defaults to the bundled manifest. A URL alone cannot enable
a button. `/uygulama` and `/api/catalog` use the same per-artifact metadata; missing
platforms stay Coming soon. Current links must remain empty because no package
has been publicly released. Do not enter fictitious download URLs.

The Web launcher stays open; Enter stops it safely when no job is active.
Desktop closes using its window close button after current work is cancelled or
completed. No automated updater or public release action is installed.
