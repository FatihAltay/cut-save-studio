"""Single desktop release version. 0.3.0: free, open-source desktop edition (web service removed)."""
VERSION = '0.3.0-beta.10'
CHANNEL = 'beta'
NUMERIC_VERSION = (0, 3, 0, 10)
MAC_BUILD = '0.3.10'
APP_ID = 'com.cutsavestudio.desktop'
# Public open-source repository (decided 13.12.2026). Its Releases page is what
# the app checks for new versions; its Issues page receives bug reports
# (Settings -> "Geri bildirim"). Versions up to 0.2.0-beta.15 still check the
# older FatihAltay/cut-save-studio-downloads repository, so post a pointer
# release there once that links to the new repository.
RELEASE_REPOSITORY = 'FatihAltay/cut-save-studio'
ISSUES_REPOSITORY = RELEASE_REPOSITORY
# Contact address shown at the bottom of Settings.
CONTACT_EMAIL = 'fatihealtay@gmail.com'
# Optional donation links shown in Settings -> "Destek ol"; empty until set up.
# Example: SUPPORT_LINKS = (('GitHub Sponsors', 'https://github.com/sponsors/FatihAltay'),)
SUPPORT_LINKS = ()
