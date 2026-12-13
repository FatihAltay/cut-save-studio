# Demo audit: 19 October 2026

Baseline: `7667047292cff9c729a759a5a027c5eb626dec0a`.
Isolated branch: `codex/demo-audit-20261019`. Existing checkouts are preserved.
Evidence: sibling `../audit-evidence/`, plus test-generated `development/test-outputs/`.

## Scope and limits

An exhaustive product of formats, codecs, resolutions, durations, sizes, quotas,
languages, output modes, platforms and network conditions is astronomically large.
Coverage is measured separately for source/target routes, meaningful pairwise
settings, boundary cases, and actual end-to-end media results. A passing logic test
does not certify a physical GUI, installed package, OS, or third-party site.

Execution uses one Python test file at a time, two logical CPUs and below-normal
priority. Initial disk free: 186,709,938,176 bytes; available RAM: 44,718,776 KiB.
Large size boundaries use mocked metadata and tiny fixtures. No production load,
paid CI, account secrets, browser cookies or signing keys are used. No release or
deployment is performed.

## Inventory and risk matrix

| Priority | Surface | Inventory / dimensions | Verification |
|---|---|---|---|
| P0 | Web video convert | MP4, MKV, MOV, WebM; runtime-compatible H.264/H.265/AV1/VP9/VP8/ProRes HQ/FFV1/MJPEG | Every advertised source-target route; codec selection; actual decode |
| P0 | Native video convert | MOV, MP4, MKV, AVI, WebM, ProRes 422 HQ, DNxHR | Capability inventory; source filtering; native execution separately |
| P0 | Audio | WAV, FLAC, MP3, AIFF, ALAC, M4A, AAC, Opus, OGG; native WAV float | Actual encodes; video extraction vs silent video rejection; rates/channels/target bytes |
| P0 | Photos | PNG, JPEG, WEBP, TIFF, BMP; native ICO | Target 1 MB; unreachable target; quality 40/95; lossless; resize; metadata; cancellation |
| P0 | Cuts / rough edit | Full/single/multiple ranges, split/delete/undo/redo, mixed still/video, audio on/off | Exact duration/frame counts; malformed/missing media; source hashes |
| P0 | Compression | Target/quality, lossy/lossless, aspect preservation, audio allowance | Measured output; cap-1/cap/cap+1; impossible target rejected before publication |
| P0 | Downloads | Full/cut/multiple ranges; video/audio/artwork; single/multi-output | Own or openly licensed tiny fixture; no cookies; each network site independently classified |
| P1 | Source-aware options | Video+audio, silent video, audio with cover, photo, malformed input | Runtime capability intersection; mismatched suffix; stale probe; selection rejection |
| P1 | Names / queue | Unicode/spaces, collisions, resumed/cancelled work, multiple formats | Existing output preserved; source unchanged; correct suffix; partial cleanup |
| P1 | Monthly quota | Guest/web/desktop pools, UTC month, reservation, retries, cancellation, owner/admin | Local synthetic users; logical thresholds; no production account changes |
| P1 | Drop | One/many/mixed files, Unicode paths, busy state | DOM/Tk callbacks; physical OS drag remains distinct |
| P1 | Web UI | Source/target settings, ranges, budget, owner controls, progress, i18n | 31 JavaScript test files; TypeScript; Vite build |
| P2 | Distribution | Windows beta.11; macOS ARM/Linux beta.9 | Read-only GitHub release metadata; installed and clean-system acceptance separate |

Web input extensions: mp4, m4v, mov, mkv, webm, avi; aiff, aif, wav,
flac, mp3, m4a, aac, ogg, opus; png, jpg, jpeg, webp, tiff, tif, bmp, ico.

Monthly source-byte limits (decimal): guest video 200 MB, photo/audio 20 MB;
web free video 2 GB, photo/audio 100 MB; desktop free video 10 GB,
photo/audio 3 GB. Upload accounting, UTC month rollover and separate pools are
tested locally. Live signed-in owner/admin and real Google flows remain untested.

## Initial verified results

- GitHub release metadata confirms Windows beta.11 and macOS ARM/Linux beta.9.
- Live home GET: HTTP 200, 149,003 bytes. This is availability, not live media acceptance.
- 31 JavaScript test files pass; TypeScript and Vite production build pass.
- Browser/native control inventory is empty. Existing application-owned Tk tests
  may exercise widgets, but do not certify manual interaction or physical dragging.
- Sandboxed TestClient blocked; equivalent elevated isolated boundary test passes.
- Further results and defects are recorded after the sequential suites complete.

## Findings and corrections

1. `quota_diagnostic_client.py` omitted the entitlement database used by the
   current quota sync implementation. This made closed native acceptance fixtures
   report `desktop_initial_connection_required`. The diagnostic service now creates
   the real empty entitlement schema. A regression verifies accept, sync and replay
   with network connections forbidden. This is a diagnostic fix, not a change to
   the production quota policy.
2. The native conversion fixture used a real default service and reused durable
   development queue/history paths. It now uses a closed service and fresh state.
   Other native workflow fixtures also use the closed service. No personal account
   or preferences are loaded.
3. The native resize fixture assigned a path directly, bypassing the current
   source-probe contract. It now calls the real asynchronous source selection path.
4. The web download-name test still expected the owner's queue to hide its own
   filename. The current queue intentionally shows sanitized basenames. The test
   now checks that contract and retains full-path and cross-session privacy checks.
5. The expanded native format test treats the ICO size notice as expected and
   verifies the actual decoded icon dimensions. It covers seven native video
   formats, ten audio formats from audio, ten audio formats extracted from video,
   and six image formats. All media outputs are decoded and checked.

No confirmed defect in the normal production conversion/render path has been
identified in this bounded audit. Test-harness failures are not presented as
production regressions. All changes stay local; no paid CI or release is triggered.

## Measured coverage

- 178/178 advertised web source-target routes: generated source, HTTP upload,
  job creation, result download, actual decode, expected codec and original hash.
- Pairwise settings: container (4), compression (3), resize (3), source audio (2).
  72 total combinations, 66 supported combinations. Twelve selected rows cover
  all 53 value pairs; eleven encode successfully and WebM + target-MB is correctly
  rejected because the current target-size encoder requires H.264. This coverage
  percentage applies only to these four dimensions, not the entire product.
- Native rough edit: split/delete/undo/redo, cancelled and committed pointer trim,
  mixed photo/video export with 90 frames and audio.
- Native layers: preview/export/restart, 60 frames, temporal overlay checks,
  actual audio interval, cancellation and tamper rejection.
- Native resize: 640x360 H.264/AAC video, 320x160 alpha WEBP, preview open/close,
  duplicate-start rejection and cancellation with no extra published output.
- Small remote fixture: MDN `shared-assets/videos/flower.mp4`, under the repository's
  [published license](https://github.com/mdn/shared-assets/blob/main/LICENSE.md).
  Full video, single cut, audio extraction, direct image and multi-output pass.
  Joined 0.5–1.5 + 3–4 second selections produce MP3/WAV of 2.000 s and
  MP4/MOV of 2.002 s. No cookies, login, DRM or access-control bypass.
- Live read-only: home HTTP 200; `/api/health` reports ok; `/api/updates` confirms
  Windows x64 beta.11, macOS ARM beta.9, Linux x86_64 beta.9. macOS Intel is unavailable.

## Remaining acceptance boundaries

- Physical browser/mouse/Explorer gestures: BLOCKED by empty control inventory.
  Own-process Tk callbacks and captured windows are tested separately.
- Installed Windows beta.11 and clean-machine installer acceptance: NOT TESTED.
  Source runtime uses Python 3.14, FFmpeg 9.0.1 and Pillow 12.3.0. Source success
  cannot be used as proof that the published binary contains these test changes.
- macOS, Linux native, iOS and Android execution: NOT TESTED on this Windows host.
- Production Google sign-in, signed-in quota/account/admin mutation: NOT TESTED;
  policy/ownership/cancellation/replay tests use isolated local synthetic accounts.
- YouTube, TikTok, Vimeo and other downloader sites: NOT TESTED. The working MDN
  direct HTTPS fixture does not certify any of those extractors. No permitted
  owner-supplied site-specific sample was available in this task.
- Word DOCX/RTF/ODT → PDF/DOCX/RTF/ODT/HTML/TXT: allowlist tested and Word registry
  capability detected; actual conversion NOT TESTED. The existing COM launcher
  adjusts instance properties before confirming exclusive process ownership, so
  it was not run against the user's existing Office environment under the
  restriction against changing existing application settings.
- Browser visual responsiveness, physical DPI and mobile touch behavior remain
  unverified. Frontend logic/build success is not a browser E2E claim.

## Demo recommendation

Use the generated `../audit-evidence/demo-media/` inputs. Rehearse conversion,
H.264 compression, photo target 1 MB, two non-overlapping cuts and rough-edit
export. The MDN direct link is the verified remote-download example. Demonstrate
the actual downloaded result and its duration/format; avoid claiming every online
site or OS was certified. A short rehearsal on the installed beta.11 and the
recording browser is still needed before recording.

## Continuation 19 October 2026 22 39

Inherited changes were preserved in checkpoint d6a716d. This continuation stays
in the audit checkout; no main checkout, Classic UI, published package or live
service was changed.

### New confirmed corrections
- document_convert.ps1 refused an existing Word session before COM mutation,
  identifies a new private Word process and assigns it to the private job before
  probing its window. Application settings are changed only after ownership check.
- document_convert.py now recognizes only a standalone MSP_WORD_ATTACHED marker.
  PowerShell errors can echo the command itself; substring matching previously
  produced false attachment evidence. A sentinel Word document and settings survive
  the rejected conversion; the normal success marker also passes.
- demo_audit_runner.py now uses a timestamped results directory so repeat runs
  cannot overwrite inherited failed or successful logs.

### New execution evidence
- Real Word: DOCX/RTF/ODT to six targets, 18 outputs. The first validator read UTF-8
  logs using the Windows default encoding and falsely failed. The SAME outputs were
  revalidated without re-encoding: documents-1792438049870565300/revalidated-results.json.
  A failed initial COM Hwnd attempt is retained in documents-1792438013166021900.
  HTML pagination changes; TXT is plain text, not a table/image preservation claim.
- Physical Modern mouse/file-dialog action: synthetic 6-second MP4 converted;
  830229-byte output independently probed and fully decoded. Local source GUI uses
  a closed diagnostic quota service, not real account acceptance. User-input detection
  stopped further window control; no user window was closed.
- Real Edge browser with isolated profile and real local backend at port 18819:
  photo target 1 MB -> 993013-byte JPEG, 1400x1400, decoded; video target 0.3 MB ->
  262160-byte MP4 (12.61% below approximate target), decoded; ranges [1,2),[3,4)
  -> 48 frames / 2.000 seconds, decoded. See browser-continuation/*.json.
- Video estimate after waiting for the server: 500 kbps -> 630.375 KB;
  1500 kbps -> 1.399 MB. Photo estimate remains content-dependent without a numeric
  prediction; output is measured after conversion. Do not advertise numeric photo estimation.
- Browser TR/EN/AR at 390/1366 px: no horizontal overflow; input retained through
  locale changes. Dark all three; light TR/AR checked. Arabic still has English
  helper strings: WARNING, not complete localization. This is headless Edge DOM/
  screenshot acceptance, not physical mobile/touch or all-language acceptance.
- Targeted regression: conversion_validation, photo_target, quota_diagnostic_client
  3/3 PASS (regression-1792438517176401500). Word ownership sentinel PASS
  (word-ownership-1792438542688397400); final Word PDF smoke PASS.
- Harness attempts retained: strict duplicate text selector after successful video
  export; missing input type selector in editor; incorrect label selector. These
  are harness failures, not failed output encodes. Corrected editor flow passes.

### Remaining scope
Installed beta.11 / clean Windows, macOS/Linux native, physical drag/drop and DPI,
full language matrix, audible A/V listening, provider-specific sites, live login/
owner/admin and real offline reconnect remain NOT TESTED. Earlier quota/ownership
unit tests are synthetic. No media source-engine regression is claimed resolved
without evidence. Current Word conversion needs Word closed; it rejects safely.

Demo-safe in the tested source runtime: video conversion, approximate H.264 target,
photo maximum 1 MB, two exact non-overlapping cuts, and previously verified rough
edit outputs. Rehearse the installed recording binary separately; it does not
contain these new source-only Word fixes. No deployment or package publication.

## 2026-10-19 22:46:44 Additional user requests
- Modern now installs one stationary WorkspaceBrand above all workspace content.
  Feature headings remain. Duplicate per-panel brand labels are removed only in
  Modern; Classic entry/source files remain unchanged. Mapped own-window check:
  Download, Convert, Edit, Home, Web, Contact, Account all report title (78,14)
  and slogan (78,44), relative to the 1100x850 client area. Screenshots reviewed.
- Still clips: right-edge drag may extend beyond initial five seconds, asynchronously
  preparing only on release through existing still/exact-source/render engines.
  Drag ghost shows changed duration; undo/redo is one clip transaction. The initial
  numeric duration entry no longer occupies the header. Existing 60s cap remains.
- Tests: test_demo_brand_photo.py PASS (Tk callback drag 5->7->undo5->redo7->3,
  90-frame export and full decode); test_demo_brand_layout.py PASS (mapped geometry
  and real window captures, not physical mouse). native_rough_ui + sequence_contract
  regressions 2/2 PASS. Evidence: brand-photo-1792439091022549600,
  brand-photo-1792439165939488700, regression-1792439105500176700.
- First hidden header check returned zero geometry; not used as physical position
  proof. The later mapped check supplies nonzero verified coordinates.
- No installer rebuild, push, live deployment or Classic modification.

## 2026-10-20 08:27:19 Physical timeline acceptance and continuation
- Workspace codex/demo-audit-20261019 preserved from a732860; Classic and main checkout unchanged.
- Real Windows SendInput mouse: photo OUT 5->7 seconds; video OUT 6->4->5 seconds; music OUT 5->3->5, music IN 0->1 seconds (source offset also 1). Confirmed own application window, synthetic fixtures only.
- Reproduced video OUT handle being intercepted by overlapping playhead. sequence_timeline.py now reserves ruler area for playhead and clip body edges for trimming. Physical re-test PASS.
- Added one music lane to existing final timeline. Edge/body gestures update existing layer_config and reuse apply_layers/NativeMusic/render validation off Tk. Audio source duration from existing probe clamps OUT to source end; physical 5->6 seconds on 6-second source PASS. No looping or invented source media. Existing video exact PTS trim unchanged.
- Invalid audio extension first safely rejected, previous interval preserved; then UX improved with source-end clamping. Error detail clears stale attempted interval. Evidence state: brand-photo-1792473404783831500 and brand-photo-1792473676934247800.
- Found source_labels Configure feedback loop while preparing a single video. Bounded diagnostic stack showed repeated CTk font/dimension configuration. Set height/font on creation; update text only on change. Failed hidden/mapped attempts preserved in tool logs and documented below; not PASS.
- test_demo_timeline_edges.py PASS on final code: video 96/120/144 frames, source boundary, audio 3/5 seconds and left trim, real final 144-frame output with audio, full decode. Evidence brand-photo-1792473943726256000. Earlier pre-fix test passed once at brand-photo-1792473430813024400 but later stalled; not used as final proof.
- Header geometry recheck seven tabs PASS, title (78,14), slogan (78,44); physical tab switching Download/Convert/Edit/Account/Web/Contact also inspected. Evidence brand-photo-1792473729834691700.
- Regression 5/5 PASS: sequence_contract, native_layers_ui, native_layer_duration, portable_project, web_queue_cancel. Layer tests rerun after metadata change, 2/2 PASS. Rough/layer UI rerun after source label fix recorded separately.
- Test fixture initially assumed source insertion order (photo before video); rejected exact interval. Fixed fixture to identify photo by actual source path; product order untouched. Hidden-window attempt had stale/no-op physical gesture; repeated setup visibly before acceptance. Do not count those no-ops as PASS.
- Scope limits: existing single music layer only, no multi-track editor; audio gesture undo not added. Physical listening/A-V subjective sync, installed EXE, clean PC, macOS/Linux, full DPI/language matrix and real account/offline/provider tests remain NOT TESTED. Arabic fallback and numeric photo estimate warnings remain.
- No deploy, push, packaging or user data changes. User's older open GUI left intact; only own MOUSE ACCEPTANCE windows closed.

## 2026-10-20 08:57:31 Preview continuation and focused Kurgu controls
- Continued from 9b4dc3a, clean audit worktree. No Classic, personal media, installation, deploy or other checkout changes.
- Physical mouse reproduced: after preview ended, selecting 3.083 s then Play restarted at 0.152 s. Cached play_sequence only toggled pause; ended player reopened at zero. Added SequencePlayer.play_from and use it when returning from hidden still selection. Physical retest starts at 3.083/3.153 s. Before/after evidence: brand-photo-1792475362290127900 and brand-photo-1792475441200651400; final UI run brand-photo-1792475646515805800.
- User requested more professional Kurgu buttons: neutral rounded surfaces, spacing, selected tool state, single actual playing/paused icon and dynamic action tooltip. Existing timeline geometry and engine unchanged. Real dark/light screenshots in final UI evidence folder.
- test_demo_preview_resume.py PASS: real libVLC paused/stopped/ended selection resumes at 3/2/3 s, icon follows player state. Evidence brand-photo-1792475786713128600/replay-results.json. Not physical speaker listening.
- test_demo_av_transitions.py PASS: synthetic red/440 Hz, blue/880 Hz, green/660 Hz clips; 144 decoded frames, transitions at frames 48/96, frequency transition estimate 0 ms relative to video (20 ms windows, 5 ms scan; acceptance one 24 fps frame). Minimum transition-window RMS 0.0856/0.0862, no silent window at joins. Full decode exit0. Evidence av-transitions-1792475644875795600/results.json. Output measurement is not device latency proof.
- Regressions native_rough_ui and sequence_contract 2/2 PASS, regression-1792475626850952600. Earlier passed broad suites reused, not re-run.
- Failed attempt retained: new transition fixture initially passed prepare_source dict to source_from_index; corrected fixture to wait ready/index_done. No product workaround. Text edit helper initially used locale encoding; own truncated sequence_timeline write restored from unchanged HEAD then reapplied UTF-8; compilation passed. No user diff lost.
- GUI no-op clicks due coordinate mapping not counted as acceptance. User-input signal respected; resumed only after user explicit approval. Only own AV ACCEPTANCE windows closed.
- Still NOT TESTED: physical speaker/listening A/V latency, Bluetooth/device buffering, installed EXE, clean PC, macOS/Linux, new high-DPI/multilanguage matrix. Prior Arabic fallback, numeric photo preestimate and real account/provider acceptance warnings remain. No claim all demo coverage finished.

## 2026-10-20 09:10:00 Project FPS and editing icons
- Continued current 541b5a8; Classic unchanged. Added EditOutput.frame_rate, shared rational cadence parser and visible Project FPS control. Default preserves source; explicit output cadence drops/repeats frames after exact source cuts. Source IN-inclusive/OUT-exclusive identities retained. Fractional labels map to exact rational rates. Queue serialization remains backward compatible.
- Replaced Kurgu text/glyph toolbar with original monochrome geometric CTkImages: play/pause, zoom, fit, cut, delete, undo/redo, pointer and snap. Tooltips, neutral buttons and keyboard focus retained. Real light-theme check exposed white icons caused by app palette transition versus CTk mode; icons now follow semantic palette. Final light/dark evidence brand-photo-1792476390628604000. No Classic changes.
- test_demo_project_fps.py: 10 real CFR/VFR renders PASS, default/25/29.97/60/240, expected counts/rates/full decode. Evidence project-fps-1792476129347727000/results.json. Invalid rates rejected. native_rough_ui + sequence_contract 2/2 PASS (regression-1792476097931704300); queue projection 1/1 PASS (regression-1792476293442960100). Preview resume real VLC PASS (brand-photo-1792476275243927200).
- Physical mouse selected 60 FPS, played 6 s preview, independent ffprobe 360 frames/60 fps (brand-photo-1792476146921623200/fps60-preview-probe.json). Final light GUI icons visibly dark/readable. py_compile and git diff --check PASS. Web HTTP200 at http://127.0.0.1:18819/.
- NOT TESTED: installed package, clean PC, macOS/Linux, fresh full language/DPI matrix, physical speaker latency. Previous audio transition measurement remains evidence for unchanged audio path; not repeated. No deployment/push/package. Report generated separately outside repository.

## 2026-10-20 09:37:20 Visible source audio and music timeline lanes
- Root cause: waveform shared tiny video card; no dedicated source audio lane, music only filename. Old 1000 Hz resampling removed sound above 500 Hz. Extract real 48 kHz PCM envelope in existing bounded worker pool; display normalized peaks (not dB meter). No render/audio processing change.
- V1 thumbnails, A1 linked source-audio clips, A2 existing music layer waveform. Added visible Ses ekle shortcut to existing layer editor. Exact source trim/reorder/undo remains shared; A1 edge edits video+audio together. Music waveform keyed by source path/stat/start/duration; late old result ignored, one pending music extraction. Existing cancellation/process cleanup retained.
- Targeted test_demo_audio_lanes.py PASS: three linked source lanes, real 6000 Hz signal visible (128 peaks), A1 trim 48->36 frames then undo48, Tk errors empty. Final evidence brand-photo-1792478192247055300/audio-lanes-results.json + audio-final.jpg. Physical mouse prior run brand-photo-1792478091682984500: first linked clip2->1.5s, music5->4.505s; dark/light snapshots. Thumbnail clearance fixed104px after check.
- Regression sequence_contract 5/5, native_layer_duration 9/9 PASS. Preview resume real VLC PASS brand-photo-1792477935018355100. Existing broad media tests not repeated; no renderer changes. Final py_compile/diff checks.
- Failed attempts preserved: fixture initially waited for off-screen assets; selected Edit and fit before wait. Fixture omitted required canvas; supplied real config. Drag fixture assumed120px/s after Fit; corrected delta to currentscale*0.5. Own helper encoding/newlines repaired before execution; no user changes reset.
- NOT TESTED: installed package, physical speaker latency, full DPI/language matrix, macOS/Linux. Existing single music layer only; no arbitrary multitrack/unlink/mixer implemented. Classic untouched; no push/package/deploy. New short report outside Git.

## 2026-10-20 10:32:05 Independent multi-track audio
- Continued a1248f1, Classic frozen. Added stable audio clip/lane IDs, multiple file addition, video audio detach with source mute, independent move/edge trim/split/delete/gain and atomic audio+video undo/redo. Split pieces retain one lane. Existing shared Layers/EditRenderer mixer, limiter and exact video boundaries reused; queue saves/restores tracks and mute state.
- PASS: test_demo_multitrack.py real three-track render/full decode + recovered queue render; measured 440/660/880 Hz at intended time windows. Detached -6 dB amplitude 0.06260 versus other tracks 0.12477/0.12493; original audio not doubled. Multi-file add, detach undo/redo, split undo and same-lane IDs passed; Tk errors empty. Final evidence ../audit-evidence/brand-photo-1792481249931199900/multitrack-results.json.
- Real mouse: detached clip moved, separate track gain set -12 dB in native dialog; final GUI split shows both pieces on A2, A3/A4 remain separate. Screenshot multitrack-final.jpg. This is GUI interaction, not physical speaker/latency acceptance.
- Targeted regressions: sequence_contract 5/5; native_layer_duration 9/9; native_layers_ui real preview/export/restart PASS (native-layers-1792481120810363000); legacy audio-lane test PASS (brand-photo-1792481170125224800). Failed earlier attempts retained; no broad media rerun.
- Limits: max32 added audio clips; current gain -60..0 dB, audio contained in video sequence duration, one audio stream per selected source. Physical speaker/A-V latency, new VFR detached nonzero-PTS cases, installed package, clean PC, macOS/Linux and full DPI/language matrix NOT TESTED. Existing broad demo gaps remain; no all-features-complete claim. No push/deploy/package. Report outside Git.

## 2026-10-20 10:38:28 Timeline clip volume line and borderless tools
- Continued 88da552. Replaced native simpledialog volume popup with inline themed slider, validated dB entry, Apply/Cancel. Audio clips have a directly draggable gain line; Shift uses 0.1 dB per pixel. Motion is draft only; release commits once through existing shared audio preparation and undo. Escape/focus cancellation restores original value. Existing -60..0 dB contract retained; no automation keyframes or new mixer.
- Removed permanent fills/borders from timeline icon controls and audio actions; active tools indicated by icon color. Keyboard focus outline and tooltips retained. Dark/light native screenshots checked. New helper strings translated in all11 existing locales; full native language/DPI matrix not repeated. Classic unchanged.
- Primary references: Adobe Premiere volume rubber-band documentation https://helpx.adobe.com/pdf/cs6/premiere_pro_reference.pdf and Blackmagic Fairlight https://documents.blackmagicdesign.com/UserManuals/DaVinci-Resolve-18-Fairlight-Audio-Post.pdf. Adopted direct clip-line interaction, not full feature parity.
- test_demo_gain_line.py PASS: drag -6->-36 dB, one undo, Escape cancellation, invalid NaN rejection, decimal comma -12 dB, transparent toolbar, real output/full decode and 440Hz amplitude0.031340 at -12dB, Tk errors[]. Evidence brand-photo-1792481781359668700/gain-line-results.json. Separate targeted fine adjustment/bounds PASS. First fixture failed because Tk rounds fractional canvas coordinates; switched gesture to integer13px (expected -30dB delta), not relaxed output thresholds. Failed evidence retained.
- Physical mouse on own GAIN LINE window: -12->-30.5 dB drag, single undo restores-12, inline editor and dark/light readability confirmed. No new external-window popup. Existing waveform/multitrack setup assertions passed in targeted fixture. No full media suite rerun.
- NOT TESTED: physical speaker latency/live audio gain while dragging (not implemented; apply on release), installed package, new full DPI/language matrix, macOS/Linux. A1 linked audio requires Sesi ayır for independent per-clip gain. No push/deploy/package. Report outside Git.

## 2026-10-20 Timeline linked clips and compact disclosures
- Added Ctrl multiselect, Link/Unlink, video/audio group moves with preserved offsets and undo/redo; audio gain remains independent. Link IDs serialize in queue plans. Existing gapless V1 requires adjacent video groups; linked trim/split/delete requires unlink first. No free multilayer video claim.
- Added native timeline file-drop target: video/photo appended, audio uses existing tracks; existing source/media reused. Callback tests include spaced/Unicode paths, directory rejection, busy rejection and repeat source. Physical Explorer-to-app gesture NOT TESTED.
- Replaced oversized disclosure boxes with transparent left-aligned chevrons; compact FPS control. UI/UX Pro Max guidance and native Computer Use used; no irrelevant game-engine skill installed.
- PASS final linked UI/model + real render: ../audit-evidence/brand-photo-1792483006808817400/linked-results.json. Earlier real mouse linked video/audio move screenshot: brand-photo-1792482823842518500/linked-move-native.jpg. Physical undo click hit file picker (coordinate issue), cancelled; do not count physical undo as PASS. Automated undo/redo passed.
- PASS drop/disclosure/video tests: brand-photo-1792482171103143200/drop-results.json. Contract 5/5 and native layer duration 9/9 passed. Initial pytest invocation failed because pytest not installed; existing unittest scripts used successfully without installation.
- Initial long UI attempts interrupted and traces preserved. Several old completed own test windows were closed gracefully; subsequent fresh run finished. Do not claim a proved DND root cause or performance benchmark.
- Classic/user state/media untouched. No packaging/push/deploy. New source-only checkpoint; screenshots/results/report outside Git. Native all-language/DPI matrix, physical Explorer drop and installed package acceptance remain NOT TESTED.

### Follow-up 2026-10-20 visible box removal
- Removed detached/silent source audio placeholder rectangles and the repeated “Ses ayrıldı” label. Real independent audio clips remain visible.
- Applied transparent, borderless resting style to every EditPanel secondary action, including photo/video add, inspector, reset, fit, clip actions and export. Hover and focused keyboard border retained. Does not alter Classic/global theme.
- First targeted assertion caught export scs_role=primary overriding transparency; fixed by using the local shared action helper. Final PASS brand-photo-1792483131436229300/linked-results.json, real output and no Tk errors. Native screenshot clean-controls-native.jpg confirms top action boxes removed. No package rebuild.

### 2026-10-20 panel seams and source card
- Scoped Modern Tk PanedWindow seams now follow workspace background in theme painter; 6px draggable sash preserved. Source button minimum width 1 plus 8px inset keeps all rounded corners visible. Preview heading has 12px left padding.
- Native dark screenshot panel-spacing.jpg and targeted link/render test PASS in brand-photo-1792483422911619800. Light/DPI/native resize gesture NOT TESTED this pass. Initial unsupported PanedWindow highlightthickness option rejected and removed before final successful run. Classic untouched.
