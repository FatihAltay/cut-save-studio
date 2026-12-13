# Desktop workspace prototype

Opt-in source prototype based on main `7e7e07201a668776d41c90176a5ddc1ee9f18981` (PR20 and PR21 merged). Branch: `design/desktop-workspace`.

## Open

Run `development/Open-Design-Preview.ps1`, or with the existing project dependencies available: `python development/run_design_preview.py`.

The launcher uses isolated `development/design-state` preferences, queues and history. It does not replace the installed beta7 application. No server, installer, framework migration, web change, push or publication is involved.

## Scope

The user's original beta7 left icon rail is retained: same controls, order, width, icons and visual selection behavior. An earlier expanded text-navigation experiment was removed after the user's correction. The explicitly approved theme-control exception is described in the current revision below.

The start workspace offers local file selection and the existing download/edit flows. Conversion separates source/preview from output settings, destination and execution. Existing conversion widgets, canonical option values, callbacks, validation and worker are reused; advanced settings fold without destroying widgets. Native beta7 drop admission is retained and the preview adds a registered drop target. The current representative preview displays image files; video/audio use filename context rather than claiming playback.

## Design references actually used

- Local `ui-ux-pro-max/SKILL.md` and typography/accessibility rules. Its initial design-system search returned a marketing-page direction and was rejected as unsuitable for this desktop tool; only relevant typography and interaction guidance was retained.
- Previously installed Anthropic `frontend-design/SKILL.md` in `2026-10-13/task-4/photo-workspace/.agents/skills`: intentional hierarchy, restrained surfaces, native typography.
- Same project's `webapp-testing/SKILL.md`: used for the read-only live website inspection with existing Playwright and installed Edge. No browser was installed.
- https://github.com/addyosmani/web-quality-skills/blob/main/skills/accessibility/SKILL.md : keyboard activation/focus, readable contrast, drag alternatives. No Lighthouse/ARIA compliance claim is made for Tk.
- Live https://www.cutsavestudio.com screenshot: brand context only; its hero/navigation was not copied.
- Adobe Fonts recommendation connector was queried. Its output did not establish suitable multi-script coverage or packaging rights; Segoe UI remains in use and no fonts were installed.
- GitHub connector confirmed PR21 merged at the base SHA above; Git fetch also verified current main.

The Computer Use/browser REPL failed to initialize (missing Windows platform directory). Own-process Tk callbacks and Pillow window-handle capture were used instead. Screenshots capture the test window, not the full desktop.

## Evidence and testing

See `development/design-evidence/design-test-results.json` for a per-language matrix and exact checks. Real screenshots are in the same local ignored directory. Before shots are unmodified main; after shots are the opt-in prototype. The colorful source is a synthetic test image, not user media.

The supported list comes from `localization.LANGUAGES` after `enable_modern_languages`: tr, en, de, es, pt, nl, fr, it, ru, ar, uk, az, tk, uz, kk, ky, ug, tt, ba, gag, crh, kaa, kum, nog, sah, cv, tyv, kjh, alt, cjs, krc.

New prototype text has explicit catalog entries for all 31, including expanded/collapsed advanced states. No new variable placeholders are used. Legacy application's pre-existing translation coverage is outside this prototype's changes. These are draft translations: native-speaker accuracy has NOT been reviewed, particularly for the less widely used Turkic languages. Complete keys and successful rendering do not establish linguistic accuracy.

Each language: home/conversion rendered at 1300x880 dark and 1050x720 light; new visible copy checked for horizontal fit, original icon rail width verified. Arabic and Uyghur get right-aligned new headings and reversed source/output ordering. Original controls keep their native behavior; this is not a claim of complete app-wide RTL or screen-reader compliance.

Additional checks: real PNG-to-WEBP worker and completed queue record; synthetic long filename; valid/invalid/busy native drop callbacks; advanced disclosure preserves options; Enter/focus on content Home action; CTk scaling 100/125/150 percent; editor drop registration. Existing file-drop/conversion regression suite: six unit tests plus conversion validation script passed.

Not tested: physical Explorer mouse drag, changes to Windows DPI settings, screen-reader behavior, native-speaker review, clean-PC packaging. UI selection callbacks and CTk scaling are not equivalent to those checks.

Final original-left-rail proof: the 54 x 880 left strip of before-convert.png and after-convert-selected.png matched pixel-for-pixel (difference bounds: null). Source drag highlight also passed (border 0 -> 2 -> 0).

## Blue refinement (follow-up to 4f01cd7)

Only workspace colors changed. `desktop_workspace_colors.py` scopes palette application to the start and conversion content roots. Shared ui_theme/brand tokens, the original left rail, web and other workflows are untouched. No new UI copy was introduced.

Guidance used directly: UI/UX Pro Max `professional desktop blue --domain color` returned professional navy with a #0369A1 accent; this informed the blue family, not an automatic preset. Anthropic frontend-design's restraint principle keeps one deliberate emphasis. Impeccable's current `.agents/skills/impeccable/SKILL.md`, `skill/reference/colorize.md` and `craft-floor.md` were read as references; its launcher/hooks/telemetry were not installed or run. Its Operate + Read guidance led to neutral body copy, action/selection-only blue, and independently checked theme states.

Chosen role values: action #0067A6; hover #0078B8; pressed #004D80. Focus is #67C5F3 on dark and #005384 on light. Disabled controls use neutral surfaces/text. Normal/hover/pressed white-text contrast: 6.02, 4.80, 8.85. See `design-evidence/blue-color-results.json` for actual foreground/background measurements, body/selection/disabled/focus ratios and state verification.

The 31-language / 124-screen regression, real PNG→WebP conversion, native drop callbacks and keyboard tests were rerun. The color-state test additionally exercises both themes and verifies the original rail through matching active-tab captures. Physical pointer/Explorer and native-speaker review limitations remain unchanged.

## Current neutral workspace revision

This supersedes the blue iteration above. The rail tabs remain unchanged; the user's approved exception is a native theme button in the original theme allocation. Conversion now groups output choices, destination, start/status and cancel together on the right. Quality, lossless and resolution preset stay visible. Detailed controls keep their original widgets and values in the disclosure. The original outer scroll handles expanded content; nested scrolling was rejected because Tk sibling placement did not correctly clip rehomed widgets.

The primary action is neutral: dark #EEEEEE / #202020, light #202020 / #FFFFFF. Blue is reserved for keyboard focus with a neutral gap. Full-video/cuts controls use real Source Sans 3 Bold, neutral selected fill and an underline; original strings and callbacks are preserved. The downloader's existing three-language dictionary is not claimed as 31-language coverage.

Type roles: title 24px Bold, section 18px Bold, controls 14px, metadata 13px. Source Code Pro is limited to numeric/time roles. The role layer bypasses the legacy small-size remap and never changes rail tab fonts. Official unmodified Adobe OFL fonts, commits, licenses and hashes are in assets/preview-fonts. Registration is process-private. Coverage checks span all 31 prototype locale strings; Arabic/Uyghur choose the verified Segoe UI platform fallback. This does not establish coverage for every arbitrary filename or legacy string, shaping correctness or complete RTL support. Long names use measured middle ellipsis; the original path remains in the source model and tooltip.

References actually read and applied, documents only (no remote hooks/engines):
- Impeccable e9be87dd9bc4ede6adc7e40cd23e416a7e1d5313: skill/reference/layout.md and operate.md for predictable task order, proximity and restrained product UI; plugin/skills/impeccable/reference/colorize.md for semantic roles and independently composed themes.
- Impeccable plugin/skills/impeccable/reference/typeset.md for fixed type roles, measured hierarchy and fallback stress testing. This is an umbrella skill reference, not an independent font plugin.
- meodai/skill.color-expert 29188b28ef2a7b374a1ea0fb71303f5252f0d372 SKILL.md for reference-to-semantic-to-component mapping. Its reference collection is not redistributed.
- Anthropic knowledge-work-plugins f652327d4e953d7957d99e735c3c7f9964e9d2e5 design/skills/design-system/SKILL.md for state/token consistency.

Evidence: design-evidence/revision-results.json records actual Tk family, metrics/measure, glyph coverage, theme callbacks/persistence, contrast and rail pixel comparison. test_desktop_design.py exercises the 31-locale rendering and conversion/drop regression. Current screenshots use revision-* names and include both download selection modes. Physical Explorer drag, native-speaker review, screen-reader audit and OS DPI changes remain untested.

The opt-in bootstrap defers idle flushing while the original root constructs its widgets, restores the methods in a finally block, then maps the finished window. This avoids an observed early Configure/scroll-width feedback during CTk constructors without changing StudioPro.py. The screenshot harness services the event loop for bounded intervals instead of unbounded update(), which could continually drain the media/UI timers after a scaling change. Conversion columns use breakpoint hysteresis to avoid scrollbar-width flips. Quick diagnostic mode is SCS_QUICK_CHECK=1; only a report with languages=31 establishes the full matrix.

## Latest polish: stable geometry, neutral interactions, archive

This supersedes the preceding underline, blue-focus and three-language descriptions. The downloader now uses two equally sized controls in a shared neutral capsule, with a fine selected border and no underline. The original button callbacks and arrow/Enter/Space navigation remain. Repeated downloader branding was removed to prioritize the task heading. Turkish title is sentence-case “Video indir”. Tk reports Source Sans 3 Bold for the complete heading (24px role, 18pt actual); I and İ both measure 7px. All letters in the new download/archive catalogs are covered by the registered font or the verified Segoe UI fallback. This is not a font-substitution diagnosis for the dotted capital.

The old CTk adapter changed secondary action text to brand blue on Enter/Leave. Scoped widgets now bypass that color-only callback while keeping their action and native neutral hover. Focus is neutral too. No delayed blue reset or added hover animation is used. The native scroll track remains allocated; the first minimum-width-only attempt still shifted one pixel, so it was rejected. At 1050×720 the URL field remains x=72, width=933 and the secondary action x=845, width=160 across short/full and overflowing/cuts modes. Native repaint is requested before window-only screenshots to avoid stale PrintWindow contents after scrolling.

Conversion execution controls are fixed below the existing scroll viewport. Their state mirrors the original engine-owned controls, and each activation delegates once. At 1050×720 start/cancel are at y=652, height=40; progress is y=636. The legacy progress widget is temporarily restored as a pack insertion anchor during existing category callbacks, then hidden again. Long filename ellipsis uses a full-width label allocation so it cannot shrink repeatedly. Original files, options, queue and beta7 drop handlers are unchanged.

Archive cards use neutral surfaces and selection; the old blue/orange raster glow is bypassed before new records are constructed. Action labels can wrap. Empty, populated, selected, hover and preset-return states use only in-memory fixtures during tests. Shared right-hand CTk controls receive explicit neutral tokens, including lazy service/editor controls; original left icons/fonts/order remain. The small requested selected-left-tab marker is a native 3px overlay; only it and the approved theme control differ in rail pixel comparisons. Weak caches avoid retaining destroyed archive widget trees.

`desktop_download_copy.py` provides 61 explicit dictionary entries for each of 31 locales, including captured navigation tooltips. A narrow opt-in lookup hook in `desktop_url_panel.text` retains callable identity and leaves normal launch behavior unchanged. `desktop_archive_copy.py` fills the archive labels exercised by the empty/populated fixtures. Technical codec names, units and key names remain invariant. Missing download keys are visibly marked and recorded, never silently substituted. These are draft translations requiring native-speaker review, especially the less widely used Turkic languages. This does not claim full application translation, third-party runtime messages, complete RTL/shaping, or all recovery-dialog and size-estimator prose.

Additional documents read, without executing their scripts/installers:
- https://github.com/ehmo/platform-design-skills/blob/main/skills/macos/SKILL.md — predictable desktop controls, resize and keyboard behavior, adapted to Windows/Tk.
- https://github.com/dickwu/apple-design-skill/blob/main/SKILL.md and its accessibility/layout/typography/color/designing-for-macos/segmented-controls/buttons/scroll-views/cross-platform references — inspect actual screenshots, retain established navigation, use explicit state tokens and iterate.
- Apple's official segmented-controls, layout and accessibility pages were opened for source verification. No SwiftUI/AppKit migration, blur or new framework was introduced.

Final evidence files: `polish-results.json` (download matrix, gutter coordinates, actual font metrics, repeated real pointer Enter/Leave, keyboard callbacks, footer bounds, style timing); `archive-results.json` (31-locale empty/populated archive matrix, missing-key list, selection/hover/preset callback); `revision-results.json` (contrast, private fonts, theme persistence, rail comparison); `design-test-results.json` (home/conversion locales, real synthetic PNG-to-WEBP, drop and scaling regression). A report's `status` and locale count are authoritative. The Library replacement/create receipts are kept alongside the captures in the ignored evidence directory. Windows extended-attribute limitations are recorded with identity sidecars rather than claimed successful xattrs.

Final upstream verification: `origin/main` advanced to `a33af02200fa41da9b4ae63c331df561c3edaf1a` (PR19/22 web-only changes). It was merged locally without conflict in `052b97c`; `git diff origin/main -- web` is empty. No remote branch was pushed, no package installed/replaced and no release published. `verify_workspace_polish.py` runs the four native suites sequentially to prevent pointer/window races. Foreground ownership is checked before OS pointer movement; a fallback native-event run is explicitly distinguished in the report. The full final downloader run recorded 39 Enter and 39 Leave events with 80 color samples, a zero-pixel gutter shift and 12 style refresh measurements averaging 21.27ms (max 23.90ms) on this machine. These are measured costs, not frame-rate guarantees.


## Source-aware desktop conversion (2026-10-15)

The desktop accepts one source independently of the previously selected category. A bounded background FFprobe inspection drives category choices; attached cover art does not count as video. Silent videos cannot select audio extraction. Pillow verifies image sources. New selections supersede earlier probes, and failed/mixed selections retain the previous source. Mixed batches are explicitly rejected because this desktop input is single-source; no file is silently omitted.

`desktop_conversion_filter.py` owns source policy only. `StudioPro.py` applies it before selection and conversion, and rechecks the actual source in the queued worker. Persisted target preferences are intersected with untranslated option values, so translations do not bypass or break validation. No shared settings, codec catalog, web files or release files changed. Rapid source replacement also now retains the prior preview image until CTk has swapped its native image.

Validation: `development/test_desktop_conversion_filter.py` exercises real MP3, cover-art MP3, audio-only MOV, MP3 with an MP4 suffix, video+audio, silent video, PNG, and invalid media; native drop callbacks, invalid category/target settings, stale probe exclusion, busy input and mixed-batch rejection. Real UI conversions MP3→WAV, video→MP3, PNG→WebP passed with no callback errors. Evidence is in `development/design-evidence/source-filter/results.json`; captures are audio-dark.png, audio-light.png and video-to-audio.png. Existing design quick acceptance passed (both themes, advanced-state preservation, image conversion, keyboard and 100/125/150% CTk scaling); six native-drop/project-settings unit tests and conversion validation passed.

Runtime used for the final acceptance is the existing verified package's `_internal/bin` FFmpeg/FFprobe, not the newer PATH build. FFmpeg SHA256: `0e22e492846194b38206f8dcd1f2b1f0c099bb30d5d4eabc6e85a47fe0d0d074`; FFprobe: `bda297324320d27c9fc7045e671b81b9fc4d129497020d054ed1af365e73c626`. This is a beta6-r8 verified package runtime; the final beta7/release runtime must be checked again by the release integrator. AIFF/pcm_s16be and ALAC/M4A encoded and decoded a real 0.4-second sample successfully (`runtime-candidates.json`). These are recommendations, not enabled targets: the shared engine/catalog owner must implement and validate them before exposure.

Library receipts: `source-filter/library.json`. Audio dark: `libfile_f25220d60b9c81919ac10afe5d082360`; audio light: `libfile_1452cbaf47f0819191a163cec5d46a5f`; video→audio: `libfile_e975ba33b4148191b734ad8543d836a3` (all version 0). Windows xattrs are unavailable; receipts remain sidecars. Physical Explorer gestures, screen-reader behavior and linguistic review are not covered by this acceptance. No package was published or installed by this work.

## Packaged opt-in

Beta8 also includes the existing prototype behind `CutSaveStudio.exe --design-preview`. The normal entry remains unchanged. Preview font files and licenses are bundled; CI verifies their presence.
