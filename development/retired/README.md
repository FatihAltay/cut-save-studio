# Retired tests

These tests exercise features that were removed on purpose, so they can no longer pass.
They are kept unchanged for history; nothing runs them.

| Tests | Removed feature | Removed in |
|---|---|---|
| test_demo_audio_lanes, test_demo_brand_photo, test_demo_clip_links, test_demo_gain_line, test_demo_multitrack, test_demo_preview_resume, test_demo_timeline_drop, test_demo_timeline_edges, test_native_layers_ui, test_native_rough_ui, test_native_workflow_ui | The desktop editor tab (`app.panel_edit` is `None`; see development/test_editor_removal_desktop.py) | 0.3.0 editor removal |
| test_demo_pairwise, test_demo_rehearsal | The web service (`web/server.py`) | 56d3146 (free open-source desktop edition) |

Moved here on 19 Dec 2026; each one failed the same way on beta.10, beta.11 and beta.12.
