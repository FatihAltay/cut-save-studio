# Web editor layout — local review candidate

Base: `60ae3e881c1328bbaee819df092af0c8657ea21e`.
Branch: `codex/web-editor-layout-20261020`.
Web-only publication authorized after local validation. Desktop packages and version catalog are unchanged. Publication evidence is recorded separately after CI and deployment complete.

## Implemented

- Collapsible media pool, flexible central preview and selected-clip inspector.
- Full-width existing `SequenceTimeline`, below all three panels.
- Existing linked-text lane moved above video, followed by linked audio.
  Clip identity, trim/move/select handlers and render geometry are unchanged.
- Output settings and render action live in a native modal opened by Export.
  Native focus containment and Escape; Back/Forward state handling, focus
  return, and duplicate-click/history guards. Job progress/errors remain outside
  the closed dialog. Project layer controls remain available in a disclosure.
- Pointer/keyboard adjustable upper panel height, bounded to 240–640 px.
- Scoped neutral panel/track colors and themed scrollbars. Ruler uses the
  exact slogan `--accent` token. Light and dark text contrast is tested.
- Narrow-layout stacking; editor-only main width/hero rules do not affect the
  mounted but hidden editor on conversion pages.
- Existing language registry/content retained. New labels cover the eleven
  base locales and use the existing English fallback for other registered
  locales. This is not a claim of full translation coverage.

## Completed verification

| Check | Result |
|---|---|
| TypeScript `tsc --noEmit` + Vite production build | PASS |
| All 32 `web/client/test_*.mjs` files | PASS |
| New workbench unit/server-render contract groups | 5 PASS |
| Modal repeated open/close, Back/Forward/reopen logic | PASS — isolated logic, not browser events |
| Panel size bounds | PASS — unit test |
| All 31 registered locales render the workbench | PASS — server render, not translation review |
| Empty/four-clip existing timeline + text/video/audio DOM order | PASS — server render |
| Actual slogan accent / both theme text contrast >=4.5:1 | PASS — token/value check |
| Existing web editor media/ownership tests | PASS |
| Existing layer pixels/timing/mix/cancel/resume tests | PASS |
| `git diff --check` | PASS |
| Local preview HTTP/health | PASS |

Existing Vite bundle-size warning remains; there is no standalone lint script
in `web/client/package.json`. No paid jobs were started.

Logs: sibling `../ui-evidence/` directory, including `build.log`,
`javascript-results.json`, `test_editor_workbench.log`, `test_web_editor.log`,
and `test_editor_layers.log`.

## Real-browser acceptance completed

The initial CUA inventory was empty and IAB unavailable. Following explicit
permission to use the existing renderer test infrastructure, the installed
Playwright package and Google Chrome were used in a fresh temporary context.
No browser was installed and no personal browser profile/cookie was read.
Only loopback requests were allowed by the test route.

`development/test_editor_workbench_browser.mjs` verifies:

- Empty and multi-clip layouts at 1366x768, 1920x1080 and 390x844, no page
  horizontal overflow, full-width timeline below the upper panels.
- Media collapse, keyboard height changes and actual pointer resize.
- Native modal focus, Escape, Back/Forward, repeated open/close and bounded
  dialog geometry at each viewport in both themes.
- Two small synthetic video uploads; append, linked text, keyboard split,
  undo/redo and source frame navigation.
- Zoom, horizontal scroll, Fit reset, actual clip reorder/undo and trim drag.
- Server-rendered final preview plus actual playback time advancement;
  switching back to the source and actual source playback.
- Actual computed ruler color equals slogan color; actual timeline background
  equals the panel background in both themes.
- Turkish desktop/wide/mobile screenshots. Screenshots were visually inspected.

Evidence: `../ui-evidence/browser/results.json`, `../ui-evidence/browser-run.log`
and PNGs in `../ui-evidence/browser/`. This is desktop Chrome headless with
responsive viewports, not physical mobile/touch or other-browser certification.

A small UI fix found during QA makes Fit reset horizontal scroll to the start.
The editor page's outer scrollbar now follows its active theme too.

Screenshot Library delivery was attempted once with the supported batch helper;
it failed before upload with `hosted apps tools/list request failed with HTTP
status 403`. No alternate upload route was attempted. Local PNGs remain available.

The two Library references were resolved but their supported materialization
helper failed on Windows with `os.setxattr` missing. One bounded retry to a
new local directory failed identically; PNG destinations do not exist. No
helper bypass was used. The parent subsequently authorized implementation
from the textual requirements and supplied its own observations. This worker
does not claim to have inspected those reference images.

## Local preview

`http://127.0.0.1:18829/edit?lang=tr`

Isolated loopback server and data are under the task workspace
(`../ui-preview-state/`). The preview is intentionally left running for review;
no personal app or production setting was changed.

