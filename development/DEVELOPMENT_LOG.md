# Development log

## 2026-10-19 22:39:24 Europe/Istanbul
Scope: continue existing demo audit, checkpoint d6a716d; no reset/deploy/package.
Problem: Word COM settings changed before ownership verification; error source
text falsely matched attachment marker. Fix: reject existing Word, bind verified
new process to private job, exact emitted marker check. Files: document_convert.py,
document_convert.ps1. Test: .venv\\Scripts\\python.exe development\\test_demo_word_ownership.py PASS;
normal PDF conversion PASS; 18 real conversions revalidated PASS with preserved first failures.
Regression command: .venv\\Scripts\\python.exe development\\demo_audit_runner.py conversion_validation photo_target quota_diagnostic_client — 3 PASS.
Evidence and honest limits: DEMO_AUDIT_2026-10-19.md continuation. Runner logs are
now timestamped. New native helper isolates data and uses a closed test service.
Browser real output photo 993013 B, video 262160 B, cuts 48 frames / 2.000 s.
WARNING: approximate video target -12.61%; photo numeric estimate absent;
Arabic helper fallback; installed beta.11 / external services / other OS NOT TESTED.
Commit: this entry is included in the subsequent scoped audit checkpoint.

## 2026-10-19 22:46:44 Europe/Istanbul
User steering: same-position brand/slogan on every Modern tab; drag still duration.
Files: desktop_app.py, modern_brand_header.py, edit_panel.py, sequence_timeline.py.
One root header and row-separated workspace; existing feature headings retained.
Still resize uses existing bounded preparation only on release, exact frame model,
one undo entry and async completion guarded by unchanged clip snapshot.
Tests: test_demo_brand_photo, test_demo_brand_layout PASS; native_rough_ui,
sequence_contract PASS. Physical mouse on new change NOT TESTED. Classic unchanged.
Checkpoint: subsequent scoped commit includes this entry. No deployment/package.

## 2026-10-20 08:27:19 Timeline mouse acceptance
Problem: audio layer had numeric-only timing; overlapping playhead stole clip OUT drag; repeated source Configure rebuilt fonts/dimensions and could stall UI.
Changes: sequence_timeline.py, edit_panel.py, native_layers.py, native_layer_media.py; preserve engine/PTS/Classic. Tests: development/test_demo_timeline_edges.py PASS (144-frame final decode), header layout PASS, native layer/rough edit and portable/cancel regressions. See DEMO_AUDIT_2026-10-19.md for evidence and honest NOT TESTED scope. Checkpoint recorded in Git and delivery report.

2026-10-20 08:57:31 | edit_panel.py, sequence_playback.py, sequence_timeline.py: selected-position preview resume fix and neutral Kurgu controls. Real mouse reproduction/retest; real libVLC resume PASS; decoded A/V transitions PASS; rough/sequence regression 2/2 PASS. Physical audio listening NOT TESTED. Details/evidence DEMO_AUDIT_2026-10-19.md. Checkpoint follows.
