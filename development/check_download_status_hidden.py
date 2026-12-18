"""Download tab in the real Modern app: link resolution time, AV1 4K status line,
conversion status line. Run through hidden_desktop.py (real network).

    python development/hidden_desktop.py --timeout 900 -- python development/check_download_status_hidden.py OUT_DIR URL

Writes OUT_DIR/result.json (status texts with timestamps) and screenshots.
"""
import json, os, sys, time, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_pixel_studio_hidden_helpers import grab, pump  # noqa: E402

OUT, URL = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
result = {'url': URL}


def watch(app, panel, name, seconds, stop=None, shot_at=None):
    """Sample the status text every 0.5 s while the operation runs."""
    seen = []; start = time.monotonic(); shot = False
    while time.monotonic() - start < seconds and panel.operation:
        pump(app, 0.5)
        text = str(panel.status.cget('text'))
        if not seen or seen[-1][1] != text:
            seen.append((round(time.monotonic() - start, 1), text))
        if shot_at and not shot and shot_at(text):
            grab(app, OUT, name + '.png'); shot = True
        if stop and stop(text):
            break
    result[name] = seen
    return seen


try:
    from desktop_app import create_app
    from pathlib import Path
    app = create_app(); app.geometry('1500x950+40+40'); pump(app, 3)
    panel = app.public_url_panel
    panel.folder = Path(OUT) / 'out'; panel.folder.mkdir(exist_ok=True)
    t0 = time.monotonic()
    panel.url.set(URL); panel.resolve_now()  # Resolve button
    while time.monotonic() - t0 < 90 and not (panel.metadata and not panel.operation):
        pump(app, 0.1)
    result['link_to_title_seconds'] = round(time.monotonic() - t0, 2)
    result['title'] = str(panel.status.cget('text'))
    grab(app, OUT, '01_baslik.png')
    four_k = panel.labels.get(2160)
    panel.vars['res'].set(four_k); panel.change('res'); pump(app, 0.5)
    for f, v in panel.outputs_ui.selected.items():
        v.set(f == 'MP4')
    panel.outputs_ui.layout(); pump(app, 0.3)
    t1 = time.monotonic(); panel.download()
    watch(app, panel, '02_av1_indirme', 300, shot_at=lambda t: 'AV1 indiriliyor' in t and 'kaldı' in t and '(%' in t)
    result['av1_export_seconds'] = round(time.monotonic() - t1, 1)
    result['av1_final_status'] = str(panel.status.cget('text'))
    result['av1_files'] = sorted(p.name for p in panel.folder.iterdir())
    grab(app, OUT, '03_av1_bitti.png')
    converting = lambda t: 'Dönüştürme yapılıyor' in t and 'kaldı' in t

    def conversion(name):
        t = time.monotonic(); panel.download()
        watch(app, panel, name, 600, stop=lambda s: converting(s) and time.monotonic() - t > 8, shot_at=converting)
        watch(app, panel, name + '_devam', 10)          # more samples of percent and time left
        panel.cancel(); pump(app, 5)
        result[name + '_iptal'] = str(panel.status.cget('text'))

    # B: the MP4 output's video codec set to H.264 (not AV1): the AV1 download is converted.
    panel.outputs_ui.controls['MP4'][0].set('H.264'); pump(app, 0.3)
    result['b_snapshot'] = panel.outputs_ui.snapshot()
    conversion('04_h264_secildi')
    # C: codec on Auto, but this computer cannot play AV1: converted to H.264 as well.
    panel.outputs_ui.controls['MP4'][0].set(panel.outputs_ui.controls['MP4'][0].cget('values')[0]); pump(app, 0.3)
    import web.download_api as api
    api.av1_playable = lambda: False
    result['c_snapshot'] = panel.outputs_ui.snapshot()
    conversion('05_av1_oynatilamaz')
    app.destroy()
except Exception:
    result['error'] = traceback.format_exc()
with open(os.path.join(OUT, 'result.json'), 'w', encoding='utf-8') as handle:
    json.dump(result, handle, ensure_ascii=False, indent=1, default=str)
