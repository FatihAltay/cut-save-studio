"""Native URL panel: audio-only sources, meaningless FPS menu and idle recovery button.

Regression for 2026-12-11. Real public HTTPS sources, isolated state/output dirs,
no personal media or accounts. Before the fix an audio-only link raised
StopIteration inside poll() and the panel stopped updating.
"""
import os, sys, time, faulthandler, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
out = ROOT / 'development/test-outputs/url-panel-cleanup-ui'; out.mkdir(parents=True, exist_ok=True)
os.environ.update(LOCALAPPDATA=str(out / 'local'), APPDATA=str(out / 'roaming'), SCS_DEV_STATE_DIR=str(out / 'state'))
faulthandler.dump_traceback_later(400, exit=True)
import development.run_dev as mod
from desktop_app import create_app
app = create_app(mod.studio)
errors = []; app.report_callback_exception = lambda t, v, tb: errors.append(repr(v))
panel = app.public_url_panel
AUDIO = 'http://soundcloud.com/ethmusic/lostin-powers-she-so-heavy'
VIDEO = 'https://raw.githubusercontent.com/mdn/shared-assets/main/videos/flower.mp4'

def wait_for(predicate, seconds=120):
    # A quit that fires during a transition's nested event loop (the tab switch runs
    # update() under a still picture) is lost; keep asking until mainloop() returned.
    deadline = time.monotonic() + seconds
    timer = [None]
    def stop():
        app.quit(); timer[0] = app.after(50, stop)
    def check():
        if predicate() or time.monotonic() > deadline: stop()
        else: timer[0] = app.after(250, check)
    timer[0] = app.after(250, check); app.mainloop()
    if timer[0] is not None:
        app.after_cancel(timer[0])

def visible(widget):
    return bool(widget.winfo_manager())

try:
    app.geometry('1300x880')
    app.after(300, lambda: app.sekme_degistir('indir'))
    wait_for(lambda: False, 1)
    assert not visible(panel.recover_button), 'recovery button shown with an empty journal'

    # Audio-only source: no crash, clear status, start enabled, cuts blocked.
    app.after(100, lambda: (panel.url.set(AUDIO), panel.resolve_now()))  # Resolve button
    wait_for(lambda: bool(panel.metadata) or bool(errors))
    assert not errors, errors
    assert panel.metadata and panel.audio_only, (panel.status.cget('text'), panel.metadata and panel.metadata.get('quality'))
    assert panel.start_button.cget('state') == 'normal'
    panel.switch_mode(True); assert not panel.cut_mode
    wait_for(lambda: False, 1)
    assert not visible(panel.options), 'video resolution box shown for audio-only source'
    assert [f for f, v in panel.outputs_ui.selected.items() if v.get()] == ['MP3']

    # Choose MP3 only, then download into an isolated folder.
    for fmt, var in panel.outputs_ui.selected.items(): var.set(fmt == 'MP3')
    if hasattr(panel.outputs_ui, 'cover_selected'): panel.outputs_ui.cover_selected.set(False)
    target = Path(tempfile.mkdtemp(prefix='panel-audio-', dir=out)); panel.folder = target
    panel.download()
    assert panel.asset_job is not None, panel.status.cget('text')
    wait_for(lambda: panel.asset_reported, 300)
    assert panel.asset_job.state == 'completed', (panel.asset_job.state, panel.asset_job.error)
    files = list(target.iterdir()); assert len(files) == 1 and files[0].suffix == '.mp3', files
    assert files[0].stat().st_size > 100_000
    print('AUDIO_ONLY_PASS', files[0].name, files[0].stat().st_size, flush=True)

    # Single-rate video: FPS menu hidden; a real choice shows it again.
    app.after(100, lambda: (panel.url.set(VIDEO), panel.resolve_now()))
    wait_for(lambda: bool(panel.metadata) and not panel.audio_only or bool(errors))
    assert not errors, errors
    assert not panel.audio_only
    wait_for(lambda: False, 1)
    assert visible(panel.options)
    order = panel.options.master.pack_slaves()
    assert order.index(panel.options) < order.index(panel.outputs_ui.frame), 'resolution box moved below outputs'
    assert [f for f, v in panel.outputs_ui.selected.items() if v.get()] == ['MP4'], 'automatic MP3 choice not undone'
    if not panel.metadata.get('_thumbnail'):
        assert str(panel.outputs_ui.cover_preview._label.cget('image')) == '', 'previous source cover still shown'
    from size_estimate import describe
    line = describe({'low': 1, 'high': 2, 'duration': 5.055, 'width': 960, 'height': 540, 'fps': 29.97002997002997,
                     'container': 'MP4', 'video_codec': 'H.264', 'audio_codec': 'AAC', 'video_kbps': 1750.7418,
                     'audio_kbps': 0, 'overhead': .02})
    assert '29.97 FPS' in line and '1751 + 0 kbps' in line and ('5.05 s' in line or '5.06 s' in line), line
    rates = next(r for r in panel.metadata['quality']['resolutions'] if panel.labels[r['value']] == panel.vars['res'].get())['fps']
    assert len(rates) <= 1, rates
    assert not visible(panel.option_cells[1]), 'FPS menu shown without a choice'
    assert panel.option_cells[0].grid_info().get('columnspan') == 2
    panel.fps_choice = True; panel.layout()
    assert visible(panel.option_cells[1]) and panel.option_cells[0].grid_info().get('columnspan') == 1
    print('FPS_HIDE_PASS', rates, flush=True)
    assert not errors, errors
    print('URL_PANEL_CLEANUP_UI_PASS', flush=True)
finally:
    try: panel.close()
    except Exception: pass
    app.destroy()
