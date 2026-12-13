# Desktop download scroll stability

Confirmed a running CutSaveStudio native window and the supplied screenshot's download-output controls. The isolated real Tk application reproduced spontaneous scroll changes without user input. Workspace.refresh_source calls WorkspaceColors.apply every 450ms. Reconfiguring CTk scroll hosts with unchanged colors causes a transient shorter scroll region; Tk clamps the viewport and does not restore the original offset when geometry recovers.

The fix applies scroll-host, parent-frame, canvas and scrollbar colors only when changed, using the existing color adapter. No design, quotas, media processing or user state changes.

Validation: development/test_desktop_scroll_stability.py runs the canonical desktop UI with isolated temporary settings and an off-screen mapped window. Eight scenarios passed at 1100x720 and 1000x600: background callbacks, format deselect/select, codec selection, explicit color refresh. No Tk callback errors. The same regression with the baseline color module fails (observed offset 816px -> 216px); the earlier probe also showed content height 1386 -> 922 -> 1386 and viewport .4502 -> .3463. git diff --check passed.

The user's running EXE was not changed or closed. No download/export was started. This validates running source UI, not a newly frozen EXE. The available test Python lacks PyInstaller; a Windows candidate build and frozen acceptance remain before installation/publication. No merge, deployment or installation performed.
