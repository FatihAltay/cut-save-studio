"""Where the time goes between pasting a link and seeing its title (real Modern app).

    python development/hidden_desktop.py --timeout 300 -- python development/check_link_resolution_hidden.py OUT_DIR URL [URL...]

Records, per link: stage changes of the session, its timings, worker processes
started and the total until the title is shown. Writes OUT_DIR/result.json.
"""
import json, os, subprocess, sys, time, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_pixel_studio_hidden_helpers import pump  # noqa: E402

OUT = sys.argv[1]; URLS = sys.argv[2:]
os.makedirs(OUT, exist_ok=True)
result = {'links': []}
launches = []
_popen = subprocess.Popen.__init__


def logged(self, args, *a, **k):
    launches.append((round(time.monotonic(), 2), ' '.join(map(str, args))[-120:] if isinstance(args, (list, tuple)) else str(args)[-120:]))
    return _popen(self, args, *a, **k)


subprocess.Popen.__init__ = logged
try:
    t_app = time.monotonic()
    from desktop_app import create_app
    app = create_app(); app.geometry('1500x950+40+40')
    result['app_start_seconds'] = round(time.monotonic() - t_app, 2)
    pump(app, 3)
    panel = app.public_url_panel
    for url in URLS:
        launches.clear(); stages = []
        panel.url.set(''); pump(app, 1.0)
        t0 = time.monotonic(); panel.url.set(url); panel.resolve_now()  # pressed at once: worst case
        while time.monotonic() - t0 < 120 and not (panel.metadata and not panel.operation and panel.inspected == url):
            pump(app, 0.05)
            s = panel.session
            stage = (s.progress.get('stage') if s else None, str(panel.status.cget('text'))[:60])
            if not stages or stages[-1][1:] != stage:
                stages.append((round(time.monotonic() - t0, 2), *stage))
        result['links'].append({'url': url, 'seconds': round(time.monotonic() - t0, 2), 'stages': stages,
                                'timings': getattr(panel.session, 'timings', None),
                                'launches': [(round(t - t0, 2), c) for t, c in launches]})
    app.destroy()
except Exception:
    result['error'] = traceback.format_exc()
with open(os.path.join(OUT, 'result.json'), 'w', encoding='utf-8') as handle:
    json.dump(result, handle, ensure_ascii=False, indent=1, default=str)
