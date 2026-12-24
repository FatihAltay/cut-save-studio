"""Count visual glitches of every Modern transition; run through hidden_desktop.py.

    python development/hidden_desktop.py -- python development/check_transition_glitches_hidden.py OUT_DIR

Each transition is triggered the way a click triggers it (button.invoke / the
rail handlers) while development/glitch_frames.Recorder films the window from a
second thread every ~6 ms. Consecutive frames are merged into "states"; a clean
transition goes from the old state straight to the new one. Reported per
transition (OUT_DIR/result.json, contact sheets OUT_DIR/<name>.png):

  intermediate  states that are neither the old nor the final picture
                (half-built page, staged layout, colours repainted twice ...)
  blank         intermediate frames whose content area is one flat colour
  black         frames with a black area the old and new pictures do not have
  revisit       returns to an earlier, different state (flicker)
  shifted       intermediate states where already-drawn content moved
  glitch_ms     total time intermediate states were on screen
  settle_ms     time until the final picture appeared

The cat mascot is switched off: it is an independent animated overlay.
"""
import ctypes
import json
import os
import sys
import time
import traceback

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
import faulthandler
# Where a hanging run is stuck: every thread's stack once a minute.
_stacks = open(os.path.join(OUT, 'stacks.txt'), 'w', encoding='utf-8')
faulthandler.dump_traceback_later(60, repeat=True, file=_stacks)
ONLY = set(sys.argv[2].split(',')) if len(sys.argv) > 2 and sys.argv[2] else None
FULL = set(filter(None, os.environ.get('SCS_GLITCH_FULL', '').split(',')))
SCALE = 2          # analyse every 2nd pixel
DIFF = 40          # a pixel changed if one channel moved more than this
SAME = 0.0012      # frames are the same picture below this changed fraction


def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        # Never update(): with timers due again and again it does not return.
        if not app.tk.dooneevent(2):
            time.sleep(0.002)


def arrays(frames, cats=()):
    import numpy as np
    from PIL import ImageDraw
    from development.glitch_frames import to_image
    out = []
    # Filming the real screen, the moving cat would make every frame differ:
    # everywhere it was during this film is painted over in all frames.
    boxes = {cat for _, (cat, _) in cats if cat} if os.environ.get('SCS_GLITCH_SCREEN') else ()
    for t, shot in frames:
        image = to_image(shot)
        for x, y, w, h in boxes:
            ImageDraw.Draw(image).rectangle((x, y, x + w, y + h), fill='#406080')
        out.append((t, image, np.asarray(image, dtype=np.int16)[::SCALE, ::SCALE]))
    return out


def changed(a, b):
    import numpy as np
    if a.shape != b.shape:
        return 1.0
    return float((np.abs(a - b).max(axis=2) > DIFF).mean())


def flat_fraction(a, box):
    import numpy as np
    x0, y0 = box
    area = a[y0 // SCALE:, x0 // SCALE:]
    if area.size == 0:
        return 0.0
    flat = area.reshape(-1, 3)
    values, counts = np.unique(flat // 8, axis=0, return_counts=True)
    return float(counts.max() / len(flat))


def black_fraction(a):
    return float((a.max(axis=2) < 12).mean())


def crossfade(a, old, new):
    """True if `a` is old and new mixed (a designed fade), not a broken frame."""
    import numpy as np
    if a.shape != old.shape or a.shape != new.shape:
        return False
    d = (old - new).astype(np.float64)
    moving = np.abs(d).max(axis=2) > DIFF
    if moving.mean() < 0.01:
        return False
    x, y = d[moving].ravel(), (a - new)[moving].astype(np.float64).ravel()
    alpha = float((x * y).sum() / max(1.0, (x * x).sum()))
    if not 0.02 < alpha < 0.98:
        return False
    residual = np.abs(a.astype(np.float64) - (new + alpha * d))
    return float((residual.max(axis=2) > 24).mean()) < 0.003


def torn(a, initial, origin, max_shift=900):
    """Scrolling: is `a` the old page moved up by some dy (clean) or a mix (torn)?

    Returns the smallest share of content pixels that differ from the old
    page shifted by any dy (the newly revealed strip at the bottom and the
    scrollbar strip at the right are not compared).
    """
    import numpy as np
    x0, y0 = origin[0] // SCALE, origin[1] // SCALE
    old = initial[y0:, x0:-20]
    new = a[y0:, x0:-20]
    height = old.shape[0]
    best = 1.0
    for dy in range(0, min(max_shift // SCALE, height - 40)):
        part = np.abs(new[:height - dy] - old[dy:]).max(axis=2) > DIFF
        best = min(best, float(part.mean()))
        if best < 0.0005:
            break
    return best


def analyse(name, frames, trigger_at, content_origin, end_time, cats=()):
    data = arrays(frames, cats)
    before = [d for d in data if d[0] <= trigger_at]
    initial = (before[-1] if before else data[0])
    final = data[-1]
    states = [[initial]]
    for item in data:
        if item[0] <= trigger_at:
            continue
        if changed(item[2], states[-1][0][2]) > SAME:
            states.append([item])
        else:
            states[-1].append(item)
    flat_final = flat_fraction(final[2], content_origin)
    black_base = max(black_fraction(initial[2]), black_fraction(final[2]))
    report = {'frames': len(data), 'states': len(states), 'intermediate': 0, 'fade': 0, 'blank': 0, 'black': 0,
              'revisit': 0, 'shifted': 0, 'glitch_ms': 0, 'settle_ms': 0}
    seen = []
    shown = []
    timeline = []  # (start ms after the click, I/F/A = old/final/intermediate, ms on screen)
    every = []
    final_reached = None
    for index, state in enumerate(states):
        first = state[0]
        start = first[0]
        end = states[index + 1][0][0] if index + 1 < len(states) else end_time
        is_initial = changed(first[2], initial[2]) <= SAME
        is_final = changed(first[2], final[2]) <= SAME
        if is_final and final_reached is None and index > 0:
            final_reached = start
        if index > 0 and any(changed(first[2], s) <= SAME for s in seen[:-1]) and not is_final:
            report['revisit'] += 1
        seen.append(first[2])
        fading = not is_initial and not is_final and crossfade(first[2], initial[2], final[2])
        timeline.append((round((start - trigger_at) * 1000), 'F' if is_final else 'I' if is_initial else 'X' if fading else 'A',
                         round((end - start) * 1000)))
        every.append((f"{timeline[-1][1]} {timeline[-1][0]} ms ({timeline[-1][2]} ms)", first[1]))
        if black_fraction(first[2]) > black_base + 0.01:
            report['black'] += 1
        if index == 0 or is_initial or is_final:
            if index > 0 and is_initial and index + 1 < len(states):
                report['revisit'] += 1  # went back to the old picture
            continue
        if fading:
            report['fade'] += 1  # old picture fading over the finished new one
            continue
        if name.startswith('kaydir'):
            residual = torn(first[2], initial[2], content_origin)
            report.setdefault('scroll_residuals', []).append(round(residual, 4))
            if residual > 0.004:
                report['torn'] = report.get('torn', 0) + 1
                first[1].save(os.path.join(OUT, f'{name}_yirtik_{report["torn"]}.png'))
                initial[1].save(os.path.join(OUT, f'{name}_once.png'))
        report['intermediate'] += 1
        report['glitch_ms'] += round((end - start) * 1000)
        if flat_fraction(first[2], content_origin) > 0.97 and flat_final < 0.9:
            report['blank'] += 1
        shown.append((start, first[1]))
    report['settle_ms'] = round(((final_reached or trigger_at) - trigger_at) * 1000)
    report['timeline'] = timeline
    if name in FULL:  # every state at full size, for a closer look
        for index, state in enumerate(states):
            state[0][1].save(os.path.join(OUT, f'{name}_tam_{index:02d}.png'))
    sheet(name, initial[1], shown, final[1])
    sheet(name + '_durumlar', None, every, None)
    return report


def sheet(name, initial, shown, final):
    from PIL import Image, ImageDraw
    if initial is None:  # every state, labelled with its own caption
        pictures = [(label, image) for label, image in shown[:16]]
    else:
        pictures = [('önce', initial)] + [(f'ara {i + 1}', image) for i, (_, image) in enumerate(shown[:10])] + [('son', final)]
    if not pictures:
        return
    tw = 380
    th = int(pictures[0][1].height * tw / pictures[0][1].width)
    columns = 4
    rows = (len(pictures) + columns - 1) // columns
    canvas = Image.new('RGB', (tw * columns, (th + 22) * rows), '#808080')
    draw = ImageDraw.Draw(canvas)
    for i, (label, image) in enumerate(pictures):
        x, y = (i % columns) * tw, (i // columns) * (th + 22)
        canvas.paste(image.resize((tw - 4, th)), (x + 2, y + 20))
        draw.text((x + 6, y + 4), label, fill='white')
    canvas.save(os.path.join(OUT, name + '.png'))
    if final is None:
        return
    final.save(os.path.join(OUT, name + '_son.png'))
    if shown:
        shown[0][1].save(os.path.join(OUT, name + '_ilk_ara.png'))


result = {'transitions': {}}
# The filming thread must not hold the GIL for long: Tk's Python callbacks
# would queue behind it and every transition would look slower.
sys.setswitchinterval(0.0005)
try:
    import desktop_mascot
    if os.environ.get('SCS_GLITCH_NO_CAT'):
        desktop_mascot.SUPPORTED = False  # the cat is on by default, as for the user
    # Never the user's own preferences (a legacy file in the home folder
    # wins over APPDATA): this run toggles the theme and the settings drawer.
    import StudioPro
    os.makedirs(os.path.join(OUT, 'state'), exist_ok=True)
    StudioPro.SETTINGS_FILE = os.path.join(OUT, 'state', 'settings.json')
    StudioPro.HISTORY_FILE = os.path.join(OUT, 'state', 'history.json')
    from desktop_app import create_app
    from development.glitch_frames import Recorder, ScreenRecorder
    app = create_app()
    if os.environ.get('SCS_GLITCH_X'):
        pump(app, 4)  # shown first: the first show fits it to its own monitor
    app.geometry('1500x950+%d+40' % (40 + int(os.environ.get('SCS_GLITCH_X', '0'))))
    pump(app, 1)  # -topmost drops a position that is still pending
    if os.environ.get('SCS_GLITCH_SCREEN'):
        app.attributes('-topmost', True)
    if os.environ.get('SCS_GLITCH_ZOOMED'):
        pump(app, 8 if os.environ.get('SCS_GLITCH_X') else 1); app.state('zoomed')
    pump(app, float(os.environ.get('SCS_GLITCH_WAIT', '5')))
    hwnd = ctypes.windll.user32.GetAncestor(app.winfo_id(), 2)
    result['window'] = [app.winfo_rootx(), app.winfo_rooty(), app.winfo_width(), app.winfo_height(),
                        app._get_window_scaling()]
    print('window', result['window'], flush=True)
    if os.environ.get('SCS_GLITCH_EMULATE_SCREEN'):
        # The hidden desktop has no screen to grab (ImageGrab fails there and
        # the tab switch falls back to its in-window cover). On the user's
        # monitor an unobscured window grabs exactly its own pixels, so serve
        # ImageGrab.grab from the window: the measured path is the real one.
        from PIL import ImageGrab, Image
        from development.glitch_frames import copy_client

        def grab(bbox=None, **_):
            left, top, width, height, raw = copy_client(hwnd)
            image = Image.frombuffer('RGB', (width, height), raw, 'raw', 'BGRX', 0, 1).copy()
            if bbox:
                image = image.crop((bbox[0] - left, bbox[1] - top, bbox[2] - left, bbox[3] - top))
            return image
        ImageGrab.grab = grab
        result['emulated_screen_grab'] = True
    polish = app.ui_polish
    panel = polish.panel
    ws = app.design_workspace


    def content_origin():
        x, y, _, _ = polish.content_box()
        return (x, y)

    current = [None]
    # The picture window held over a transition is layered: its pixels
    # cannot be read back, but the app knows them. Hand them to the recorder.
    original_pixels = getattr(polish, 'window_pixels', None)
    original_snapshot = polish.snapshot
    shown_pixels = [None]

    def window_pixels(*args):
        image = original_pixels(*args)
        shown_pixels[0] = image
        top = getattr(polish, '_picture', None)  # reused: known before it is shown
        if top is not None and current[0] is not None:
            current[0].known[ctypes.windll.user32.GetAncestor(top.winfo_id(), 2)] = image
        return image

    def snapshot(*args, **kwargs):
        top = original_snapshot(*args, **kwargs)
        if top is not None and current[0] is not None and shown_pixels[0] is not None:
            root = ctypes.windll.user32.GetAncestor(top.winfo_id(), 2)
            current[0].known[root] = shown_pixels[0]
        return top
    native = polish.native_picture() if hasattr(polish, 'native_picture') else None
    if native is not None:
        original_paint = native.paint

        def paint(shot, alpha):
            if current[0] is not None:
                current[0].alphas[native.hwnd] = alpha
                current[0].known[native.hwnd] = shot
            return original_paint(shot, alpha)
        native.paint = paint
    if original_pixels is not None:  # older builds grabbed the screen instead
        polish.window_pixels = window_pixels
        polish.snapshot = snapshot

    def film(name, action, after=1.6, prepare=None):
        if ONLY and name not in ONLY:
            return
        if prepare is not None:
            prepare()
        pump(app, 0.4)
        recorder = ScreenRecorder(hwnd) if os.environ.get('SCS_GLITCH_SCREEN') else Recorder(hwnd)
        recorder_started[0] = 0.0
        current[0] = recorder
        recorder.start()
        pump(app, 0.12)
        started = time.perf_counter()
        action()
        handler_ms = (time.perf_counter() - started) * 1000
        pump(app, after)
        frames = recorder.stop()
        report = analyse(name, frames, started - recorder_started[0], content_origin(), recorder.last_time, recorder.cats)
        report["taken"] = recorder.taken
        report['handler_ms'] = round(handler_ms)
        report['settle_parts'] = getattr(polish, 'last_settle', None)
        polish.last_settle = None
        report['recorder_error'] = recorder.error
        report.update(cat_report(recorder.cats, started - recorder_started[0]))
        result['transitions'][name] = report
        print(name, report, flush=True)

    recorder_started = [None]

    def cat_report(cats, trigger):
        """How long the cat was hidden or covered by another window of the app."""
        before = [c for t, c in cats if t <= trigger]
        had_cat = bool(before) and before[-1][0] is not None
        hidden = covered = 0.0
        after = [(t, c) for t, c in cats if t > trigger]
        ends = [t for t, _ in after[1:]] + ([after[-1][0] + 0.006] if after else [])
        for (t, c), t2 in zip(after, ends):
            if had_cat and c[0] is None:
                hidden += t2 - t
            if c[1]:
                covered += t2 - t
        return {'cat_present': had_cat, 'cat_hidden_ms': round(hidden * 1000), 'cat_covered_ms': round(covered * 1000)}

    # Recorder keeps its own clock; remember the wall time it starts.
    original_run = Recorder._run

    def timed_run(self):
        recorder_started[0] = time.perf_counter()
        return original_run(self)
    Recorder._run = timed_run

    batch = lambda: getattr(app, '_batch_window', None)
    sites = getattr(app, 'sites_tab', None)
    pixel = getattr(app, 'pixel_studio', None)

    def source_card_link():
        # .invalid never resolves (no network); the card is fed below.
        panel.url.set('https://example.invalid/v')
        pump(app, 1.0)

    def source_card_show():
        panel.revealed = True; panel.metadata = {'title': 'Örnek video başlığı', 'duration': 125}
        panel.inspected = 'https://example.invalid/v'
        panel.show_card()

    def source_card_hide():
        panel.hide_card()

    def wheel_sites():
        # Three notches over the Supported sites grid, as fast as a hand turns it.
        target = sites.panel
        for _ in range(3):
            target.event_generate('<MouseWheel>', delta=-120, x=20, y=20, when='now')
            app.update(); time.sleep(0.03)

    def pick(menu, value):
        menu.set(value)
        menu._command(value)

    import localization
    label = localization.LANGUAGES

    def language(code):
        return lambda: app.language_menu.callback(label[code])

    def size(geometry):
        return lambda: app.geometry(geometry)

    def zoom(state):
        return lambda: app.state(state)

    from customtkinter.windows.widgets.scaling.scaling_tracker import ScalingTracker
    real_dpi = ScalingTracker.get_window_dpi_scaling

    def dpi(factor):
        # Moving the window to a monitor with another scaling: CTk notices the
        # new DPI in its periodic check and rescales every widget.
        def move():
            if factor is None:
                ScalingTracker.get_window_dpi_scaling = real_dpi
            else:
                ScalingTracker.get_window_dpi_scaling = classmethod(lambda cls, window: factor)
        return move

    photo = os.path.join(OUT, 'ornek.png')
    from PIL import Image as _Image, ImageDraw as _Draw
    sample = _Image.new('RGB', (1280, 720), '#3a6ea5')
    _Draw.Draw(sample).ellipse((440, 160, 840, 560), fill='#f2c14e')
    sample.save(photo)

    def wheel_download():
        body = panel.body
        for _ in range(2):
            body.event_generate('<MouseWheel>', delta=-120, x=20, y=20, when='now')
            app.update(); time.sleep(0.03)

    steps = [
        ('ayarlar_ac', lambda: app.btn_settings.invoke()),
        ('ayarlar_kapat', lambda: app.btn_settings.invoke()),
        ('sekme_indir_donustur', lambda: app.btn_nav_convert.invoke()),
        ('gelismis_ac', lambda: ws.advanced_button.invoke()),
        ('gelismis_kapat', lambda: ws.advanced_button.invoke()),
        ('toplu_kuyruk_ac', lambda: app.batch_convert_button.invoke()),
        ('toplu_kuyruk_kapat', lambda: batch().close()),
        ('kategori_gorsel', lambda: pick(app.combo_c_kategori, 'Görsel Formatı Değiştir')),
        ('kategori_ses', lambda: pick(app.combo_c_kategori, 'Ses Dönüştür')),
        ('kategori_video', lambda: pick(app.combo_c_kategori, 'Video Dönüştür')),
        ('sekme_donustur_piksel', lambda: pixel.open_tab()),
        ('sekme_piksel_siteler', lambda: sites.open_tab()),
        ('kaydir_siteler_3_tik', wheel_sites),
        ('sekme_siteler_indir', lambda: app.btn_nav_indir.invoke()),
        ('mod_kesitler', lambda: panel.tab_buttons[1].invoke()),
        ('mod_tamami', lambda: panel.tab_buttons[0].invoke()),
        ('format_ekle', lambda: polish.chips['MOV'].invoke()),
        ('format_cikar', lambda: polish.chips['MOV'].invoke()),
        ('arsiv_ac', lambda: app.library_toggle.invoke()),
        ('arsiv_kapat', lambda: app.library_toggle.invoke()),
        ('ek_cikti_ac', lambda: panel.outputs_ui.vertical_box.toggle()),
        ('ek_cikti_kapat', lambda: panel.outputs_ui.vertical_box.toggle()),
        ('kaynak_karti_ac', source_card_show),
        ('kaynak_karti_kapat', source_card_hide),
        ('tema_acik', lambda: app.theme_switch.toggle()),
        ('ayarlar_ac_acik', lambda: app.btn_settings.invoke()),
        ('ayarlar_kapat_acik', lambda: app.btn_settings.invoke()),
        ('sekme_indir_donustur_acik', lambda: app.btn_nav_convert.invoke()),
        ('sekme_donustur_indir_acik', lambda: app.btn_nav_indir.invoke()),
        ('tema_koyu', lambda: app.theme_switch.toggle()),
        ('dil_ingilizce', language('en')),
        ('dil_turkce', language('tr')),
        ('kaydir_indir_2_tik', wheel_download),
        ('pencere_kucult_boyut', size('1180x780+40+40')),
        ('pencere_buyut_boyut', size('1500x950+40+40')),
        ('pencere_tam_ekran', zoom('zoomed')),
        ('pencere_normal', zoom('normal')),
        ('dpi_125', dpi(1.25)),
        ('dpi_100', dpi(None)),
        ('sekme_indir_donustur_2', lambda: app.btn_nav_convert.invoke()),
        ('dosya_onizleme', lambda: app.conversion_sources([photo])),
        ('sekme_donustur_indir_2', lambda: app.btn_nav_indir.invoke()),
    ]
    prepare = {'kaynak_karti_ac': source_card_link}
    for name, action in steps:
        try:
            film(name, action, after=2.2 if name.startswith(('tema', 'dil', 'dpi', 'dosya')) else 1.6, prepare=prepare.get(name))
        except Exception:
            result['transitions'][name] = {'error': traceback.format_exc()}
    result['warm_error'] = getattr(polish, 'last_warm_error', None)
    app.destroy()
except Exception:
    result['error'] = traceback.format_exc()
totals = {}
for report in result['transitions'].values():
    for key in ('intermediate', 'fade', 'blank', 'black', 'revisit', 'glitch_ms', 'cat_hidden_ms', 'cat_covered_ms'):
        totals[key] = totals.get(key, 0) + report.get(key, 0)
result['totals'] = totals
with open(os.path.join(OUT, 'result.json'), 'w', encoding='utf-8') as handle:
    json.dump(result, handle, ensure_ascii=False, indent=1)
