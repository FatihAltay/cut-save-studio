# Default desktop presentation correction

Publication status: STOPPED. The user rejected the beta10 executable built from
e224a0d4a58711c1c005aefca5a7ca4250ac5459. Its previously passing runtime checks
do not constitute visual acceptance. Do not upload that installer.

## Root cause and implementation

`desktop_entry.main` installed the refined workspace only for `--design-preview`.
Normal startup constructed `ModernDownloaderStudio` without that presentation.
The historic 058e8e2, a0e4214, f66479f, c0a5563 and 8f30377 design changes therefore
remained behind the preview route. The subsequent beta10 acceptance tested both
routes' geometry but did not require presentation parity. This was a release
acceptance gap, not a user preference or cached-settings problem.

`desktop_app.create_app` now constructs the real app and installs the same
workspace for normal startup, the compatibility preview argument, and run_dev.
No media/quota/download engines or stored user preferences are replaced.
The installer is idempotent. Legacy preview construction is not used: its
constructor monkey-patching/withdraw path was observed leaving the real root
withdrawn after native callbacks. The standard constructor maps normally.

The accepted rail order and icons remain. The active marker remains a native
3 by 24 line at x=0, vertically centered in the original row. Only its color is
now the workspace text token (dark #EEEEEE, light #202020). No pill or background
selection replaces it. The existing theme button, neutral workspace colors,
archive treatment and process-private Source typography become product defaults.
The download heading uses the existing localized `Bağlantıdan indir` label.

## Design references actually applied

- Installed UI/UX Pro Max: queried `consistent navigation selected state` in ux;
  retained the active-state line. Read pro-rules; checked both themes and long
  localized controls. CustomTkinter has no matching stack dataset, so no web or
  XAML component code was imported.
- [WinUI guidance](https://raw.githubusercontent.com/nextlevelbuilder/ui-ux-pro-max-skill/main/src/ui-ux-pro-max/data/stacks/winui.csv):
  scoped styling and light/dark semantic resources translated to existing
  WorkspaceColors tokens, preserving native callbacks and geometry.
- [Frontend Design](https://github.com/anthropics/skills/blob/main/skills/frontend-design/SKILL.md):
  the user's established neutral identity takes precedence; replace the technical
  URL heading with the existing task label, keep task-focused hierarchy.
- [Impeccable layout](https://raw.githubusercontent.com/pbakaus/impeccable/main/skill/reference/layout.md)
  and [typeset](https://raw.githubusercontent.com/pbakaus/impeccable/main/skill/reference/typeset.md):
  preserve established identity, predictable operating layout and existing font
  roles; test two desktop widths and expanded translations.
- [Critique](https://raw.githubusercontent.com/pbakaus/impeccable/main/skill/reference/critique.md)
  and [native audit](https://raw.githubusercontent.com/pbakaus/impeccable/main/skill/reference/audit.native.md)
  were read as references: inspect real rendering and distinguish source assertions
  from visual proof. No Impeccable CLI/dual-agent critique or mobile-native audit
  was run; its browser/mobile-specific checks do not certify this Tk app.

## Verification and limits

`test_product_startup.py` invokes `desktop_entry.main()` with no flags using the
real constructor and presentation; only state paths and clipboard are isolated.
It checks theme-button replacement, marker geometry/color and native window
mapping across home/download/conversion, both themes and 1300/1050 widths.
Only the test process's own client window is captured after checking HWND owner.
Images and raw evidence are under `development/test-outputs/product-startup`.
They are source-running UI evidence, not a new packaged executable. Native title
bar, physical drag-and-drop, clean-system and user visual acceptance remain open.
No build, CI dispatch, release upload, main/manifest edit or deployment is allowed
on the basis of these source tests alone.
