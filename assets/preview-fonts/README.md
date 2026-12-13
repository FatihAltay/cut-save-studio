# Preview font assets

Unmodified static TTFs downloaded from Adobe's official GitHub repositories.
Both families use SIL OFL 1.1; the complete copyright/license files are adjacent.
No global font registration is performed. The opt-in preview loads these fonts
with `AddFontResourceExW(FR_PRIVATE)` and verifies its return values and Tk families.

- Source Sans 3 Regular/Bold: `adobe-fonts/source-sans`, release commit
  `87b37a2daaed80fcb8e8ccb0085c4d72ddade12e`, `TTF/SourceSans3-{Regular,Bold}.ttf`.
- Source Code Pro Regular: `adobe-fonts/source-code-pro`, release commit
  `803b7e23ec97ae58b6232ea76519a76d428ba268`, `TTF/SourceCodePro-Regular.ttf`.

Source Sans 3 carries workspace UI roles. Source Code Pro is limited to timecode
and progress metrics. The preview reads font cmap coverage and chooses an
available Windows font for script text not covered by Source Sans. No platform
fonts are redistributed. Test evidence records each locale's chosen family,
coverage, actual Tk font metrics, and private font load result. Coverage alone
does not prove shaping, bidi correctness, or linguistic quality.
