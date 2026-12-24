import ui_theme as brand
from localization import Message, RawText
from download_preferences import cookie_options
from text_action import TextActionButton
from ui_theme import TIMELINE_TRACK, TIMELINE_ACCENT, TIMELINE_LINE_WIDTH, primary_style, NAV_ACTIVE
from reorder_visual import mark_drag, insertion_line, confirm_drop
from audio_processing import ses_filtresi_olustur, audio_snapshot
import os
import sys
import re
import glob
import json
import time
import subprocess
from platform_compat import CREATE_NO_WINDOW, hidden_startupinfo, preference_file, user_directory
from process_guard import adopt
import media_failure
import threading
import queue
import math
import uuid
from datetime import datetime
from collections import deque
import tkinter as tk
from tkinter import ttk
from localized_dialogs import filedialog, messagebox
import localized_widgets as ctk
from settings_store import read_settings, save_settings
import localization
# curl (yt-dlp's curl_cffi) cannot open a CA path with non-ASCII characters; fix it before yt-dlp loads.
from ca_bundle import ensure_ascii_ca
ensure_ascii_ca()
from PIL import Image
from history_store import update_history
from history_presenter import details_text

try:
    import pyperclip
    CLIPBOARD_AVAILABLE = True
except ImportError:
    CLIPBOARD_AVAILABLE = False

ctk.set_appearance_mode("Dark")

HISTORY_FILE = str(preference_file('history.json', '.universal_downloader_history.json'))
SETTINGS_FILE = str(preference_file('settings.json', '.mediastudiopro_settings.json'))

class DonusturmeIptal(Exception):
    pass

def dosya_adi_temizle(isim):
    return re.sub(r'[\\/*?:"<>|,]', '', isim).strip()

def sikistirma_ayarini_dogrula(kategori, format_adi, bitrate):
    if kategori != 'Video Dönüştür':
        return
    from conversion_formats import VIDEO_TARGETS
    quality_targets = ('MOV (QuickTime)', 'MP4 (Evrensel)', 'MKV', 'WebM', *(n for n, v in VIDEO_TARGETS.items() if '-crf' in v[3]))
    if format_adi not in quality_targets:
        raise ValueError('Bu video formatı için kalite/bitrate sıkıştırması uygulanmıyor. Sıkıştırmayı kapatın veya MP4, MOV, MKV ya da WebM seçin.')
    if str(bitrate).strip() and (not str(bitrate).isdigit() or int(bitrate) <= 0):
        raise ValueError('Video bitrate pozitif tam sayı olmalı; CRF varsayılanı için alanı boş bırakın.')

def ffmpeg_yolunu_getir():
    from runtime_paths import media_engine
    return media_engine('ffmpeg')

def ffprobe_yolunu_getir():
    from runtime_paths import media_engine
    return media_engine('ffprobe')

def gizli_subprocess_calistir(cmd, debug_label=""):
    if cmd and cmd[0] == 'ffmpeg':
        cmd[0] = ffmpeg_yolunu_getir()
    elif cmd and cmd[0] == 'ffprobe':
        cmd[0] = ffprobe_yolunu_getir()

    startupinfo = hidden_startupinfo()

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        startupinfo=startupinfo,
        creationflags=CREATE_NO_WINDOW,
        universal_newlines=True,
        encoding='utf-8',
        errors='ignore'
    )
    adopt(proc)
    stdout, stderr = proc.communicate()
    log_dir = str(user_directory('logs'))
    os.makedirs(log_dir, exist_ok=True)
    log_path = os.path.join(log_dir, datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:8] + ".json")
    with open(log_path, "w", encoding="utf-8") as log:
        json.dump({"label": debug_label, "command": cmd, "exit_code": proc.returncode, "stderr": stderr}, log, ensure_ascii=False, indent=2)
    if proc.returncode != 0:
        friendly = media_failure.user_message(media_failure.classify(stderr), log_path)
        raise RuntimeError(localization.tr(friendly or Message('FFmpeg/FFprobe başarısız (kod {0}). Günlük: {1}\n{2}', proc.returncode, log_path, stderr[-1500:])))
    return proc, stderr

def medya_ciktisini_dogrula(yol, beklenen_sure=None):
    cmd = [ffprobe_yolunu_getir(), '-v', 'error', '-show_streams', '-show_format', '-of', 'json', yol]
    data = json.loads(subprocess.check_output(cmd, encoding='utf-8', errors='replace', creationflags=CREATE_NO_WINDOW))
    streams = data.get('streams', [])
    if not streams:
        raise RuntimeError('Çıktıda medya akışı bulunamadı.')
    if beklenen_sure is not None:
        if not {'audio', 'video'} <= {v.get('codec_type') for v in streams}:
            raise RuntimeError('Kesit çıktısında ses veya görüntü akışı eksik.')
        duration = float(data['format']['duration'])
        if abs(duration-beklenen_sure) > max(0.15, len(streams)*0.04):
            raise RuntimeError(localization.tr(Message('Çıktı süresi uyuşmuyor: {0} / {1} saniye.', format(duration, '.3f'), format(beklenen_sure, '.3f'))))
    return data

def donusturme_decodunu_dogrula(yol, log_path, cancel_event=None, register_process=None, copied=False):
    """Decode every audio/video stream before converter success; remain cancellable.

    copied: both streams were stream-copied (no encoder ran), so the output holds
    the source's own packets. Only the new container is read back (every packet,
    no decoding), like desktop downloads since beta.8: 10 minutes of 1080p take
    under a second instead of ~15 s. This does not look inside the packets, so
    damage already present in the source's frames is carried over unreported;
    encoded outputs are still decoded in full.
    """
    if cancel_event and cancel_event.is_set():
        raise DonusturmeIptal()
    cmd = [ffmpeg_yolunu_getir(), '-v', 'error', '-xerror', '-i', yol,
           '-map', '0:v?', '-map', '0:a?', *(['-c', 'copy'] if copied else []), '-f', 'null', '-']
    process = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                               creationflags=CREATE_NO_WINDOW)
    adopt(process)
    if register_process:
        register_process(process)
    if cancel_event and cancel_event.is_set() and process.poll() is None:
        process.terminate()
    _, stderr = process.communicate()
    stderr = stderr.decode('utf-8', errors='replace')
    cancelled = bool(cancel_event and cancel_event.is_set())
    with open(log_path, 'w', encoding='utf-8') as log:
        json.dump({'stage':'packet_read' if copied else 'full_decode', 'command':cmd, 'exit':process.returncode,
                   'stderr':stderr, 'cancel_requested':cancelled}, log, ensure_ascii=False, indent=2)
    if cancelled:
        raise DonusturmeIptal()
    if process.returncode != 0:
        friendly = media_failure.user_message(media_failure.classify(stderr), log_path)
        raise RuntimeError(localization.tr(friendly or Message('FFmpeg/FFprobe başarısız (kod {0}). Günlük: {1}\n{2}',
                                                   process.returncode, log_path, stderr[-1500:])))


def ses_etiketi(ayar):
    if ayar.get("audio_mode") == "gain":
        return f"{float(ayar.get('gain_db', 0)):+.1f} dB gain" + ('; Limiter' if ayar.get('limiter') else '')
    return f"{ayar.get('lufs', '-14')} LUFS; TP {ayar.get('db', '-1.5')} dBTP"

def wav_codec_sec(kaynak, force_float=False):
    if force_float: return 'pcm_f32le'
    data = json.loads(subprocess.check_output([ffprobe_yolunu_getir(), '-v', 'error', '-select_streams', 'a:0', '-show_streams', '-of', 'json', kaynak], creationflags=CREATE_NO_WINDOW, encoding='utf-8'))
    if not data.get('streams'): raise ValueError('Kaynakta ses akışı yok.')
    stream = data['streams'][0]
    codec = stream.get('codec_name', '')
    if codec in ('pcm_f32le','pcm_f64le','pcm_s16le','pcm_s24le','pcm_s32le'): return codec
    bits = int(stream.get('bits_per_raw_sample') or stream.get('bits_per_sample') or 0)
    return 'pcm_s16le' if bits and bits <= 16 else 'pcm_s24le'

def gain_clipping_olc(kaynak, baslangic, bitis, gain):
    """Measure the requested gain in floating point, without a hidden limiter."""
    cmd = ['ffmpeg', '-nostdin', '-ss', str(baslangic), '-t', str(bitis-baslangic),
           '-i', kaynak, '-vn', '-af', f'volume={gain}dB:precision=double,astats=metadata=0:reset=0',
           '-c:a', 'pcm_f32le', '-f', 'null', '-']
    _, err = gizli_subprocess_calistir(cmd, 'Gain clipping analizi')
    peaks = re.findall(r'Peak level dB:\s*([-+0-9.inf]+)', err)
    if not peaks:
        raise RuntimeError('Clipping analizi peak değeri üretmedi.')
    peak = max(float(p) for p in peaks)
    return peak

def ses_istatistikleri(kaynak, baslangic, sure):
    # Bound the input AND filter before analysis: output -t alone lets analyzers
    # inspect samples belonging to the next cut.
    cmd = ['ffmpeg', '-nostdin', '-ss', str(baslangic), '-t', str(sure), '-i', kaynak,
           '-vn', '-af', f'atrim=duration={sure},aformat=sample_rates=48000:channel_layouts=stereo,astats=metadata=0:reset=0,ebur128=peak=true',
           '-c:a', 'pcm_f32le', '-f', 'null', '-']
    _, err = gizli_subprocess_calistir(cmd, 'Kaynak/çıktı ses ölçümü')
    overall = err.rsplit('Overall', 1)[-1]
    def value(label):
        found = re.search(label + r':\s*([-+0-9.inf]+)', overall)
        if not found:
            raise RuntimeError(localization.tr(Message('Ses ölçümü eksik: {0}', label)))
        return float(found.group(1))
    rms, peak = value('RMS level dB'), value('Peak level dB')
    true_peaks = re.findall(r'Peak:\s*([-+0-9.inf]+) dBFS', err)
    return {'rms_dbfs': rms, 'peak_dbfs': peak, 'crest_factor_db': peak-rms,
            'true_peak_dbfs': float(true_peaks[-1]) if true_peaks else None}

def gain_sonucunu_dogrula(kaynak, cikti, cuts):
    measurements, warnings = [], []
    offset = 0.0
    for index, cut in enumerate(cuts):
        duration = cut['en'] - cut['st']
        if cut.get('audio_mode') == 'gain':
            source = ses_istatistikleri(kaynak, cut['st'], duration)
            output = ses_istatistikleri(cikti, offset, duration)
            requested = float(cut.get('gain_db', 0))
            measured = output['rms_dbfs'] - source['rms_dbfs']
            fidelity = not math.isfinite(measured) or abs(measured-requested) <= 0.35
            row = {'cut': index+1, 'requested_gain_db': requested,
                   'measured_rms_gain_db': measured if math.isfinite(measured) else None,
                   'source': source, 'output': output, 'gain_fidelity': 'PASS' if fidelity else 'FAIL'}
            measurements.append(row)
            if cut.get('limiter'):
                row['limiter'] = True
                row['gain_fidelity'] = 'LIMITED' if not fidelity else 'PASS'
                warnings.append(localization.tr(Message('Kesit {0}: Limiter açık. İstenen gain {1} dB; gerçek RMS artışı {2} dB; peak {3} dBFS; true peak {4} dBTP; crest factor {5} dB. Sabit RMS artışı veya mutlak true-peak garantisi verilmez.', index + 1, format(requested, '+.2f'), format(measured, '+.2f'), format(output['peak_dbfs'], '.2f'), output['true_peak_dbfs'], format(output['crest_factor_db'], '.2f'))))
            elif not fidelity:
                warnings.append(localization.tr(Message('Kesit {0}: istenen {1} dB; çıktı RMS kazancı {2} dB. AAC yüksek seviyelerde kazancı değiştirebilir. Gain filtresi değiştirilmedi; çıktı hedefi karşılamıyor.', index + 1, format(requested, '+.2f'), format(measured, '+.2f'))))
            if output['peak_dbfs'] >= 0:
                warnings.append(localization.tr(Message('Kesit {0}: çıktı peak {1} dBFS; dijital clipping riski.', index + 1, format(output['peak_dbfs'], '+.2f'))))
        offset += duration
    def finite_json(value):
        if isinstance(value, dict): return {k: finite_json(v) for k, v in value.items()}
        if isinstance(value, list): return [finite_json(v) for v in value]
        if isinstance(value, float) and not math.isfinite(value): return None
        return value
    with open(cikti + '.audio-analysis.json', 'w', encoding='utf-8') as report:
        json.dump(finite_json({'cuts': measurements, 'warnings': warnings}), report, ensure_ascii=False, indent=2, allow_nan=False)
    return warnings

def saniyeyi_zamana_cevir(saniye):
    if saniye is None or saniye < 0:
        return "00:00:00"
    s = int(saniye)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"

def dogal_sure_formati(saniye):
    if saniye is None or saniye <= 0:
        return Message('{0} sn', 0)
    s = int(saniye)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    parcalar = []
    if h > 0:
        parcalar.append(Message('{0} sa', h))
    if m > 0:
        parcalar.append(Message('{0} dk', m))
    if s > 0 or not parcalar:
        parcalar.append(Message('{0} sn', s))
    return Message(' '.join('{'+str(i)+'}' for i in range(len(parcalar))), *parcalar)

def dosya_boyutu_getir(yol):
    try:
        boyut = os.path.getsize(yol)
        if boyut >= 1024**3:
            return f"{boyut / (1024**3):.2f} GB"
        return f"{boyut / (1024**2):.1f} MB"
    except:
        return "Bilinmiyor"

from timeline import CinematicSaberTimeline
from download_quality import RESOLUTIONS, video_selector, height_cap

class PureSaberFader(tk.Canvas):
    def __init__(self, parent, min_val=-30.0, max_val=-5.0, current_val=-14.0, on_change=None, **kwargs):
        super().__init__(parent, bg=brand.SURFACE, highlightthickness=0, width=32, height=120, **kwargs)
        self.min_val = min_val
        self.max_val = max_val
        self.current_val = current_val
        self.on_change = on_change
        self.hover = False
        self.dragging = False
        self.enabled = True
        self.anim = 0.0
        self.anim_running = False

        self.bind("<Configure>", lambda e: self.ciz())
        self.bind("<Motion>", self.on_motion)
        self.bind("<Leave>", self.on_leave)
        self.bind("<Button-1>", self.on_press)
        self.bind("<B1-Motion>", self.on_drag)
        self.bind("<ButtonRelease-1>", self.on_release)

    def set_val(self, val):
        self.current_val = max(self.min_val, min(self.max_val, val))
        self.ciz()

    def get_y(self):
        h = self.winfo_height() - 24
        oran = (self.current_val - self.min_val) / (self.max_val - self.min_val)
        return (self.winfo_height() - 12) - int(oran * h)

    def trigger_animation(self):
        if not self.anim_running:
            self.anim_running = True
            self.animate_step()

    def animate_step(self):
        target = 1.0 if (self.hover or self.dragging) else 0.0
        adim = 0.15
        
        if abs(target - self.anim) > adim:
            self.anim += adim if target > self.anim else -adim
            self.ciz()
            self.after(16, self.animate_step)
        else:
            self.anim = target
            self.ciz()
            self.anim_running = False

    def ciz(self):
        self.delete("all")
        w = self.winfo_width()
        h = self.winfo_height()
        if h <= 30: return
        cx = w // 2
        y = self.get_y()

        self.create_line(cx, 12, cx, h - 12, fill=brand.BACKGROUND, width=4, capstyle=tk.ROUND)
        self.create_line(cx, h - 12, cx, y, fill=brand.BRAND_ORANGE if self.enabled else brand.TEXT_SECONDARY, width=2, capstyle=tk.ROUND)
        if self.anim > 0.01:
            r2 = 12 * self.anim
            r1 = 7 * self.anim
            self.create_oval(cx - r2, y - r2, cx + r2, y + r2, fill=brand.SURFACE, outline="")
            self.create_oval(cx - r1, y - r1, cx + r1, y + r1, fill=brand.BRAND_ORANGE, outline="")
        self.create_oval(cx - 4, y - 4, cx + 4, y + 4, fill=brand.TEXT_PRIMARY if self.enabled else brand.TEXT_SECONDARY, outline=brand.ORANGE_HOVER if self.enabled else brand.TEXT_SECONDARY, width=1)

    def on_motion(self, e):
        y = self.get_y()
        prev = self.hover
        self.hover = (abs(e.y - y) <= 12)
        if prev != self.hover and not self.dragging: self.trigger_animation()

    def on_leave(self, e):
        if not self.dragging:
            self.hover = False
            self.trigger_animation()

    def on_press(self, e):
        if not self.enabled: return
        self.dragging = True
        self.trigger_animation()
        self.on_drag(e)

    def on_drag(self, e):
        if not self.enabled or not self.dragging: return
        h = self.winfo_height() - 24
        y = max(12, min(self.winfo_height() - 12, e.y))
        oran = ((self.winfo_height() - 12) - y) / h
        self.current_val = round(self.min_val + oran * (self.max_val - self.min_val), 1)
        self.ciz()
        if self.on_change: self.on_change(self.current_val)

    def on_release(self, e):
        self.dragging = False
        self.on_motion(e)
        self.trigger_animation()

class CompressionSwitch(ctk.CTkSwitch):
    """Native CTk transparency and keyboard support with the legacy switch API."""
    def __init__(self,parent,on_toggle):
        super().__init__(parent,text='',width=42,height=26,switch_width=38,switch_height=20,
                         border_width=0,fg_color=brand.SEPARATION,progress_color=brand.BRAND_BLUE,
                         button_color=brand.TEXT_PRIMARY,button_hover_color=brand.TEXT_PRIMARY,
                         command=lambda:on_toggle(self.is_on))
    @property
    def is_on(self):return bool(self.get())
    def set_state(self,state,animate=False):
        self.select() if state else self.deselect()
        if self._command:self._command()

class ModernToggleSwitch(tk.Canvas):
    def __init__(self, parent, width=44, height=24, on_toggle=None, **kwargs):
        super().__init__(parent, width=width, height=height, bg=brand.SURFACE, highlightthickness=0, **kwargs)
        self.width = width
        self.height = height
        self.on_toggle = on_toggle
        self.is_on = False
        self.pos_val = 3.0
        self.color_val = 0.0
        self.anim_id = None
        self.bind("<Button-1>", self.toggle)
        self.ciz()

    def set_state(self, state: bool, animate=False):
        self.is_on = state
        target_pos = (self.width - (self.height - 3) - 0.5) if self.is_on else 3.5
        target_col = 1.0 if self.is_on else 0.0
        if not animate:
            self.pos_val = target_pos
            self.color_val = target_col
            self.ciz()
        else:
            self.start_animation(target_pos, target_col)

    def toggle(self, event=None):
        self.is_on = not self.is_on
        target_pos = (self.width - (self.height - 3) - 0.5) if self.is_on else 3.5
        target_col = 1.0 if self.is_on else 0.0
        self.start_animation(target_pos, target_col)
        if self.on_toggle: self.on_toggle(self.is_on)

    def start_animation(self, target_pos, target_col):
        if self.anim_id: self.after_cancel(self.anim_id)
        self.anim_hedef_pos = target_pos
        self.anim_hedef_col = target_col
        self.animate_frame()

    def animate_frame(self):
        adim = 4.0 
        if abs(self.anim_hedef_pos - self.pos_val) > adim:
            self.pos_val += adim if self.anim_hedef_pos > self.pos_val else -adim
            self.color_val += 0.15 if self.anim_hedef_col > self.color_val else -0.15
            self.ciz()
            self.anim_id = self.after(16, self.animate_frame)
        else:
            self.pos_val = self.anim_hedef_pos
            self.color_val = self.anim_hedef_col
            self.ciz()
            self.anim_id = None

    def hex_blend(self, hex1, hex2, t):
        h1 = hex1.lstrip('#'); h2 = hex2.lstrip('#')
        r1, g1, b1 = int(h1[0:2], 16), int(h1[2:4], 16), int(h1[4:6], 16)
        r2, g2, b2 = int(h2[0:2], 16), int(h2[2:4], 16), int(h2[4:6], 16)
        return f"#{int(r1 + (r2 - r1) * t):02x}{int(g1 + (g2 - g1) * t):02x}{int(b1 + (b2 - b1) * t):02x}"

    def ciz(self):
        self.delete("all")
        r = self.height // 2
        current_bg = self.hex_blend(brand.SEPARATION, brand.BRAND_ORANGE, self.color_val)
        self.create_arc(0, 0, self.height, self.height, start=90, extent=180, fill=current_bg, outline="")
        self.create_arc(self.width - self.height, 0, self.width, self.height, start=270, extent=180, fill=current_bg, outline="")
        self.create_rectangle(r, 0, self.width - r, self.height, fill=current_bg, outline="")
        pad = 3; diam = self.height - (pad * 2); y_pos = (self.height - diam) / 2 - 0.5
        self.create_oval(self.pos_val, y_pos, self.pos_val + diam, y_pos + diam, fill=brand.TEXT_PRIMARY, outline="")

class MultiTaskCard(ctk.CTkFrame):
    def __init__(self, parent, task_id, params, on_delete, on_toggle_pause=None):
        super().__init__(parent, fg_color=brand.SURFACE, corner_radius=6, border_width=0)
        self.task_id = task_id
        self.params = params
        self.on_delete = on_delete
        self.on_toggle_pause = on_toggle_pause
        self.is_paused = False
        self.pack(fill="x", pady=2, padx=2)

        top_frame = ctk.CTkFrame(self, fg_color="transparent")
        top_frame.pack(fill="x", padx=10, pady=(4, 2))

        cut_info = Message(' [{0} Kesit]', len(params['cuts'])) if params.get('cuts') else ''
        cal_coz = params.get('kalite_etiket', params['cozunurluk'].split(' ')[0])
        
        cuts = params.get('cuts', [])
        norm_cuts = [c for c in cuts if c.get("norm")]
        if len(norm_cuts) > 1:
            norm_info = " [Kesit Ses Ayarları]"
        elif len(norm_cuts) == 1:
            norm_info = f" [{ses_etiketi(norm_cuts[0])}]"
        elif params.get('apply_norm'):
            norm_info = f" [{ses_etiketi(params)}]"
        else:
            norm_info = ""

        lbl_info = Message('{0} | {1} [{2}]{3}{4}', Message(params['tur']), params['v_secim'].split(' ')[0], cal_coz, cut_info, Message(norm_info))
        if params['tur'] == 'Sadece Fotoğraf':lbl_info = Message('Sadece Fotoğraf')

        self.lbl_baslik = ctk.CTkLabel(top_frame, text=lbl_info, font=ctk.CTkFont(size=11, weight="bold"), text_color=brand.TEXT_PRIMARY)
        self.lbl_baslik.pack(side="left")

        btn_box = ctk.CTkFrame(top_frame, fg_color="transparent")
        btn_box.pack(side="right")

        self.btn_pause = ctk.CTkButton(btn_box, text="⏸", width=22, height=20, fg_color="transparent", text_color=brand.BRAND_BLUE, hover_color=brand.SURFACE, font=ctk.CTkFont(size=12), command=self.toggle_duraklat)
        self.btn_pause.pack(side="left", padx=(0, 2))

        self.btn_sil = ctk.CTkButton(btn_box, text="✕", width=22, height=20, fg_color="transparent", text_color=brand.DANGER_RED, hover_color=brand.SURFACE, font=ctk.CTkFont(size=11, weight="bold"), command=lambda: self.on_delete(self.task_id))
        self.btn_sil.pack(side="left")

        self.prog_bar = ctk.CTkProgressBar(self, height=3, corner_radius=2, fg_color=brand.SEPARATION, progress_color=brand.BRAND_BLUE)
        self.prog_bar.set(0)
        self.prog_bar.pack(fill="x", padx=10, pady=3)

        bottom_frame = ctk.CTkFrame(self, fg_color="transparent")
        bottom_frame.pack(fill="x", padx=10, pady=(0, 4))
        self.lbl_durum = ctk.CTkLabel(bottom_frame, text="Kuyrukta", font=ctk.CTkFont(size=10), text_color=brand.TEXT_SECONDARY)
        self.lbl_durum.pack(side="left")
        self.lbl_metrik = ctk.CTkLabel(bottom_frame, text="%0 | -- | --", font=ctk.CTkFont(size=10), text_color=brand.BRAND_BLUE)
        self.lbl_metrik.pack(side="right")

    def toggle_duraklat(self):
        self.is_paused = not self.is_paused
        if self.is_paused:
            self.btn_pause.configure(text="▶", text_color=brand.BRAND_BLUE)
            self.lbl_durum.configure(text="Duraklatıldı", text_color=brand.BRAND_ORANGE)
        else:
            self.btn_pause.configure(text="⏸", text_color=brand.BRAND_BLUE)
            self.lbl_durum.configure(text="Devam ediyor...", text_color=brand.TEXT_SECONDARY)
        if self.on_toggle_pause:
            self.on_toggle_pause(self.task_id, self.is_paused)

    def guncelle(self, yuzde, durum, hiz="--", eta="--", indirilen="--", toplam="--"):
        self.prog_bar.set(yuzde)
        if not self.is_paused:
            self.lbl_durum.configure(text=durum, text_color=brand.TEXT_SECONDARY)
        self.lbl_metrik.configure(text=Message('%{0} | {1} | Kalan: {2} | {3}/{4}', int(yuzde*100), hiz, eta, indirilen, toplam))

    def tamamlandi(self, durum_metni="Tamamlandı", basarili=True):
        self.btn_sil.configure(state="disabled")
        self.btn_pause.pack_forget()
        renk = brand.REORDER_GREEN if basarili else brand.DANGER_RED
        self.prog_bar.configure(progress_color=renk)
        self.prog_bar.set(1.0 if basarili else 0)
        self.lbl_durum.configure(text=durum_metni, text_color=renk)

class ModernDownloaderStudio(ctk.CTk):
    def destroy(self):
        # Closing is already confirmed here; hide before widgets are torn down one by one.
        from window_reveal import hide_for_close
        hide_for_close(self)
        if hasattr(self,'theme_transition'):self.theme_transition.close()
        if getattr(self, 'panel_edit', None) is not None:
            self.panel_edit.shutdown()
        from frame_extract import shutdown_sources
        shutdown_sources()
        # Cancel interpreter-owned callbacks before Tk widgets unregister commands.
        for callback in self.tk.call('after', 'info'):
            # Each owning widget will unregister its own Tcl command during destroy.
            self.tk.call('after', 'cancel', callback)
        super().destroy()

    def __init__(self):
        # DPI change (300 % monitor): keep widget order/alignment when CTk re-lays out.
        from ctk_scaling_replay import install as install_scaling_replay
        install_scaling_replay()
        super().__init__()
        # Invisible until construction/layout settles (startup overlap glitch).
        from window_reveal import hide
        hide(self)
        localization.enable_modern_languages()
        from window_lifecycle import close_when_idle
        self.protocol('WM_DELETE_WINDOW', lambda: close_when_idle(self))

        self.title(RawText(brand.PRODUCT_NAME))
        self.geometry("1300x880")
        self.minsize(1050, 720)
        # 300 % monitor next to 100 % ones: keep the window on one monitor.
        from window_monitor_fit import install as install_monitor_fit
        install_monitor_fit(self)
        self.resizable(True, True)
        self.configure(fg_color=brand.BACKGROUND)

        from window_brand_icon import apply_window_icon, install_toplevel_icon
        apply_window_icon(self)
        install_toplevel_icon()

        varsayilan_desktop = os.path.join(os.path.expanduser("~"), "Desktop")
        kayitli_ayarlar = self.ayarlari_oku()
        self.settings_path = SETTINGS_FILE
        from edit_shortcuts import Assignments
        self.edit_shortcuts=Assignments(self.settings_path)
        localization.set_language(kayitli_ayarlar.get('language', 'tr'))
        self.cookie_enabled = kayitli_ayarlar.get('cookie_enabled', bool(kayitli_ayarlar.get('cookie_dosyasi')))
        self.hedef_klasor = kayitli_ayarlar.get("indir_klasor", varsayilan_desktop)
        if not os.path.exists(self.hedef_klasor):
            self.hedef_klasor = varsayilan_desktop

        self.c_hedef_klasor = kayitli_ayarlar.get("conv_klasor", varsayilan_desktop)
        if not os.path.exists(self.c_hedef_klasor):
            self.c_hedef_klasor = varsayilan_desktop

        self.cookie_dosyasi = kayitli_ayarlar.get("cookie_dosyasi", "")
        self.arsiv_sekme_yuksekligi = kayitli_ayarlar.get("arsiv_sekme_yuksekligi", 110)

        self.secili_donusturulecek_dosya = ""
        self.secili_ogeler = {}
        self.kuyruk_kartlari = {}
        self.task_controls = {}
        self.task_sayaci = 0
        self.mevcut_video_suresi = 600
        self.mevcut_video_toplam_bayt = 0
        self.secili_kesitler = []
        self.duzenlenen_kesit_idx = None
        self.son_panodaki_link = ""
        self.norm_panel_acik = False

        self._suruklenen_idx = None
        self._hedef_drop_idx = None
        self._kart_widget_listesi = []
        self._drop_line_widget = None

        self.grid_columnconfigure(0, weight=0, minsize=54)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # SOL İKON BARI
        self.nav_frame = ctk.CTkFrame(self, fg_color=brand.BACKGROUND, corner_radius=0)
        self.nav_frame.grid(row=0, column=0, sticky="nsew")

        self.f_nav_indir = ctk.CTkFrame(self.nav_frame, fg_color="transparent", width=54, height=46)
        self.f_nav_indir.pack(fill="x", pady=(24, 6))
        self.ind_indicator = ctk.CTkFrame(self.f_nav_indir, width=3, height=24, fg_color=brand.BRAND_BLUE, corner_radius=2)
        self.ind_indicator.place(x=0, y=11)
        self.btn_nav_indir = ctk.CTkButton(self.f_nav_indir, text="⤓", width=48, height=44, corner_radius=0, font=ctk.CTkFont(size=20, weight="bold"), fg_color="transparent", text_color=brand.TEXT_PRIMARY, hover_color=brand.SURFACE, command=lambda: self.sekme_degistir("indir"))
        self.btn_nav_indir.pack(side="right")

        self.f_nav_conv = ctk.CTkFrame(self.nav_frame, fg_color="transparent", width=54, height=46)
        self.f_nav_conv.pack(fill="x", pady=4)
        self.conv_indicator = ctk.CTkFrame(self.f_nav_conv, width=3, height=24, fg_color="transparent", corner_radius=2)
        self.conv_indicator.place(x=0, y=11)
        self.btn_nav_convert = ctk.CTkButton(self.f_nav_conv, text="⇄", width=48, height=44, corner_radius=0, font=ctk.CTkFont(size=20, weight="bold"), fg_color="transparent", text_color=brand.TEXT_SECONDARY, hover_color=brand.SURFACE, command=lambda: self.sekme_degistir("convert"))
        self.btn_nav_convert.pack(side="right")

        self.panel_edit = None
        self.f_nav_edit = ctk.CTkFrame(self.nav_frame, fg_color="transparent", width=54, height=46)
        # Retired editor rail retained unmounted for theme compatibility.
        self.edit_indicator = ctk.CTkFrame(self.f_nav_edit, width=3, height=24, fg_color="transparent", corner_radius=2)
        self.edit_indicator.place(x=0, y=11)
        self.btn_nav_edit = ctk.CTkButton(self.f_nav_edit, text="✂", width=48, height=44, corner_radius=0, font=ctk.CTkFont(family="Segoe UI Symbol", size=20, weight="normal"), fg_color="transparent", text_color=brand.TEXT_SECONDARY, hover_color=brand.SURFACE, command=lambda: self.sekme_degistir("edit"))
        self.btn_nav_edit.configure(state="disabled")

        self.btn_settings = ctk.CTkButton(self.nav_frame, text='⚙', width=48, height=44, corner_radius=0, fg_color='transparent', hover_color=brand.SURFACE, text_color=brand.TEXT_SECONDARY, command=self.toggle_settings)
        self.btn_settings.pack(side='bottom', pady=(4, 12))
        from language_picker import LanguagePicker
        self.language_menu = LanguagePicker(self.nav_frame, command=self.change_language)
        self.language_menu.set(localization.LANGUAGES[localization.language])
        self.language_menu.pack(side='bottom', padx=3, pady=4)
        self.theme_area=ctk.CTkFrame(self.nav_frame,fg_color='transparent')
        self.theme_area.pack(side='bottom',padx=2,pady=4)
        self.theme_caption=ctk.CTkLabel(self.theme_area,text='Koyu',height=16,font=ctk.CTkFont(size=9))
        self.theme_caption.pack()
        from vertical_theme_switch import VerticalThemeSwitch
        self.theme_switch=VerticalThemeSwitch(self.theme_area,command=self.change_theme)
        self.theme_switch.pack()
        if kayitli_ayarlar.get('theme')=='light':
            self.theme_switch.select()
        self.settings_drawer = None

        # SÜRÜKLENEBİLİR BÖLME
        style = ttk.Style()
        style.theme_use('default')
        style.configure("TPanedwindow", background=brand.BACKGROUND)

        self.paned = tk.PanedWindow(self, orient=tk.HORIZONTAL, bg=brand.BACKGROUND, bd=0, sashwidth=5, sashrelief=tk.FLAT)
        self.paned.grid(row=0, column=1, sticky="nsew")

        self.orta_kapsayici = ctk.CTkFrame(self.paned, fg_color=brand.BACKGROUND, corner_radius=0)
        self.paned.add(self.orta_kapsayici, minsize=420, width=540)

        self.sag_frame = ctk.CTkFrame(self.paned, fg_color=brand.BACKGROUND, corner_radius=0)
        self.paned.add(self.sag_frame, minsize=400)

        # --- 3.A: İNDİRME PANELİ ---
        self.panel_indir = ctk.CTkScrollableFrame(self.orta_kapsayici, fg_color="transparent", corner_radius=0)
        self.panel_indir.pack(fill="both", expand=True)

        self.label_baslik = ctk.CTkLabel(self.panel_indir, text=RawText(brand.PRODUCT_NAME), font=ctk.CTkFont(size=22, weight="bold"), text_color=brand.TEXT_PRIMARY)
        self.label_baslik.pack(pady=(18, 1), anchor="w", padx=20)

        self.label_altbaslik = ctk.brand_subtitle(self.panel_indir)
        self.label_altbaslik.pack(pady=(0, 12), anchor="w", padx=20)

        ctk.CTkLabel(self.panel_indir, text="MEDYA BAĞLANTISI (URL)", sentence_case=True, font=ctk.CTkFont(size=12), text_color=brand.TEXT_SECONDARY).pack(anchor="w", padx=20, pady=(2, 2))
        self.entry_url = ctk.CTkEntry(self.panel_indir, height=36, corner_radius=6, border_width=1, border_color=brand.SEPARATION, fg_color=brand.SURFACE, text_color=brand.TEXT_PRIMARY, placeholder_text="Video veya Playlist linkini buraya yapıştırın...")
        self.entry_url.pack(fill="x", padx=20, pady=(0, 6))
        self.entry_url.bind("<KeyRelease>", self.url_degisti_algila)

        self.frame_timeline_box = ctk.CTkFrame(self.panel_indir, fg_color=brand.SURFACE, corner_radius=6)
        self.frame_timeline_box.pack(fill="x", padx=20, pady=(4, 8))

        ctk.CTkLabel(self.frame_timeline_box, text="ZAMAN DAMGALI KESME (IN / OUT TIMELINE)", font=ctk.CTkFont(size=10, weight="bold"), text_color=brand.BRAND_ORANGE).pack(anchor="w", padx=12, pady=(6, 1))

        self.timeline = CinematicSaberTimeline(self.frame_timeline_box, total_duration=600, on_change=self.timeline_hareket_etti)
        self.timeline.pack(fill="x", padx=6, pady=0)

        self.f_tl_times = ctk.CTkFrame(self.frame_timeline_box, fg_color="transparent")
        self.f_tl_times.pack(fill="x", padx=12, pady=(0, 4))

        self.entry_in_time = ctk.CTkEntry(self.f_tl_times, width=75, height=22, font=ctk.CTkFont(size=10, weight="bold"), border_width=0, fg_color="transparent", text_color=brand.TEXT_PRIMARY)
        self.entry_in_time.pack(side="left")
        self.entry_in_time.insert(0, "00:00:00")
        self.entry_in_time.bind("<KeyRelease>", self.manuel_in_degisti)

        self.entry_out_time = ctk.CTkEntry(self.f_tl_times, width=75, height=22, font=ctk.CTkFont(size=10, weight="bold"), border_width=0, fg_color="transparent", text_color=brand.TEXT_PRIMARY)
        self.entry_out_time.pack(side="right")
        self.entry_out_time.insert(0, "00:10:00")
        self.entry_out_time.bind("<KeyRelease>", self.manuel_out_degisti)

        self.f_tl_actions = ctk.CTkFrame(self.frame_timeline_box, fg_color="transparent")
        self.f_tl_actions.pack(fill="x", padx=12, pady=(0, 6))

        self.btn_cut_ekle = ctk.CTkButton(self.f_tl_actions, text="+ Kesiti Ekle", height=26, corner_radius=4, border_width=0, fg_color=brand.SURFACE, hover_color=brand.SEPARATION, text_color=brand.ORANGE_HOVER, font=ctk.CTkFont(size=10, weight="bold"), command=self.kesiti_ekle_listeye)
        self.btn_cut_ekle.pack(side="left")

        self.lbl_cut_sayisi = ctk.CTkLabel(self.f_tl_actions, text="Tamamı Seçili", font=ctk.CTkFont(size=10), text_color=brand.TEXT_SECONDARY)
        self.lbl_cut_sayisi.pack(side="left", padx=8)

        self.btn_cut_sifirla = ctk.CTkButton(self.f_tl_actions, text="Tümünü Sıfırla", width=84, height=26, corner_radius=4, border_width=0, fg_color=brand.SURFACE, hover_color=brand.SEPARATION, text_color=brand.TEXT_SECONDARY, font=ctk.CTkFont(size=10), command=self.kesitleri_sifirla)
        self.btn_cut_sifirla.pack(side="right")

        self.f_kesitler_container = ctk.CTkFrame(self.frame_timeline_box, fg_color="transparent")

        # AKORDEON SES NORMALİZASYONU
        self.frame_norm_wrap = ctk.CTkFrame(self.panel_indir, fg_color=brand.SURFACE, corner_radius=6)
        self.frame_norm_wrap.pack(fill="x", padx=20, pady=(2, 8))

        self.btn_toggle_norm = ctk.CTkButton(self.frame_norm_wrap, text="▸  Ses Kazancı ve Ayrı LUFS Normalizasyonu", anchor="w", height=30, fg_color="transparent", hover_color=brand.SURFACE, text_color=brand.TEXT_PRIMARY, font=ctk.CTkFont(size=11, weight="bold"), command=self.toggle_norm_paneli)
        self.btn_toggle_norm.pack(fill="x", padx=8, pady=3)

        self.f_norm_body = ctk.CTkFrame(self.frame_norm_wrap, fg_color="transparent")
        self.f_norm_controls = ctk.CTkFrame(self.f_norm_body, fg_color="transparent")
        self.f_norm_controls.pack(fill="both", expand=True, padx=8,pady=6)
        self.norm_advanced = ctk.CTkFrame(self.f_norm_controls,fg_color='transparent')
        self.norm_adjustment = ctk.CTkFrame(self.f_norm_controls,fg_color="transparent")
        self.fader = PureSaberFader(self.norm_adjustment,min_val=-30.0,max_val=12.0,current_val=0.0,on_change=self.fader_hareket_etti)
        self.fader.pack(side='left',padx=(0,12),pady=6)
        self.norm_advanced_fields=ctk.CTkFrame(self.norm_advanced,fg_color='transparent')
        self.norm_advanced_fields.pack(side='left',fill='both',expand=True)

        self.f_norm_switch_row = ctk.CTkFrame(self.f_norm_controls, fg_color="transparent")
        self.f_norm_switch_row.pack(anchor="w", pady=(0, 6))

        self.norm_switch = ModernToggleSwitch(self.f_norm_switch_row, width=40, height=22, on_toggle=self.on_norm_switch_toggle)
        self.norm_switch.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(self.f_norm_switch_row, text="Ses Normalizasyonu", font=ctk.CTkFont(size=11, weight="bold"), text_color=brand.TEXT_PRIMARY).pack(side="left")
        self.audio_method = ctk.CTkOptionMenu(self.f_norm_controls, values=['LUFS', 'Gain dB'], width=110, height=24, command=lambda _: self.on_norm_switch_toggle(self.norm_switch.is_on))
        self.audio_method.pack(anchor='w', pady=(0, 4))
        self.norm_adjustment.pack(fill='x',pady=2)
        self.norm_value = ctk.CTkLabel(self.norm_adjustment,text='',anchor='w',text_color=TIMELINE_ACCENT,font=ctk.CTkFont(size=16,weight='bold'))
        self.norm_value.pack(side='left',padx=8)

        self.source_integrated_lufs = None
        from source_loudness import SourceAnalysis
        self.source_analysis = SourceAnalysis(ffmpeg_yolunu_getir(), os.path.join(os.path.dirname(SETTINGS_FILE), 'source-analysis-logs'))
        self.source_analysis_state = 'idle'
        self.source_analysis_name = ''
        source_row = ctk.CTkFrame(self.norm_advanced_fields, fg_color='transparent')
        source_row.pack(fill='x', pady=2)
        self.source_lufs_label = ctk.CTkLabel(source_row, text=Message('Kaynak: {0}', '—'), font=ctk.CTkFont(size=10), wraplength=265, justify='left')
        self.source_lufs_label.pack(side='left')
        self.bind('<Destroy>', lambda e: self.source_analysis.cancel() if e.widget is self else None, add='+')
        self.after(100, self.source_analysis_poll)

        self.f_dual_units = ctk.CTkFrame(self.norm_advanced_fields, fg_color="transparent")
        self.f_dual_units.pack(fill="x", pady=2)

        ctk.CTkLabel(self.f_dual_units, text="LUFS:", font=ctk.CTkFont(size=10, weight="bold"), text_color=brand.TEXT_SECONDARY).pack(side="left")
        self.entry_lufs = ctk.CTkEntry(self.f_dual_units, width=54, height=26, border_width=1, border_color=brand.SEPARATION, fg_color=brand.SURFACE)
        self.entry_lufs.insert(0, "-14.0")
        self.entry_lufs.pack(side="left", padx=(4, 10))
        self.entry_lufs.bind("<KeyRelease>", self.on_lufs_entry_change)
        self.entry_lufs.bind("<Return>", lambda e: self.focus_set())

        ctk.CTkLabel(self.f_dual_units, text="Gain dB:", font=ctk.CTkFont(size=10, weight="bold"), text_color=brand.TEXT_SECONDARY).pack(side="left")
        self.computed_gain = ctk.CTkLabel(self.f_dual_units, text='—', width=54, font=ctk.CTkFont(size=11))
        self.computed_gain.pack(side='left', padx=4)
        self.manual_gain_row = ctk.CTkFrame(self.norm_advanced_fields, fg_color='transparent')
        self.manual_gain_row.pack(fill='x', pady=2)
        ctk.CTkLabel(self.manual_gain_row, text='Manuel gain dB', font=ctk.CTkFont(size=10)).pack(side='left')
        self.entry_db = ctk.CTkEntry(self.manual_gain_row, width=54, height=26, border_width=1, border_color=brand.SEPARATION, fg_color=brand.SURFACE)
        self.entry_db.insert(0, "0.0")
        self.entry_db.pack(side="left", padx=4)
        self.entry_db.bind("<KeyRelease>", self.on_db_entry_change)
        self.entry_db.bind("<Return>", lambda e: self.focus_set())

        f_tp = ctk.CTkFrame(self.norm_advanced_fields, fg_color="transparent")
        f_tp.pack(fill="x", pady=2)
        ctk.CTkLabel(f_tp, text="LUFS True Peak dBTP:", font=ctk.CTkFont(size=10)).pack(side="left")
        self.entry_tp = ctk.CTkEntry(f_tp, width=54, height=26,border_width=1,border_color=brand.SEPARATION,fg_color=brand.SURFACE)
        self.entry_tp.insert(0, "-1.5")
        self.entry_tp.pack(side="left", padx=4)
        self.limiter_check = ctk.CTkCheckBox(self.f_norm_controls, text='Clipping koruması', font=ctk.CTkFont(size=11))
        self.limiter_check.pack(anchor='w', pady=5)
        self.audio_hint = ctk.CTkLabel(self.norm_advanced_fields, text='Kaynak analiz edildiğinde hesaplanır', font=ctk.CTkFont(size=9), text_color=brand.TEXT_SECONDARY, justify='left')
        self.audio_hint.pack(anchor='w', pady=(4, 0))
        ctk.CTkLabel(self.norm_advanced_fields,text='Limiter: kodlama öncesi −1 dBFS. Kayıplı kodlama sonrası peak değişebilir.',wraplength=350,justify='left',font=ctk.CTkFont(size=10)).pack(anchor='w')
        self.norm_advanced_check=ctk.CTkCheckBox(self.f_norm_controls,text='Gelişmiş',command=self.toggle_norm_advanced)
        self.norm_advanced_check.pack(anchor='w',pady=(3,0))
        self.on_norm_switch_toggle(False)

        self.media_type_label = ctk.CTkLabel(self.panel_indir, text="Medya türü", font=ctk.CTkFont(size=12, weight="normal"), text_color=brand.TEXT_SECONDARY)
        self.media_type_label.pack(anchor="w", padx=20, pady=(2, 2))
        self.combo_tur = ctk.CTkComboBox(self.panel_indir, height=32, corner_radius=6, values=["Video (Görüntü + Ses)", "Sadece Fotoğraf", "Sadece Ses (Müzik / Podcast)"], state="readonly", command=self.download_media_changed)
        self.combo_tur.set("Video (Görüntü + Ses)")
        self.combo_tur.pack(fill="x", padx=20, pady=(0, 6))

        self.download_resolution_label = ctk.CTkLabel(self.panel_indir, text="Çözünürlük", font=ctk.CTkFont(size=12, weight="normal"), text_color=brand.TEXT_SECONDARY)
        self.download_resolution_label.pack(anchor="w", padx=20, pady=(2, 2))
        self.combo_coz = ctk.CTkComboBox(self.panel_indir, height=32, corner_radius=6, values=RESOLUTIONS, state="readonly")
        self.combo_coz.set("Orijinal Tepe Kalite [★ En İyi]")
        self.combo_coz.pack(fill="x", padx=20, pady=(0, 6))
        self.download_resolution_help = ctk.CTkLabel(self.panel_indir, text="Çözünürlük üst sınırdır; yoksa daha düşük kalite seçilir. Uygun kaynak yoksa işlem durur.", wraplength=360, justify="left", font=ctk.CTkFont(size=9), text_color=brand.TEXT_SECONDARY)
        self.download_resolution_help.pack(fill="x", padx=20, pady=(0, 6))

        self.fmt_row = ctk.CTkFrame(self.panel_indir, fg_color="transparent")
        self.fmt_row.pack(fill="x", padx=20, pady=(0, 6))

        self.v_wrap = ctk.CTkFrame(self.fmt_row, fg_color="transparent")
        self.v_wrap.pack(side="left", fill="x", expand=True, padx=(0, 4))
        ctk.CTkLabel(self.v_wrap, text="Video biçimi", font=ctk.CTkFont(size=12, weight="normal"), text_color=brand.TEXT_SECONDARY).pack(anchor="w")
        self.combo_vfmt = ctk.CTkComboBox(self.v_wrap, height=32, corner_radius=6, values=["MOV", "MP4", "MKV (Kayıpsız Remux)", "WebM", "MOV (Float PCM)"], state="readonly")
        self.combo_vfmt.set("MP4")
        self.combo_vfmt.pack(fill="x", pady=1)

        self.a_wrap = ctk.CTkFrame(self.fmt_row, fg_color="transparent")
        self.a_wrap.pack(side="right", fill="x", expand=True, padx=(4, 0))
        ctk.CTkLabel(self.a_wrap, text="Ses biçimi", font=ctk.CTkFont(size=12, weight="normal"), text_color=brand.TEXT_SECONDARY).pack(anchor="w")
        self.combo_afmt = ctk.CTkComboBox(self.a_wrap, height=32, corner_radius=6, values=["MP3 (320k)", "WAV (Kayıpsız)", "FLAC (Master)", "AAC"], state="readonly")
        self.combo_afmt.set("MP3 (320k)")
        self.combo_afmt.pack(fill="x", pady=1)

        # Klasör ve Çerez (Cookie) Alanı
        from download_codecs import DownloadCodecOptions
        self.download_codecs=DownloadCodecOptions(self.panel_indir)
        self.download_codecs.on_change=lambda:self.combo_vfmt.configure(state='disabled' if self.download_codecs.mode.get()!='Orijinali Koru' else 'readonly')
        self.download_codecs.pack(fill='x',padx=20,pady=4)
        self.frame_klasor = ctk.CTkFrame(self.panel_indir, fg_color=brand.SURFACE, corner_radius=6)
        self.frame_klasor.pack(fill="x", padx=20, pady=(2, 4))
        TextActionButton(self.frame_klasor, text="Klasör", width=64, height=28, command=self.klasor_sec).pack(side="left", padx=5, pady=5)
        self.label_klasor = ctk.CTkLabel(self.frame_klasor, text=self.kisalt(self.hedef_klasor, 32), text_color=brand.TEXT_SECONDARY, font=ctk.CTkFont(size=11), anchor="w")
        self.label_klasor.pack(side="left", fill="x", expand=True)

        self.frame_cookie = ctk.CTkFrame(self.panel_indir, fg_color=brand.SURFACE, corner_radius=6)
        # Cookie configuration is exposed in the settings drawer only.
        ctk.CTkButton(self.frame_cookie, text="Çerez Bağla", width=84, height=24, fg_color=brand.SURFACE, hover_color=brand.SEPARATION, text_color=brand.BRAND_ORANGE, font=ctk.CTkFont(size=10, weight="bold"), command=self.cookie_dosyasi_sec).pack(side="left", padx=5, pady=5)
        cookie_text = os.path.basename(self.cookie_dosyasi) if self.cookie_dosyasi else "Oturum Çerezi (cookies.txt) Bağlanmadı"
        self.label_cookie = ctk.CTkLabel(self.frame_cookie, text=self.kisalt(cookie_text, 36), text_color=brand.REORDER_GREEN if self.cookie_dosyasi else brand.TEXT_SECONDARY, font=ctk.CTkFont(size=10), anchor="w")
        self.label_cookie.pack(side="left", fill="x", expand=True)

        self.btn_format_ekle = TextActionButton(self.panel_indir, text="+ Bu Ayarları Kuyruğa Ekle", height=32, font=ctk.CTkFont(size=11, weight="bold"), command=self.formati_kuyruga_ekle)
        self.btn_format_ekle.pack(fill="x", padx=20, pady=(0, 4))

        self.lbl_indir_listesi_baslik = ctk.CTkLabel(self.panel_indir, text="İNDİRME LİSTESİ", font=ctk.CTkFont(size=10, weight="bold"), text_color=brand.TEXT_SECONDARY)
        self.kuyruk_alani = ctk.CTkFrame(self.panel_indir, fg_color="transparent")

        self.btn_tumunu_baslat = ctk.CTkButton(self.panel_indir, text="İndirmeyi Başlat", **primary_style(), font=ctk.CTkFont(size=12, weight="bold"), command=self.tumunu_baslat)
        self.btn_tumunu_baslat.pack(fill="x", padx=20, pady=(8, 12))

        # --- 3.B: DÖNÜŞTÜRÜCÜ & SIKIŞTIRICI PANELİ ---
        self.panel_convert = ctk.CTkScrollableFrame(self.orta_kapsayici, fg_color="transparent", corner_radius=0)

        ctk.CTkLabel(self.panel_convert, text=RawText(brand.PRODUCT_NAME), font=ctk.CTkFont(size=22, weight="bold"), text_color=brand.TEXT_PRIMARY).pack(pady=(18, 1), anchor="w", padx=20)
        ctk.brand_subtitle(self.panel_convert).pack(pady=(0, 14), anchor="w", padx=20)

        # The file chooser belongs to the Convert page's left column, which
        # lives outside the scrolled page (no doubled text while scrolling).
        from modern_split_scroll import create_left_host
        self.convert_left = create_left_host(self.panel_convert)
        self.frame_dosya_secim = ctk.CTkFrame(self.convert_left or self.panel_convert, fg_color=brand.SURFACE, corner_radius=6)
        self.frame_dosya_secim.pack(fill="x", padx=20, pady=(0, 8))
        TextActionButton(self.frame_dosya_secim, text="Dönüştürülecek / Sıkıştırılacak Dosyayı Seç", height=34, font=ctk.CTkFont(size=11, weight="bold"), command=self.donusturulecek_dosya_sec).pack(fill="x", padx=10, pady=(10, 4))
        self.lbl_secilen_dosya_adi = ctk.CTkLabel(self.frame_dosya_secim, text="Henüz bir dosya seçilmedi", font=ctk.CTkFont(size=11), text_color=brand.TEXT_SECONDARY)
        self.lbl_secilen_dosya_adi.pack(anchor="w", padx=12, pady=(0, 8))

        self.frame_c_klasor = ctk.CTkFrame(self.panel_convert, fg_color=brand.SURFACE, corner_radius=6)
        self.frame_c_klasor.pack(fill="x", padx=20, pady=(0, 8))
        TextActionButton(self.frame_c_klasor, text="Çıktı Klasörünü Seç", font=ctk.CTkFont(size=12, weight="bold"), width=150, height=28, command=self.c_klasor_sec).pack(side="left", padx=10, pady=6)
        self.label_c_klasor = ctk.CTkLabel(self.frame_c_klasor, text=self.kisalt(self.c_hedef_klasor, 32), text_color=brand.TEXT_SECONDARY, font=ctk.CTkFont(size=11), anchor="w")
        self.label_c_klasor.pack(side="left", fill="x", expand=True)

        self.frame_sikistirma_box = ctk.CTkFrame(self.panel_convert, fg_color=brand.SURFACE, corner_radius=6)
        self.frame_sikistirma_box.pack(fill="x", padx=20, pady=(0, 8))
        ctk.CTkLabel(self.frame_sikistirma_box, text="HASSAS DOSYA SIKIŞTIRMA & BOYUT HEDEFLEME", sentence_case=True, font=ctk.CTkFont(size=12), text_color=brand.TEXT_PRIMARY).pack(anchor="w", padx=16, pady=(14, 6))
        
        self.f_sikistir_row = ctk.CTkFrame(self.frame_sikistirma_box, fg_color="transparent")
        self.f_sikistir_row.pack(anchor="w", padx=12, pady=(2, 4))

        def sikistirma_toggle_islem(state):
            for entry in (self.entry_tsize,self.entry_tbitrate):
                entry.configure(state='normal' if state else 'disabled')

        self.chk_sikistir_aktif = CompressionSwitch(self.f_sikistir_row, on_toggle=sikistirma_toggle_islem)
        self.chk_sikistir_aktif.pack(side="left", padx=(0, 8))
        ctk.CTkLabel(self.f_sikistir_row, text="Sıkıştırmayı Etkinleştir", font=ctk.CTkFont(size=11, weight="bold"), text_color=brand.TEXT_PRIMARY).pack(side="left")

        self.frame_calc_row = ctk.CTkFrame(self.frame_sikistirma_box, fg_color="transparent")
        self.frame_calc_row.pack(fill="x", padx=12, pady=(0, 6))
        self.f_ts = ctk.CTkFrame(self.frame_calc_row, fg_color="transparent")
        self.f_ts.pack(side="left", fill="x", expand=True, padx=(0, 4))
        ctk.CTkLabel(self.f_ts, text="Yaklaşık Hedef (MiB):", font=ctk.CTkFont(size=10, weight="bold"), text_color=brand.TEXT_SECONDARY).pack(anchor="w")
        self.entry_tsize = ctk.CTkEntry(self.f_ts, height=28, border_width=1, border_color=brand.SEPARATION, fg_color=brand.SURFACE)
        self.entry_tsize.pack(fill="x", pady=1)
        self.entry_tsize.bind("<KeyRelease>", self.on_size_entry_change)

        self.f_tb = ctk.CTkFrame(self.frame_calc_row, fg_color="transparent")
        self.f_tb.pack(side="right", fill="x", expand=True, padx=(4, 0))
        ctk.CTkLabel(self.f_tb, text="Hedef Bitrate (kbps):", font=ctk.CTkFont(size=10, weight="bold"), text_color=brand.TEXT_SECONDARY).pack(anchor="w")
        self.entry_tbitrate = ctk.CTkEntry(self.f_tb, height=28, border_width=1, border_color=brand.SEPARATION, fg_color=brand.SURFACE)
        self.entry_tbitrate.pack(fill="x", pady=1)
        self.entry_tbitrate.bind("<KeyRelease>", self.on_bitrate_entry_change)

        self.lbl_calc_info = ctk.CTkLabel(self.frame_sikistirma_box, text="Hesaplanan Değer: Süre bekleniyor...", font=ctk.CTkFont(size=10), text_color=brand.BRAND_BLUE)
        self.lbl_calc_info.pack(anchor="w", padx=12, pady=(0, 6))
        sikistirma_toggle_islem(False)

        ctk.CTkLabel(self.panel_convert, text="DÖNÜŞTÜRÜLECEK KATEGORİ", sentence_case=True, font=ctk.CTkFont(size=12), text_color=brand.TEXT_SECONDARY).pack(anchor="w", padx=20, pady=(2, 2))
        self.combo_c_kategori = ctk.CTkOptionMenu(self.panel_convert, height=32, corner_radius=6, values=["Video Dönüştür", "Videoyu Sese Dönüştür", "Ses Dönüştür", "Görsel Formatı Değiştir", "Belge / Görsel -> PDF", "Video → Fotoğraf", "Belge Dönüştür (yerel Word)"], command=self.converter_kategori_degisti)
        self.combo_c_kategori.set("Video Dönüştür")
        self.combo_c_kategori.pack(fill="x", padx=20, pady=(0, 8))

        ctk.CTkLabel(self.panel_convert, text="HEDEF FORMAT", sentence_case=True, font=ctk.CTkFont(size=12), text_color=brand.TEXT_SECONDARY).pack(anchor="w", padx=20, pady=(2, 2))
        from conversion_formats import available as extra_formats
        # Same list and MP4 default as converter_kategori_degisti('Video Dönüştür'), from the first open.
        self.combo_c_hedef_fmt = ctk.CTkOptionMenu(self.panel_convert, command=self.converter_format_degisti, height=32, corner_radius=6, values=["MP4 (Evrensel)", "MOV (QuickTime)", "MKV", "AVI", "WebM", "Apple ProRes 422 HQ", "DNxHR (Kurgu Master)", *extra_formats('Video Dönüştür')])
        self.combo_c_hedef_fmt.set("MP4 (Evrensel)")
        self.combo_c_hedef_fmt.pack(fill="x", padx=20, pady=(0, 12))
        self.convert_help = ctk.CTkLabel(self.panel_convert, text='', wraplength=430, justify='left', text_color=brand.TEXT_SECONDARY, font=ctk.CTkFont(size=11))
        from codec_options import CodecOptions
        self.codec_options = CodecOptions(self.panel_convert)
        self.codec_options.set_context('Video Dönüştür', self.combo_c_hedef_fmt.get())
        self.codec_options.pack(fill='x', padx=20, pady=4)
        self.convert_help.pack(fill='x', padx=20, pady=(0, 6))

        self.image_options_frame = ctk.CTkFrame(self.panel_convert)
        ctk.CTkLabel(self.image_options_frame, text='JPEG/WebP kalitesi (1–100)').pack(anchor='w', padx=8)
        self.image_quality = ctk.CTkEntry(self.image_options_frame, placeholder_text="JPEG/WebP kalite 1–100")
        self.image_quality.insert(0, str(kayitli_ayarlar.get('image_quality', 95))); self.image_quality.pack(fill='x', padx=8, pady=3)
        self.image_size = ctk.CTkEntry(self.image_options_frame, placeholder_text="Boyut boş = doğal; ör. 1920x1080")
        # Replaced visually by the shared conversion resize controls; old recipes remain supported.
        self.image_metadata = ctk.CTkCheckBox(self.image_options_frame, text='EXIF / ICC koru (desteklenen formatlarda)')
        self.image_metadata.select(); self.image_metadata.pack(anchor='w', padx=8, pady=3)
        self.image_orientation = ctk.CTkCheckBox(self.image_options_frame, text='EXIF yönünü piksele uygula')
        self.image_orientation.select(); self.image_orientation.pack(anchor='w', padx=8, pady=3)
        self.image_lossless = ctk.CTkCheckBox(self.image_options_frame, text='WebP kayıpsız')
        self.image_lossless.select(); self.image_lossless.pack(anchor='w', padx=8, pady=3)
        if not kayitli_ayarlar.get('image_metadata', True): self.image_metadata.deselect()
        if not kayitli_ayarlar.get('image_lossless', True): self.image_lossless.deselect()
        self.image_alpha = ctk.CTkOptionMenu(self.image_options_frame, values=['Şeffaflık varsa seçim gerekli', 'Beyaz', 'Siyah'])
        self.image_alpha.pack(fill='x', padx=8, pady=3)

        self.c_prog_bar = ctk.CTkProgressBar(self.panel_convert, height=4, corner_radius=2, fg_color=brand.SEPARATION, progress_color=brand.BRAND_BLUE)
        self.c_prog_bar.set(0)
        self.c_prog_bar.pack(fill="x", padx=20, pady=(2, 4))

        self.f_c_status = ctk.CTkFrame(self.panel_convert, fg_color="transparent")
        self.f_c_status.pack(fill="x", padx=20, pady=(0, 10))
        self.lbl_c_durum = ctk.CTkLabel(self.f_c_status, text="Hazır", font=ctk.CTkFont(size=10, weight="bold"), text_color=brand.TEXT_SECONDARY)
        self.lbl_c_durum.pack(side="left")
        self.lbl_c_metrik = ctk.CTkLabel(self.f_c_status, text="%0 | --", font=ctk.CTkFont(size=10), text_color=brand.BRAND_BLUE)
        self.lbl_c_metrik.pack(side="right")

        self.btn_donustur_baslat = ctk.CTkButton(self.panel_convert, text="Dönüştürmeyi / Sıkıştırmayı Başlat", **primary_style(), font=ctk.CTkFont(size=12, weight="bold"), command=self.donustur_islemini_baslat)
        self.btn_donustur_baslat.pack(fill="x", padx=20, pady=(0, 14))
        self._convert_cancel_event = threading.Event()
        self._convert_process = None
        self.btn_donustur_iptal = TextActionButton(self.panel_convert, text="İşlemi İptal Et", height=28, state="disabled", command=self.donustur_islemini_iptal)
        self.btn_donustur_iptal.pack(fill="x", padx=20, pady=(0, 14))

        # ================= 4. SAĞ KÜTÜPHANE VE ARŞİV PANELİ =================
        self.frame_gecmis_ust = ctk.CTkFrame(self.sag_frame, fg_color="transparent")
        self.frame_gecmis_ust.pack(fill="x", padx=16, pady=(16, 10))

        self.lbl_gecmis_baslik = ctk.CTkLabel(self.frame_gecmis_ust, text="Kütüphane & Arşiv", font=ctk.CTkFont(size=18, weight="bold"), text_color=brand.TEXT_PRIMARY)
        self.lbl_gecmis_baslik.pack(side="left")

        ctk.CTkButton(self.frame_gecmis_ust, text="Durumu Doğrula", width=100, height=26, fg_color=brand.SURFACE, hover_color=brand.SEPARATION, text_color=brand.TEXT_PRIMARY, font=ctk.CTkFont(size=10, weight="bold"), command=self.gecmisi_yenile).pack(side="right")

        self.gecmis_listesi = ctk.CTkScrollableFrame(self.sag_frame, fg_color="transparent")
        self.gecmis_listesi.pack(fill="both", expand=True, padx=14, pady=(0, 8))

        self.frame_gecmis_alt = ctk.CTkFrame(self.sag_frame, fg_color="transparent")
        self.frame_gecmis_alt.pack(fill="x", padx=16, pady=(0, 12))

        ctk.CTkButton(self.frame_gecmis_alt, text="Seçilen Kayıtları Temizle", height=26, fg_color="transparent", text_color=brand.DANGER_RED, hover_color=brand.SURFACE, font=ctk.CTkFont(size=10, weight="bold"), command=self.secilenleri_sil_onayli).pack(side="right")

        self.gecmisi_yenile()
        # Seed/refresh the text backup once per start (also picks up Classic records).
        self.gecmis_yedek_hatasi = None
        threading.Thread(target=self.gecmisi_yedekle, daemon=True).start()

        from settings_store import FORMAT_CHOICES
        for key, widget in [('download_video', self.combo_vfmt), ('download_audio', self.combo_afmt), ('convert_video', self.combo_c_hedef_fmt)]:
            if kayitli_ayarlar.get(key) in FORMAT_CHOICES[key]: widget.set(kayitli_ayarlar[key])

        from modern_workspace import install
        install(self)

        from desktop_url_panel import install as install_public_url
        install_public_url(self)

        # CTk constructors flush idle tasks. Scheduling this midway through
        # construction captured only part of the application in the theme.
        self.apply_theme('light' if kayitli_ayarlar.get('theme')=='light' else 'dark',initial=True)

    def cookie_dosyasi_sec(self):
        secim = filedialog.askopenfilename(title="cookies.txt Dosyasını Seçin", filetypes=[("Text Dosyaları", "*.txt"), ("Tüm Dosyalar", "*.*")])
        if secim:
            self.cookie_dosyasi = os.path.normpath(secim)
            self.label_cookie.configure(text=self.kisalt(os.path.basename(self.cookie_dosyasi), 36), text_color=brand.REORDER_GREEN)
            self.ayarlari_kaydet()
            messagebox.showinfo("Çerez Bağlandı", Message('Oturum çerez dosyası başarıyla bağlandı:\n{0}', self.cookie_dosyasi))

    def ayarlari_oku(self):
        return read_settings(SETTINGS_FILE)

    def ayarlari_kaydet(self):
        try:
            mevcut = self.ayarlari_oku()
            mevcut["indir_klasor"] = self.hedef_klasor
            mevcut["conv_klasor"] = self.c_hedef_klasor
            mevcut["cookie_dosyasi"] = getattr(self, 'cookie_dosyasi', '')
            mevcut["arsiv_sekme_yuksekligi"] = getattr(self, 'arsiv_sekme_yuksekligi', 110)
            save_settings(SETTINGS_FILE, mevcut)
        except (OSError, ValueError) as exc:
            messagebox.showerror(localization.tr('Ayarlar kaydedilemedi'), str(exc))

    def toggle_settings(self):
        if self.settings_drawer is not None:
            self.settings_drawer.destroy(); self.settings_drawer = None
            self.btn_settings.configure(fg_color='transparent')
            return
        from settings_panel import SettingsPanel
        self.settings_drawer = SettingsPanel(self)
        self.settings_drawer.place(relx=1, rely=0, anchor='ne', relheight=1)
        self.settings_drawer.lift()
        self.btn_settings.configure(fg_color=brand.SURFACE)

    def apply_theme(self,value,initial=False):
        from theme_transition import ThemeTransition
        if not hasattr(self,'theme_transition'):self.theme_transition=ThemeTransition(self)
        self.theme_transition.start(value,initial or self.ayarlari_oku().get('reduce_animations',False))
        self.theme_caption.configure(text='Açık' if value=='light' else 'Koyu')
        # The transition remembers each icon's colour role from its first run,
        # when another page was open.
        selected=getattr(self,'service_selected',None)
        if selected is not None:
            for key,button in (('indir',self.btn_nav_indir),('convert',self.btn_nav_convert)):
                button.configure(text_color=brand.TEXT_PRIMARY if key==selected else brand.TEXT_SECONDARY)

    def change_theme(self):
        value='light' if self.theme_switch.get() else 'dark'
        try:save_settings(SETTINGS_FILE,{'theme':value})
        except (OSError,ValueError) as exc:
            if value=='light':self.theme_switch.deselect()
            else:self.theme_switch.select()
            messagebox.showerror(localization.tr('Ayarlar kaydedilemedi'),str(exc));return
        self.apply_theme(value)

    def change_language(self, label):
        code = {label:code for code,label in localization.LANGUAGES.items()}[label]
        try:
            save_settings(SETTINGS_FILE, {'language': code})
        except (OSError, ValueError) as exc:
            self.language_menu.set(localization.LANGUAGES[localization.language])
            messagebox.showerror(localization.tr('Ayarlar kaydedilemedi'), str(exc)); return
        localization.set_language(code)

    def toggle_norm_paneli(self):
        if self.norm_panel_acik:
            self.f_norm_body.pack_forget()
            self.btn_toggle_norm.configure(text="▸  Ses Kazancı ve Ayrı LUFS Normalizasyonu")
            self.norm_panel_acik = False
        else:
            self.f_norm_body.pack(fill="x", padx=8, pady=(0, 8))
            self.btn_toggle_norm.configure(text="▾  Ses Kazancı ve Ayrı LUFS Normalizasyonu")
            self.norm_panel_acik = True

    def toggle_norm_advanced(self):
        if self.norm_advanced_check.get():self.norm_advanced.pack(fill='x',pady=(8,0))
        else:self.norm_advanced.pack_forget()

    def download_media_changed(self, value=None):
        """Change presentation only; keep format choices and canonical job values."""
        if hasattr(self, 'basic_options'):
            from modern_workspace import media_changed
            return media_changed(self,value)
        kind = self.combo_tur.get() if value is None else value
        video = kind == 'Video (Görüntü + Ses)'
        photo = kind == 'Sadece Fotoğraf'
        self.download_codecs.pack_forget()
        if video:self.download_codecs.pack(fill='x',padx=20,pady=4,before=self.frame_klasor)
        self.frame_timeline_box.pack_forget()
        self.frame_norm_wrap.pack_forget()
        if not photo:
            self.frame_timeline_box.pack(fill='x', padx=20, pady=(4, 8), before=self.media_type_label)
            self.frame_norm_wrap.pack(fill='x', padx=20, pady=(2, 8), before=self.media_type_label)
        for widget in (self.download_resolution_label, self.combo_coz, self.download_resolution_help):
            widget.pack_forget()
        self.v_wrap.pack_forget()
        self.a_wrap.pack_forget()
        self.fmt_row.pack_forget()
        if not photo:
            self.fmt_row.pack(fill='x', padx=20, pady=(0, 6), before=self.frame_klasor)
            if video:
                self.download_resolution_label.pack(anchor='w', padx=20, pady=(2, 2), before=self.fmt_row)
                self.combo_coz.pack(fill='x', padx=20, pady=(0, 6), before=self.fmt_row)
                self.download_resolution_help.pack(fill='x', padx=20, pady=(0, 6), before=self.fmt_row)
                self.v_wrap.pack(side='left', fill='x', expand=True, padx=(0, 4))
            self.a_wrap.pack(side='right', fill='x', expand=True, padx=(4, 0))

    def on_norm_switch_toggle(self, state):
        self.frame_norm_wrap.configure(fg_color=brand.SURFACE if state else brand.SURFACE)
        if hasattr(self, 'entry_tp'):
            lufs_mode = self.audio_method.get() == 'LUFS'
            self.fader.enabled = bool(state)
            self.fader.dragging = False
            self.fader.configure(state='normal' if state else 'disabled')
            self.fader.min_val, self.fader.max_val = (-70, -5) if lufs_mode else (-30, 12)
            try:
                self.fader.set_val(float((self.entry_lufs if lufs_mode else self.entry_db).get().replace(',', '.')))
            except ValueError:
                pass  # Preserve partial typing until the normal validation step.
            self.audio_method.configure(state='normal' if state else 'disabled', fg_color=brand.SEPARATION, button_color=brand.SEPARATION if state else brand.SEPARATION)
            self.limiter_check.configure(state='normal' if state else 'disabled', fg_color=brand.TEXT_PRIMARY if state else brand.TEXT_SECONDARY, checkmark_color=brand.TEXT_PRIMARY if state else brand.TEXT_SECONDARY)
            self.entry_lufs.configure(state='normal' if state and lufs_mode else 'disabled')
            self.entry_tp.configure(state='normal' if state and lufs_mode else 'disabled')
            self.entry_db.configure(state='normal' if state and not lufs_mode else 'disabled')
            for entry in (self.entry_lufs, self.entry_tp, self.entry_db):
                entry.configure(text_color=brand.TEXT_PRIMARY if entry.cget('state') == 'normal' else brand.TEXT_SECONDARY)
            self.update_computed_gain()
        if state and hasattr(self, 'source_analysis') and self.source_analysis_state == 'idle':
            url = self.entry_url.get().strip()
            if url.startswith(('https://','http://')) and self.combo_tur.get() != 'Sadece Fotoğraf':
                self.source_analysis_start(url)

    def normalizasyon_kaynagi_sec(self):
        source = filedialog.askopenfilename(title='Dosya Seçin')
        if source and os.path.isfile(source):self.source_analysis_start(source)

    def source_analysis_start(self, source):
        self.source_integrated_lufs = None
        self.source_analysis_name = os.path.basename(source) if os.path.isfile(source) else source
        self.source_analysis_state = 'running'
        self.source_lufs_label.configure(text=Message('Kaynak: {0}', localization.tr('Analiz ediliyor…')))
        self.source_analysis.request(source, cookie_options(getattr(self, 'cookie_enabled', False), getattr(self, 'cookie_dosyasi', '')))
        self.update_computed_gain()

    def source_analysis_poll(self):
        result = self.source_analysis.poll()
        if result:
            source, value, error = result
            self.source_analysis_state = 'error' if error else 'ready'
            self.source_integrated_lufs = value['integrated_lufs'] if value else None
            self.source_lufs_label.configure(text=Message('Kaynak: {0}', f"{value['integrated_lufs']:.1f} LUFS" if value else '—'))
            self.source_analysis_error = error
            self.update_computed_gain()
        self.after(100, self.source_analysis_poll)

    def update_computed_gain(self):
        if hasattr(self,'modern_audio_summary'):
            from modern_workspace import refresh_audio_summary
            refresh_audio_summary(self)
        if hasattr(self,'norm_value'):
            mode=self.audio_method.get()
            value=(self.entry_lufs if mode=='LUFS' else self.entry_db).get()
            self.norm_value.configure(text=value+(' LUFS' if mode=='LUFS' else ' dB'),text_color=TIMELINE_ACCENT if self.norm_switch.is_on else brand.TEXT_SECONDARY)
        enabled = self.norm_switch.is_on
        value = '—'
        if enabled and self.audio_method.get() == 'LUFS' and self.source_integrated_lufs is not None:
            try:
                target = float(self.entry_lufs.get().replace(',', '.'))
                source = float(self.source_integrated_lufs)
                if math.isfinite(target) and math.isfinite(source): value = f'≈ {target-source:+.1f}'
            except (ValueError, TypeError): pass
        self.computed_gain.configure(text=value, text_color=brand.TEXT_PRIMARY if enabled else brand.TEXT_SECONDARY)
        self.source_lufs_label.configure(text_color=brand.TEXT_SECONDARY if enabled else brand.TEXT_SECONDARY)
        self.audio_hint.configure(text='Kapalı' if not enabled else (('Kaynak analiz edildiğinde hesaplanır' if self.source_integrated_lufs is None else '') if self.audio_method.get() == 'LUFS' else 'Gain: −30 … +12 dB; 0 dB = değişiklik yok'))

    def ses_ayarlarini_topla(self):
        return audio_snapshot(self.norm_switch.is_on,self.audio_method.get(),self.entry_db.get(),
                              self.entry_lufs.get(),self.entry_tp.get(),self.limiter_check.get())

    def ses_ayarlarini_yukle(self, item):
        item = dict(item)  # Never mutate the stored historical preset.
        self.limiter_check.select() if item.get('limiter_selected', item.get('limiter')) else self.limiter_check.deselect()
        mode = item.get('audio_mode', 'legacy')
        if mode == 'legacy' and item.get('norm', item.get('apply_norm', False)):
            old_db = float(item.get('db', -1.5))
            if old_db <= -9 or float(item.get('lufs', -14)) <= -26:
                mode = 'gain'
                item['audio_mode'] = mode
                item['gain_db'] = str(old_db)
        selected_mode = item.get('preferred_audio_mode', mode)
        self.audio_method.set('Gain dB' if selected_mode == 'gain' else 'LUFS')
        self.norm_switch.set_state(item.get('normalization_enabled', bool(item.get('norm', item.get('apply_norm', False)) or (mode == 'gain' and float(item.get('gain_db', 0)) != 0))))
        for widget, value in ((self.entry_db, item.get('manual_gain_db', item.get('gain_db', '0'))),
                              (self.entry_lufs, item.get('lufs', '-14')),
                              (self.entry_tp, max(-9, min(0, float(item.get('db', '-1.5')))))):
            widget.configure(state='normal')
            widget.delete(0, 'end')
            widget.insert(0, str(value))
        self.fader.set_val(float(item.get('gain_db', 0)))
        self.on_norm_switch_toggle(self.norm_switch.is_on)

    def clipboard_monitor_worker(self):
        while True:
            try:
                time.sleep(2.0)
                if not CLIPBOARD_AVAILABLE:
                    break
                metin = pyperclip.paste()
                if metin:
                    metin = metin.strip()
                    if '\n' in metin or '\r' in metin or len(metin) > 300 or len(metin) < 10:
                        continue
                    if not (metin.startswith("http://") or metin.startswith("https://")):
                        continue
                    if metin != self.son_panodaki_link:
                        if any(domain in metin.lower() for domain in ["youtube.com", "youtu.be", "twitter.com", "x.com", "instagram.com", "tiktok.com", "reddit.com", "soundcloud.com"]):
                            self.son_panodaki_link = metin
                            self.after(0, lambda u=metin: self.otomatik_link_yerlestir(u))
            except:
                pass

    def otomatik_link_yerlestir(self, link):
        mevcut = self.entry_url.get().strip()
        if not mevcut:
            self.entry_url.insert(0, link)
            self.url_degisti_algila()

    def url_degisti_algila(self, event=None):
        url = self.entry_url.get().strip()
        if getattr(self, '_source_url', None) != url:
            self._source_url = url
            if hasattr(self, 'modern_cuts'):
                self.modern_cuts.ready = False
                self.modern_cuts.refresh()
            self.source_analysis.cancel()
            self.source_analysis_state = 'idle'
            self.source_integrated_lufs = None
            self.source_lufs_label.configure(text=Message('Kaynak: {0}', '—'))
            self.update_computed_gain()
        if self.combo_tur.get() == 'Sadece Fotoğraf':return
        if len(url) > 10 and ("http://" in url or "https://" in url):
            if "list=" in url:
                threading.Thread(target=self.playlist_tara_ve_goster, args=(url,), daemon=True).start()
            else:
                threading.Thread(target=self.video_meta_getir, args=(url,), daemon=True).start()

    def playlist_tara_ve_goster(self, url):
        try:
            import yt_dlp  # 0.3 s: loaded in the worker thread that needs it, not at startup
            ydl_opts = {
                'extract_flat': 'in_playlist',
                'skip_download': True,
                'quiet': True,
                'no_warnings': True
            }
            ydl_opts.update(cookie_options(getattr(self, 'cookie_enabled', True), self.cookie_dosyasi))

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                if 'entries' in info and info['entries']:
                    self.after(0, lambda: self.playlist_secim_penceresi_ac(info['entries']))
                else:
                    self.video_meta_getir(url)
        except:
            self.video_meta_getir(url)

    def playlist_secim_penceresi_ac(self, entries):
        top = ctk.CTkToplevel(self)
        top.title("Playlist Video Seçimi")
        icon = os.path.join(getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(localization.__file__))), 'app_icon.ico')
        if os.path.isfile(icon):
            top.iconbitmap(icon)
        top.geometry("640x520")
        top.transient(self)
        top.configure(fg_color=brand.SURFACE)

        ctk.CTkLabel(top, text="Oynatma Listesindeki Videolar", font=ctk.CTkFont(size=16, weight="bold"), text_color=brand.TEXT_PRIMARY).pack(padx=16, pady=(16, 6), anchor="w")
        ctk.CTkLabel(top, text="İndirmek istediğiniz videoları işaretleyip 'Seçilenleri Ekle' butonuna basın.", font=ctk.CTkFont(size=11), text_color=brand.TEXT_SECONDARY).pack(padx=16, pady=(0, 10), anchor="w")

        f_scroll = ctk.CTkScrollableFrame(top, fg_color=brand.SURFACE, corner_radius=6)
        f_scroll.pack(fill="both", expand=True, padx=16, pady=(0, 12))

        vars_dict = {}
        for idx, entry in enumerate(entries):
            v_id = entry.get('id')
            v_url = entry.get('url') or f"https://www.youtube.com/watch?v={v_id}"
            v_title = entry.get('title') or f"Video #{idx+1}"

            var = tk.BooleanVar(value=True)
            vars_dict[v_url] = (var, v_title)

            chk = ctk.CTkCheckBox(f_scroll, text=Message('#{0}: {1}', idx+1, v_title[:65]), variable=var, font=ctk.CTkFont(size=11), text_color=brand.TEXT_PRIMARY, fg_color=brand.BRAND_ORANGE, hover_color=brand.BRAND_ORANGE)
            chk.pack(fill="x", padx=10, pady=4, anchor="w")

        f_bottom = ctk.CTkFrame(top, fg_color="transparent")
        f_bottom.pack(fill="x", padx=16, pady=(0, 16))

        def tumunu_sec_degistir(val):
            for v, _ in vars_dict.values():
                v.set(val)

        ctk.CTkButton(f_bottom, text="Tümünü Seç", width=90, height=28, fg_color=brand.SEPARATION, hover_color=brand.SEPARATION, command=lambda: tumunu_sec_degistir(True)).pack(side="left", padx=(0, 6))
        ctk.CTkButton(f_bottom, text="Tümünü Kaldır", width=90, height=28, fg_color=brand.SEPARATION, hover_color=brand.SEPARATION, command=lambda: tumunu_sec_degistir(False)).pack(side="left")

        def secilenleri_kuyruga_aktar():
            secilenler = [(u, t) for u, (v, t) in vars_dict.items() if v.get()]
            if not secilenler:
                messagebox.showwarning("Seçim Yok", "Lütfen en az bir video seçin.")
                return
            top.destroy()
            for u, t in secilenler:
                self.tekil_playlist_url_ekle(u, t)

        ctk.CTkButton(f_bottom, text="Seçilenleri Kuyruğa Ekle", width=160, height=32, font=ctk.CTkFont(size=11, weight="bold"), fg_color=brand.BRAND_BLUE, hover_color=brand.BRAND_BLUE_HOVER, command=secilenleri_kuyruga_aktar).pack(side="right")

    def tekil_playlist_url_ekle(self, url, baslik):
        params = self.guncel_ayarlari_topla()
        params["playlist_url"] = url
        params["custom_title"] = baslik
        self.task_sayaci += 1
        t_id = self.task_sayaci

        self.task_controls[t_id] = {"pause_event": threading.Event(), "cancel_flag": False}
        self.task_controls[t_id]["pause_event"].set()

        if not self.kuyruk_kartlari:
            self.lbl_indir_listesi_baslik.pack(anchor="w", padx=20, pady=(4, 2), before=self.btn_tumunu_baslat)
            self.kuyruk_alani.pack(fill="x", padx=18, pady=(0, 6), before=self.btn_tumunu_baslat)

        card = MultiTaskCard(self.kuyruk_alani, t_id, params, on_delete=self.kuyruktan_cikar, on_toggle_pause=self.kuyruk_duraklat_toggle)
        card.lbl_baslik.configure(text=Message('Playlist: {0} | {1}', baslik[:38], params['v_secim'].split(' ')[0]))
        self.kuyruk_kartlari[t_id] = {"card": card, "params": params}

    def video_meta_getir(self, url):
        try:
            import yt_dlp
            ydl_opts = {
                'skip_download': True,
                'quiet': True,
                'no_warnings': True,
                'socket_timeout': 15
            }
            ydl_opts.update(cookie_options(getattr(self, 'cookie_enabled', True), self.cookie_dosyasi))

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                self.after(0, lambda u=url, data=info: self._metadata_ready(u, data))
                self.after(0, lambda u=url: self.source_analysis_start(u) if self.entry_url.get().strip()==u and self.norm_switch.is_on and self.combo_tur.get()!='Sadece Fotoğraf' and self.source_analysis_state=='idle' else None)
        except:
            pass

    def _metadata_ready(self, url, info):
        if self.entry_url.get().strip() != url:
            return
        dur = info.get('duration')
        if dur and float(dur) > 0:
            self.mevcut_video_suresi = float(dur)
            self.mevcut_video_toplam_bayt = info.get('filesize') or info.get('filesize_approx') or 0
            self._ui_sure_guncelle(float(dur))

    def _ui_sure_guncelle(self, dur):
        if hasattr(self, 'modern_cuts'):
            self.modern_cuts.ready = True
            self.modern_cuts.refresh()
        self.timeline.set_duration(dur)
        self.entry_in_time.delete(0, 'end')
        self.entry_in_time.insert(0, "00:00:00")
        self.entry_out_time.delete(0, 'end')
        self.entry_out_time.insert(0, saniyeyi_zamana_cevir(dur))
        if self.secili_kesitler:
            self.kesit_listesini_guncelle()

    def timeline_hareket_etti(self, in_sn, out_sn):
        self.entry_in_time.delete(0, 'end')
        self.entry_in_time.insert(0, saniyeyi_zamana_cevir(in_sn))
        self.entry_out_time.delete(0, 'end')
        self.entry_out_time.insert(0, saniyeyi_zamana_cevir(out_sn))

    def zamani_saniyeye_cevir(self, zaman_str):
        zaman_str = zaman_str.strip()
        if zaman_str.isdigit():
            return int(zaman_str)
        parcalar = zaman_str.split(':')
        try:
            if len(parcalar) == 3:
                return int(parcalar[0]) * 3600 + int(parcalar[1]) * 60 + int(parcalar[2])
            elif len(parcalar) == 2:
                return int(parcalar[0]) * 60 + int(parcalar[1])
        except:
            pass
        return None

    def manuel_in_degisti(self, event=None):
        sn = self.zamani_saniyeye_cevir(self.entry_in_time.get())
        if sn is not None:
            self.timeline.in_point = max(0, min(sn, self.timeline.out_point - 1))
            self.timeline.ciz()

    def manuel_out_degisti(self, event=None):
        sn = self.zamani_saniyeye_cevir(self.entry_out_time.get())
        if sn is not None:
            self.timeline.out_point = max(self.timeline.in_point + 1, min(sn, self.timeline.total_duration))
            self.timeline.ciz()

    def kesit_boyut_hesapla(self, in_sn, out_sn):
        sure = max(1, out_sn - in_sn)
        if self.mevcut_video_toplam_bayt and self.mevcut_video_toplam_bayt > 0:
            bayt = (self.mevcut_video_toplam_bayt / max(1, self.mevcut_video_suresi)) * sure
            return self.format_byte(bayt), bayt
        tahmini_bayt = (4500 * 1024 / 8) * sure
        return self.format_byte(tahmini_bayt), tahmini_bayt

    def kesiti_ekle_listeye(self):
        in_sn = self.timeline.in_point
        out_sn = self.timeline.out_point
        if out_sn <= in_sn:
            return

        try:
            veri = {"st": in_sn, "en": out_sn, **self.ses_ayarlarini_topla()}
        except ValueError as exc:
            messagebox.showerror("Ses değeri geçersiz", str(exc))
            return


        if self.duzenlenen_kesit_idx is not None and 0 <= self.duzenlenen_kesit_idx < len(self.secili_kesitler):
            self.secili_kesitler[self.duzenlenen_kesit_idx] = veri
            self.duzenlenen_kesit_idx = None
            self.btn_cut_ekle.configure(text="+ Kesiti Ekle", fg_color=brand.SURFACE, text_color=brand.ORANGE_HOVER)
        else:
            self.secili_kesitler.append(veri)

        self.kesit_listesini_guncelle()

    def kesiti_duzenlemeye_al(self, index):
        if 0 <= index < len(self.secili_kesitler):
            item = self.secili_kesitler[index]
            self.duzenlenen_kesit_idx = index
            self.timeline.in_point = item["st"]
            self.timeline.out_point = item["en"]
            self.timeline.ciz()
            self.entry_in_time.delete(0, 'end')
            self.entry_in_time.insert(0, saniyeyi_zamana_cevir(item["st"]))
            self.entry_out_time.delete(0, 'end')
            self.entry_out_time.insert(0, saniyeyi_zamana_cevir(item["en"]))

            self.ses_ayarlarini_yukle(item)
            if not self.norm_panel_acik:
                self.toggle_norm_paneli()


            self.btn_cut_ekle.configure(text="✓ Kesiti Güncelle", fg_color=brand.SURFACE, text_color=brand.BRAND_ORANGE)

    def kesiti_tekil_sil(self, index):
        if 0 <= index < len(self.secili_kesitler):
            self.secili_kesitler.pop(index)
            if self.duzenlenen_kesit_idx == index:
                self.duzenlenen_kesit_idx = None
                self.btn_cut_ekle.configure(text="+ Kesiti Ekle", fg_color=brand.SURFACE, text_color=brand.ORANGE_HOVER)
            elif self.duzenlenen_kesit_idx is not None and self.duzenlenen_kesit_idx > index:
                self.duzenlenen_kesit_idx -= 1
            self.kesit_listesini_guncelle()

    def drag_start(self, event, idx, kart_frame):
        self._suruklenen_idx = idx
        self._hedef_drop_idx = idx
        mark_drag(kart_frame)

    def drag_motion(self, event):
        if self._suruklenen_idx is None:
            return

        y_mouse = event.y_root
        en_yakin_idx = len(self._kart_widget_listesi)

        for i, w in enumerate(self._kart_widget_listesi):
            w_top = w.winfo_rooty()
            w_mid = w_top + (w.winfo_height() / 2)
            if y_mouse < w_mid:
                en_yakin_idx = i
                break

        self._hedef_drop_idx = en_yakin_idx
        kaynak = self._suruklenen_idx

        if en_yakin_idx == kaynak or en_yakin_idx == kaynak + 1:
            if self._drop_line_widget:
                self._drop_line_widget.pack_forget()
        else:
            self.goster_yesil_cizgi(self._hedef_drop_idx)

    def goster_yesil_cizgi(self, drop_idx):
        self._drop_line_widget = insertion_line(self.f_kesitler_container,self._kart_widget_listesi,drop_idx,self._drop_line_widget)

    def drag_stop(self, event):
        if self._suruklenen_idx is not None:
            kaynak = self._suruklenen_idx
            hedef = self._hedef_drop_idx
            moved = hedef is not None and hedef not in (kaynak,kaynak+1)

            if self._drop_line_widget:
                self._drop_line_widget.destroy()
                self._drop_line_widget = None

            if hedef is not None and hedef != kaynak and hedef != kaynak + 1:
                edited = self.secili_kesitler[self.duzenlenen_kesit_idx] if self.duzenlenen_kesit_idx is not None else None
                item = self.secili_kesitler.pop(kaynak)
                if hedef > kaynak:
                    hedef -= 1
                self.secili_kesitler.insert(hedef, item)

                if edited is not None:
                    self.duzenlenen_kesit_idx = next(i for i, c in enumerate(self.secili_kesitler) if c is edited)

            self._suruklenen_idx = None
            self._hedef_drop_idx = None
            self.kesit_listesini_guncelle()
            if moved:confirm_drop(self.f_kesitler_container,self._kart_widget_listesi,hedef)

    def kesit_listesini_guncelle(self):
        for w in self.f_kesitler_container.winfo_children():
            w.destroy()

        self._kart_widget_listesi.clear()

        if not self.secili_kesitler:
            self.lbl_cut_sayisi.configure(text="Tamamı Seçili", text_color=brand.TEXT_SECONDARY)
            self.f_kesitler_container.pack_forget()
            if hasattr(self,'modern_cuts'):self.modern_cuts.refresh()
            return

        self.lbl_cut_sayisi.configure(text=Message('{0} Kesit Seçili', len(self.secili_kesitler)), text_color=brand.BRAND_ORANGE)
        self.f_kesitler_container.pack(fill="x", padx=12, pady=(2, 6))

        toplam_kesit_sn = 0
        toplam_kesit_bayt = 0

        for idx, item in enumerate(self.secili_kesitler):
            st = item["st"]
            en = item["en"]
            sure_sn = en - st
            toplam_kesit_sn += sure_sn

            sure_str = dogal_sure_formati(sure_sn)
            boyut_str, b_bayt = self.kesit_boyut_hesapla(st, en)
            toplam_kesit_bayt += b_bayt

            norm_bilgi = f" [{ses_etiketi(item)}]" if item.get("norm") else Message(' [Doğal Ses]')
            metin = Message('#{0}: {1}-{2} ({3} | ~{4}){5}', idx+1, saniyeyi_zamana_cevir(st), saniyeyi_zamana_cevir(en), sure_str, boyut_str, norm_bilgi)

            secili_mi = (self.duzenlenen_kesit_idx == idx)
            bg_renk = brand.SURFACE if secili_mi else brand.SURFACE
            kenar_renk = brand.BRAND_ORANGE if secili_mi else brand.SEPARATION

            kart = ctk.CTkFrame(self.f_kesitler_container, fg_color=bg_renk, corner_radius=5, border_width=1, border_color=kenar_renk, height=32)
            kart.pack(fill="x", pady=2)
            self._kart_widget_listesi.append(kart)

            arrow_icon = ctk.CTkLabel(kart, text="⇅", font=ctk.CTkFont(size=14, weight="bold"), text_color=brand.TEXT_SECONDARY, width=22, cursor="sb_v_double_arrow")
            arrow_icon.pack(side="left", padx=(8, 2), pady=4)

            lbl = ctk.CTkLabel(kart, text=metin, font=ctk.CTkFont(size=10, weight="bold"), text_color=brand.ORANGE_HOVER if secili_mi else brand.TEXT_PRIMARY, cursor="hand2")
            lbl.pack(side="left", padx=(4, 4), pady=4)

            for widget in [arrow_icon, kart]:
                widget.bind("<Button-1>", lambda e, i=idx, k=kart: self.drag_start(e, i, k))
                widget.bind("<B1-Motion>", self.drag_motion)
                widget.bind("<ButtonRelease-1>", self.drag_stop)

            arrow_icon.bind("<Enter>", lambda e, l=arrow_icon: l.configure(text_color=brand.TEXT_PRIMARY))
            arrow_icon.bind("<Leave>", lambda e, l=arrow_icon: l.configure(text_color=brand.TEXT_SECONDARY))

            lbl.bind("<Button-1>", lambda e, i=idx: self.kesiti_duzenlemeye_al(i))

            btn_del = ctk.CTkButton(
                kart, text="✕", width=22, height=22,
                fg_color="transparent", hover_color=brand.SURFACE, text_color=brand.DANGER_RED,
                font=ctk.CTkFont(size=11, weight="bold"),
                command=lambda i=idx: self.kesiti_tekil_sil(i)
            )
            btn_del.pack(side="right", padx=(0, 6), pady=4)

        toplam_sure_str = dogal_sure_formati(toplam_kesit_sn)
        toplam_boyut_str = self.format_byte(toplam_kesit_bayt)
        
        f_ozet = ctk.CTkFrame(self.f_kesitler_container, fg_color=brand.BACKGROUND, corner_radius=5, height=24)
        f_ozet.pack(fill="x", pady=(4, 0))
        lbl_ozet = ctk.CTkLabel(
            f_ozet,
            text=Message('∑ Toplam Kesit Süresi: {0}  |  Tahmini Boyut: ~{1}', toplam_sure_str, toplam_boyut_str),
            font=ctk.CTkFont(size=10, weight="bold"),
            text_color=brand.BRAND_BLUE
        )
        lbl_ozet.pack(anchor="w", padx=8, pady=2)
        if hasattr(self,'modern_cuts'):self.modern_cuts.refresh()

    def kesitleri_sifirla(self):
        self.secili_kesitler.clear()
        self.duzenlenen_kesit_idx = None
        self.btn_cut_ekle.configure(text="+ Kesiti Ekle", fg_color=brand.SURFACE, text_color=brand.ORANGE_HOVER)
        self.timeline.set_duration(self.mevcut_video_suresi)
        self.entry_in_time.delete(0, 'end')
        self.entry_in_time.insert(0, "00:00:00")
        self.entry_out_time.delete(0, 'end')
        self.entry_out_time.insert(0, saniyeyi_zamana_cevir(self.mevcut_video_suresi))
        self.kesit_listesini_guncelle()

    def fader_hareket_etti(self, val):
        if not self.norm_switch.is_on: return
        entry = self.entry_lufs if self.audio_method.get() == 'LUFS' else self.entry_db
        entry.delete(0, 'end')
        entry.insert(0, str(val))
        self.update_computed_gain()

    def on_lufs_entry_change(self, event=None):
        if self.norm_switch.is_on and self.audio_method.get() == 'LUFS':
            self._sync_audio_fader(self.entry_lufs, -70, -5)
            self.update_computed_gain()

    def on_db_entry_change(self, event=None):
        if self.norm_switch.is_on and self.audio_method.get() == 'Gain dB':
            self._sync_audio_fader(self.entry_db, -30, 12)
            self.update_computed_gain()

    def _sync_audio_fader(self, entry, minimum, maximum):
        try:
            val = float(entry.get().strip().replace(',', '.'))
            if math.isfinite(val) and minimum <= val <= maximum:
                self.fader.set_val(val)
        except ValueError:
            pass  # Allow partial typing; validate when adding the cut/job.

    def get_source_duration(self, dosya):
        try:
            stat=os.stat(dosya);key=(dosya,stat.st_size,stat.st_mtime_ns)
            cache=getattr(self,'_duration_cache',{})
            if key in cache:return cache[key]
            if threading.current_thread() is threading.main_thread():return 0.0
            from media_duration import source_duration
            cache[key]=source_duration(dosya);self._duration_cache=cache
            return cache[key]
        except:
            return 120.0

    def on_size_entry_change(self, event=None):
        try:
            if not getattr(self, 'secili_donusturulecek_dosya', None) or not os.path.isfile(self.secili_donusturulecek_dosya):
                return
            val = self.entry_tsize.get().strip()
            if not val:
                return
            mb = float(val)
            dur = self.get_source_duration(self.secili_donusturulecek_dosya)
            toplam_kbps = int((mb * 8192) / max(1, dur))
            video_kbps = max(100, toplam_kbps - 128)
            self.entry_tbitrate.delete(0, 'end')
            self.entry_tbitrate.insert(0, str(video_kbps))
            self.lbl_calc_info.configure(text=Message('Tahmin: ~{0} kbps video + 128 kbps ses; boyut garantisi yok.', video_kbps))
        except:
            pass

    def on_bitrate_entry_change(self, event=None):
        try:
            if not getattr(self, 'secili_donusturulecek_dosya', None) or not os.path.isfile(self.secili_donusturulecek_dosya):
                return
            val = self.entry_tbitrate.get().strip()
            if not val:
                return
            kbps = float(val)
            dur = self.get_source_duration(self.secili_donusturulecek_dosya)
            toplam_kbps = kbps + 128
            tahmini_mb = round((toplam_kbps * dur) / 8192, 2)
            self.entry_tsize.delete(0, 'end')
            self.entry_tsize.insert(0, str(tahmini_mb))
            self.lbl_calc_info.configure(text=Message('Yaklaşık çıktı: {0} MiB; gerçek boyut değişebilir.', tahmini_mb))
        except:
            pass

    def sekme_degistir(self, sekme):
        if sekme == "edit": sekme = "convert"
        if self.panel_edit is not None:
            self.panel_edit.grid_remove()
        self.paned.grid()
        self.panel_indir.pack_forget()
        self.panel_convert.pack_forget()

        for key, indicator, button in (("indir", self.ind_indicator, self.btn_nav_indir),
                                       ("convert", self.conv_indicator, self.btn_nav_convert),
                                       ("edit", self.edit_indicator, self.btn_nav_edit)):
            active = key == sekme and key != "edit"
            # Final colours only: clearing all of them first drew the rail twice.
            for widget, option, color in ((indicator, "fg_color", NAV_ACTIVE if active else "transparent"),
                                          (button, "text_color", brand.TEXT_PRIMARY if active else brand.TEXT_SECONDARY)):
                if widget.cget(option) != color:
                    widget.configure(**{option: color})

        if sekme == "indir":
            self.panel_indir.pack(fill="both", expand=True)
        elif sekme == "convert":
            self.panel_convert.pack(fill="both", expand=True)

    def kisalt(self, m, s=34):
        return (m[:s] + '...') if len(m) > s else m

    def klasor_sec(self):
        secim = filedialog.askdirectory(initialdir=self.hedef_klasor, title="İndirme Klasörünü Seç")
        if secim:
            self.hedef_klasor = os.path.normpath(secim)
            self.label_klasor.configure(text=self.kisalt(self.hedef_klasor, 32))
            self.ayarlari_kaydet()

    def c_klasor_sec(self):
        secim = filedialog.askdirectory(initialdir=self.c_hedef_klasor, title="Çıktı Klasörünü Seç")
        if secim:
            self.c_hedef_klasor = os.path.normpath(secim)
            self.label_c_klasor.configure(text=self.kisalt(self.c_hedef_klasor, 32))
            self.ayarlari_kaydet()

    def guncel_ayarlari_topla(self):
        raw_coz = self.combo_coz.get()
        if "8K" in raw_coz: k_tag = "8K"
        elif "4K" in raw_coz: k_tag = "4K"
        elif "2K" in raw_coz: k_tag = "2K"
        elif "1080p" in raw_coz: k_tag = "1080p"
        elif "720p" in raw_coz: k_tag = "720p"
        elif height_cap(raw_coz): k_tag = str(height_cap(raw_coz)) + "p"
        else: k_tag = "Orijinal"

        cuts = [dict(c) for c in self.secili_kesitler]
        audio = ({'audio_mode':'gain', 'gain_db':'0', 'norm':False, 'limiter':False}
                 if self.combo_tur.get() == 'Sadece Fotoğraf' else self.ses_ayarlarini_topla())
        if not cuts and (self.timeline.in_point > 0 or self.timeline.out_point < self.mevcut_video_suresi):
            cuts.append({"st": self.timeline.in_point, "en": self.timeline.out_point, **audio})

        if self.combo_tur.get() == 'Sadece Fotoğraf':
            cuts = []
            audio = {**audio, 'audio_mode': 'gain', 'gain_db': '0', 'norm': False, 'limiter': False}


        return {
            "link": self.entry_url.get().strip(),
            "tur": self.combo_tur.get(),
            "cozunurluk": raw_coz,
            "kalite_etiket": k_tag,
            "v_secim": self.combo_vfmt.get(),
            "download_codecs": self.download_codecs.snapshot() if self.combo_tur.get()=="Video (Görüntü + Ses)" else None,
            "a_secim": self.combo_afmt.get(),
            "klasor": self.hedef_klasor,
            "cuts": cuts,
            **audio,
            "apply_norm": self.combo_tur.get() != 'Sadece Fotoğraf' and (audio["norm"] or 'Float PCM' in self.combo_vfmt.get()),
            "pixel_art": self.photo_pixel_art.snapshot() if self.combo_tur.get() == 'Sadece Fotoğraf' and getattr(self, 'photo_pixel_art', None) is not None else None
        }

    def formati_kuyruga_ekle(self):
        try:
            params = self.guncel_ayarlari_topla()
        except ValueError as exc:
            messagebox.showerror('Ayarlar geçersiz', str(exc))
            return False
        self.task_sayaci += 1
        t_id = self.task_sayaci

        self.task_controls[t_id] = {
            "pause_event": threading.Event(),
            "cancel_flag": False
        }
        self.task_controls[t_id]["pause_event"].set()

        if not self.kuyruk_kartlari:
            self.lbl_indir_listesi_baslik.pack(anchor="w", padx=20, pady=(4, 2), before=self.btn_tumunu_baslat)
            self.kuyruk_alani.pack(fill="x", padx=18, pady=(0, 6), before=self.btn_tumunu_baslat)

        card = MultiTaskCard(
            self.kuyruk_alani, t_id, params,
            on_delete=self.kuyruktan_cikar,
            on_toggle_pause=self.kuyruk_duraklat_toggle
        )
        self.kuyruk_kartlari[t_id] = {"card": card, "params": params}

    def kuyruk_duraklat_toggle(self, t_id, is_paused):
        if t_id in self.task_controls:
            if is_paused:
                self.task_controls[t_id]["pause_event"].clear()
            else:
                self.task_controls[t_id]["pause_event"].set()

    def kuyruktan_cikar(self, t_id):
        if t_id in self.task_controls:
            self.task_controls[t_id]["cancel_flag"] = True
            self.task_controls[t_id]["pause_event"].set()
        if t_id in self.kuyruk_kartlari:
            self.kuyruk_kartlari[t_id]["card"].destroy()
            del self.kuyruk_kartlari[t_id]
        if not self.kuyruk_kartlari:
            self.kuyruk_alani.pack_forget()
            self.lbl_indir_listesi_baslik.pack_forget()

    def format_byte(self, bayt):
        if bayt >= 1024**3:
            return f"{bayt / (1024**3):.2f} GB"
        return f"{bayt / (1024**2):.1f} MB"

    def artik_dosyalari_supur(self, klasor, t_id):
        time.sleep(1.0)
        desenler = [
            os.path.join(klasor, f"*RAW_T{t_id}.*"),
            os.path.join(klasor, f"concat_{t_id}_*.txt")
        ]
        for d in desenler:
            for dosya in glob.glob(d):
                try:
                    if os.path.exists(dosya):
                        os.remove(dosya)
                except:
                    pass

    # --- İNDİRME İŞLEMCİSİ ---
    def tumunu_baslat(self):
        try:
            cookie_options(getattr(self, 'cookie_enabled', True), self.cookie_dosyasi)
        except ValueError as exc:
            messagebox.showwarning('Çerez ayarı', str(exc))
            return
        link = self.entry_url.get().strip()
        if not link and not self.kuyruk_kartlari:
            messagebox.showwarning("Bağlantı Eksik", "Lütfen bir link girin.")
            return

        if any(c.get('state') == 'running' for c in self.task_controls.values()):
            return
        if not self.kuyruk_kartlari:
            if self.formati_kuyruga_ekle() is False:
                return
        pending = [(t, item) for t, item in self.kuyruk_kartlari.items()
                   if self.task_controls[t].get('state') not in ('running', 'completed')]
        if not pending:
            return
        if any(not (item['params'].get('playlist_url') or item['params'].get('link') or link) for _, item in pending):
            messagebox.showwarning('Bağlantı eksik', 'Kuyruktaki iş için bir bağlantı girin.')
            return

        self.btn_tumunu_baslat.configure(state="disabled")
        self.btn_format_ekle.configure(state="disabled")

        for t_id, item in pending:
            self.task_controls[t_id]['state'] = 'running'
            p = item["params"].copy()
            p["link"] = p.get("playlist_url") or p.get("link") or link
            card = item["card"]
            threading.Thread(target=self.tekil_indirici, args=(t_id, p, card), daemon=True).start()

    def tekil_indirici(self, t_id, p, card):
        from download_codecs import download_command
        from codec_options import verify_codecs
        custom=p.get('download_codecs') if p['tur']=='Video (Görüntü + Ses)' else None
        v_sec = p["v_secim"]
        hedef_v_ext = "mov" if "MOV" in v_sec else ("mp4" if "MP4" in v_sec else ("mkv" if "MKV" in v_sec else "webm"))
        if custom:hedef_v_ext=custom["container"].lower()
        a_ext = "wav" if "WAV" in p["a_secim"] else ("flac" if "FLAC" in p["a_secim"] else ("mp3" if "MP3" in p["a_secim"] else "aac"))

        sablon = os.path.join(p["klasor"], f"%(title).130B_RAW_T{t_id}.%(ext)s")
        baslangic_zamani = time.time()
        son_ui_guncelleme = [0.0]

        ctrl = self.task_controls.get(t_id, {"pause_event": threading.Event(), "cancel_flag": False})
        if "pause_event" in ctrl:
            ctrl["pause_event"].set()

        def hook(d):
            if ctrl.get("cancel_flag", False):
                raise Exception("İşlem kullanıcı tarafından iptal edildi.")

            if "pause_event" in ctrl:
                ctrl["pause_event"].wait()

            if d['status'] == 'downloading':
                simdi = time.time()
                toplam = d.get('total_bytes') or d.get('total_bytes_estimate') or 0
                indirilen = d.get('downloaded_bytes', 0)
                yuzde = (indirilen / toplam) if toplam > 0 else 0

                if simdi - son_ui_guncelleme[0] >= 0.3:
                    son_ui_guncelleme[0] = simdi
                    hiz = d.get('speed') or 0

                    if hiz > 0 and toplam > indirilen:
                        kalan_bayt = toplam - indirilen
                        kalan_sn = max(1, int(kalan_bayt / hiz))
                        eta_str = dogal_sure_formati(kalan_sn)
                        hiz_str = f"{hiz / (1024*1024):.2f} MB/s"
                    else:
                        eta_str = "--"
                        hiz_str = "--"

                    card.guncelle(yuzde, "İndiriliyor...", hiz_str, eta_str, self.format_byte(indirilen), self.format_byte(toplam) if toplam > 0 else "--")

            elif d['status'] == 'finished':
                card.guncelle(1.0, "Birleştiriliyor...")

        ydl_opts = {
            'outtmpl': sablon,
            'ffmpeg_location': os.path.dirname(ffmpeg_yolunu_getir()) or None,
            'windowsfilenames': True,
            'noplaylist': False,
            'quiet': True,
            'no_warnings': True,
            'socket_timeout': 30,
            'progress_hooks': [hook],
            'ignoreerrors': False,
            'retries': 10,
            'http_headers': {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36',
            }
        }

        if getattr(self, 'cookie_enabled', True) and self.cookie_dosyasi and os.path.isfile(self.cookie_dosyasi):
            ydl_opts.update(cookie_options(True, self.cookie_dosyasi))

        if "Sadece Fotoğraf" in p["tur"]:
            ydl_opts.update({
                'skip_download': True,
                'writethumbnail': True,
                'postprocessors': [{'key': 'FFmpegThumbnailsConvertor', 'format': 'png'}]
            })
            beklenen_ext = "png"
        elif "Sadece Ses" in p["tur"]:
            post = {'key': 'FFmpegExtractAudio', 'preferredcodec': a_ext}
            if a_ext == "mp3":
                post['preferredquality'] = '320'
            ydl_opts.update({'format': 'bestaudio/best', 'postprocessors': [post]})
            beklenen_ext = a_ext
        else:
            ydl_opts.update({
                'format': video_selector(p["cozunurluk"]),
                'merge_output_format': 'mkv'
            })
            beklenen_ext = hedef_v_ext

        successful = False
        clipping_uyarilari = []
        ham_baslik_kayit = "Bilinmeyen Medya"
        try:
            if p['tur'] == 'Sadece Fotoğraf':
                from photo_download import download_photos
                def check_photo_cancel():
                    if ctrl.get('cancel_flag'):raise RuntimeError('İşlem kullanıcı tarafından iptal edildi.')
                    while not ctrl['pause_event'].wait(.2):
                        if ctrl.get('cancel_flag'):raise RuntimeError('İşlem kullanıcı tarafından iptal edildi.')
                def photo_saved(result):
                    self.gecmise_ekle(baslik=os.path.basename(result['path']), yol=result['path'],
                                     eylem='İndirildi', detaylar=f"{result['format']} | {result['width']}×{result['height']} | {result['bytes']} B", ayarlar=p)
                    if p.get('pixel_art'):
                        # Extra PNG copy; the original download is kept untouched.
                        from pixel_art_files import save_pixel_copy
                        copy = save_pixel_copy(result['path'], p['pixel_art'])
                        self.gecmise_ekle(baslik=os.path.basename(copy), yol=str(copy), eylem='İndirildi', detaylar='PNG | Pixel art', ayarlar=p)
                def select_images(items, fetch):
                    from image_selection import ImageSelection
                    ready=threading.Event(); result=[]
                    def done(value):result.append(value);ready.set()
                    def show():
                        if ctrl.get('cancel_flag'):done(None);return
                        transform=None
                        if p.get('pixel_art'):
                            from pixel_art_files import thumbnail_transform
                            transform=thumbnail_transform(p['pixel_art'])
                        self._image_selection=ImageSelection(self,items,fetch,done,transform=transform)
                    self.after(0,show)
                    while not ready.wait(.2):check_photo_cancel()
                    return result[0]
                photo_report = download_photos(p['link'], p['klasor'], ydl_opts, check_photo_cancel, photo_saved, select_images)
                total = str(sum(r['bytes'] for r in photo_report['outputs'])) + ' B'
                card.guncelle(1.0, 'İndirildi', indirilen=total, toplam=total)
                successful = True
                card.tamamlandi('İndirildi', basarili=True)
                return
            import yt_dlp
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(p["link"], download=True)
                if info:
                    if ctrl.get("cancel_flag", False):
                        raise Exception("İşlem kullanıcı tarafından iptal edildi.")

                    ham_baslik = info.get('title', 'İndirilen Medya')
                    ham_baslik_kayit = ham_baslik
                    temiz_baslik = dosya_adi_temizle(ham_baslik)
                    temiz_isim = ydl.prepare_filename(info)
                    dizin = os.path.dirname(temiz_isim)
                    base, _ = os.path.splitext(os.path.basename(temiz_isim))

                    ham_indirilen = os.path.join(dizin, f"{base}.mkv")
                    if not os.path.exists(ham_indirilen):
                        potansiyel = glob.glob(os.path.join(dizin, f"{base}.*"))
                        if potansiyel:
                            ham_indirilen = potansiyel[0]

                    cuts = list(p.get('cuts', []))
                    etiketler = [f"[{p['kalite_etiket']}]"]

                    norm_kullananlar = [c for c in cuts if c.get("norm")]
                    if len(norm_kullananlar) > 1:
                        etiketler.append("[Kesit Ses Ayarları]")
                    elif len(norm_kullananlar) == 1:
                        etiketler.append(f"[{ses_etiketi(norm_kullananlar[0])}]")
                    elif p.get('apply_norm'):
                        etiketler.append(f"[{ses_etiketi(p)}]")

                    if cuts:
                        etiketler.append(f"[{len(cuts)} Cut]" if len(cuts) > 1 else "[Cut]")

                    tum_etiket_str = " ".join(etiketler)
                    temiz_nihai_ad = dosya_adi_temizle(f"{temiz_baslik[:130]} {tum_etiket_str}").rstrip(" .")
                    nihai_ext = hedef_v_ext if 'Video' in p['tur'] else beklenen_ext
                    hedef_dosya_yolu = os.path.join(dizin, f"{temiz_nihai_ad}.{nihai_ext}")

                    sayac = 1
                    while os.path.exists(hedef_dosya_yolu):
                        hedef_dosya_yolu = os.path.join(dizin, f"{temiz_nihai_ad} ({sayac}).{nihai_ext}")
                        sayac += 1

                    # KESİTLERİN TEK ADIMDA FILTER_COMPLEX İLE KESİLMESİ VE İŞLENMESİ
                    if cuts and len(cuts) > 0 and os.path.exists(ham_indirilen):
                        card.guncelle(1.0, "Kesitler Filtreleniyor & Birleştiriliyor...")

                        filter_parts = []
                        v_inputs = []
                        a_inputs = []

                        kaynak_sure = float(info.get('duration') or 0)
                        for c_item in cuts:
                            if not 0 <= c_item['st'] < c_item['en'] or (kaynak_sure and c_item['en'] > kaynak_sure + 0.05):
                                raise ValueError('Kesit başlangıç/bitiş süresi kaynak sınırları dışında.')
                        ilk_zaman = min(c['st'] for c in cuts)
                        son_zaman = max(c['en'] for c in cuts)
                        for idx, c_item in enumerate(cuts):
                            st = c_item["st"] - ilk_zaman
                            en = c_item["en"] - ilk_zaman
                            if c_item.get('audio_mode') == 'gain' and float(c_item.get('gain_db', 0)) > 0:
                                gain = float(c_item['gain_db'])
                                peak = gain_clipping_olc(ham_indirilen, c_item['st'], c_item['en'], gain)
                                if peak >= 0:
                                    clipping_uyarilari.append(localization.tr(Message('Kesit {0}: korumasız {1} dB gain sonrası peak {2} dBFS. {3}', idx+1, format(gain, '+.1f'), format(peak, '.2f'), Message('Limiter açık; son çıktı ayrıca ölçülür.' if c_item.get('limiter') else 'Clipping riski; gain değiştirilmedi.'))))

                            filter_parts.append(f"[0:v]trim=start={st}:end={en},setpts=PTS-STARTPTS[v{idx}];")
                            v_inputs.append(f"[v{idx}]")

                            filter_parts.append(f"[0:a]atrim=start={st}:end={en},asetpts=PTS-STARTPTS[a_raw{idx}];")

                            audio_codec = custom['audio'] if custom else ('pcm_f32le' if 'Float PCM' in p['v_secim'] else 'aac')
                            filtre = ses_filtresi_olustur(c_item,codec=audio_codec) + ',' if c_item.get('norm') or c_item.get('audio_mode') == 'gain' else ''
                            filter_parts.append(f"[a_raw{idx}]{filtre}aformat=sample_rates=48000:channel_layouts=stereo[a{idx}];")


                            a_inputs.append(f"[a{idx}]")

                        n_cuts = len(cuts)
                        concat_str = "".join(f"{v_inputs[i]}{a_inputs[i]}" for i in range(n_cuts))
                        filter_parts.append(f"{concat_str}concat=n={n_cuts}:v=1:a=1[outv][outa]")

                        full_filter = "".join(filter_parts)

                        cmd_render = [
                            'ffmpeg', '-y',
                            '-ss', str(ilk_zaman), '-t', str(son_zaman-ilk_zaman),
                            '-i', ham_indirilen,
                            '-filter_complex', full_filter,
                            '-map', '[outv]', '-map', '[outa]',
                            '-c:v', 'libx264', '-crf', '18', '-preset', 'fast',
                            '-c:a', 'pcm_f32le' if 'Float PCM' in p['v_secim'] else 'aac', '-b:a', '320k', '-ar', '48000',
                            '-movflags', '+faststart'
                        ]
                        if nihai_ext == "mov":
                            cmd_render.extend(['-f', 'mov', '-strict', 'unofficial'])
                        cmd_render.append(hedef_dosya_yolu)

                        from audio_protection import run_protected
                        proc, err_output = run_protected(download_command(cmd_render,custom),gizli_subprocess_calistir,
                                      enabled=all(c.get('limiter') for c in cuts),label="Tek Adım Concat & Normalizasyon")
                        medya_ciktisini_dogrula(hedef_dosya_yolu, sum(c["en"]-c["st"] for c in cuts))
                        clipping_uyarilari.extend(gain_sonucunu_dogrula(ham_indirilen, hedef_dosya_yolu, cuts))

                        try:
                            if os.path.exists(ham_indirilen):
                                os.remove(ham_indirilen)
                        except:
                            pass

                        if not os.path.exists(hedef_dosya_yolu) or os.path.getsize(hedef_dosya_yolu) < 1024:
                            raise Exception("Kesitler birleştirilemedi. Hata: " + (err_output[-300:] if err_output else "Bilinmiyor"))

                    else:
                        if p.get('apply_norm') and os.path.exists(ham_indirilen):
                            card.guncelle(1.0, "Ses Normalizasyonu Yapılıyor...")
                            audio_codec = custom['audio'] if custom else ('pcm_f32le' if 'Float PCM' in p['v_secim'] else 'aac')
                            ses_filtresi = ses_filtresi_olustur(p,codec=audio_codec)
                            if p.get('audio_mode') == 'gain' and float(p.get('gain_db', 0)) > 0:
                                peak = gain_clipping_olc(ham_indirilen, 0, float(info['duration']), float(p['gain_db']))
                                if peak >= 0:
                                    clipping_uyarilari.append(localization.tr(Message('Gain sonrası peak {0} dBFS. Clipping riski; gain değiştirilmedi.', format(peak, '.2f'))))


                            cmd_full_norm = [
                                'ffmpeg', '-y', '-i', ham_indirilen,
                                '-c:v', 'copy',
                                '-af', ses_filtresi,
                                '-ar', '48000', '-ac', '2',
                                '-c:a', 'pcm_f32le' if 'Float PCM' in p['v_secim'] else 'aac', '-b:a', '320k',
                                '-movflags', '+faststart',
                                hedef_dosya_yolu
                            ]
                            from audio_protection import run_protected
                            run_protected(download_command(cmd_full_norm,custom),gizli_subprocess_calistir,
                                          enabled=bool(p.get('limiter')),label="Tam Normalizasyon")
                            medya_ciktisini_dogrula(hedef_dosya_yolu)
                            try:
                                if os.path.exists(ham_indirilen):
                                    os.remove(ham_indirilen)
                            except:
                                pass
                        else:
                            cmd_pak = [
                                'ffmpeg', '-y', '-i', ham_indirilen,
                                '-c:v', 'copy', '-c:a', 'copy',
                                '-movflags', '+faststart',
                                hedef_dosya_yolu
                            ]
                            gizli_subprocess_calistir(download_command(cmd_pak,custom), debug_label="Tam Paketleme")
                            medya_ciktisini_dogrula(hedef_dosya_yolu)
                            try:
                                if os.path.exists(ham_indirilen):
                                    os.remove(ham_indirilen)
                            except:
                                pass
                        tam_dosya = hedef_dosya_yolu

                    if custom:
                        verify_codecs(medya_ciktisini_dogrula(hedef_dosya_yolu),custom)
                        donusturme_decodunu_dogrula(hedef_dosya_yolu,hedef_dosya_yolu+'.decode.json')
                    if ctrl.get('cancel_flag'):raise RuntimeError('İşlem kullanıcı tarafından iptal edildi.')
                    if os.path.exists(hedef_dosya_yolu) and os.path.getsize(hedef_dosya_yolu) > 1024:
                        sure_sn = int(time.time() - baslangic_zamani)
                        islem_suresi = dogal_sure_formati(sure_sn)
                        dosya_boyutu = dosya_boyutu_getir(hedef_dosya_yolu)

                        self.gecmise_ekle(
                            baslik=f"{temiz_nihai_ad} ({nihai_ext.upper()})",
                            yol=hedef_dosya_yolu,
                            eylem="İndirildi",
                            detaylar=f"Tür: {nihai_ext.upper()} | Boyut: {dosya_boyutu} | Süre: {islem_suresi}" + (" | CLIPPING UYARISI: " + " ; ".join(clipping_uyarilari) if clipping_uyarilari else ""),
                            ayarlar=p
                        )
                        successful = True
                        card.tamamlandi("Tamamlandı — SES UYARISI" if clipping_uyarilari else "İndirildi", basarili=True)
                        if clipping_uyarilari:
                            uyari = "\n".join(clipping_uyarilari)
                            with open(hedef_dosya_yolu + '.audio-warning.txt', 'w', encoding='utf-8') as f:
                                f.write(uyari)
                            self.after(0, lambda text=uyari: messagebox.showwarning('Ses kazancı / clipping uyarısı', text))
                        threading.Thread(target=self.artik_dosyalari_supur, args=(p["klasor"], t_id), daemon=True).start()
                    else:
                        raise Exception("Nihai dosya oluşturulamadı.")

        except Exception as e:
            err_msg = str(e)
            sure_sn = int(time.time() - baslangic_zamani)
            islem_suresi = dogal_sure_formati(sure_sn)

            if "iptal edildi" in err_msg:
                card.tamamlandi("İptal Edildi", basarili=False)
            else:
                card.tamamlandi("Hata Oluştu", basarili=False)
                import site_support
                from web.download_errors import category as download_category
                key = site_support.message_key(download_category(e, p.get('link')))
                friendly = (site_support.rows(localization.language) or site_support.rows('en')).get(key)
                messagebox.showerror("İndirme Hatası", RawText(friendly) if friendly else Message('Hata detayı:\n{0}', e))

            self.gecmise_ekle(
                baslik=f"{dosya_adi_temizle(ham_baslik_kayit)}",
                yol="HATA_OLUSTU",
                eylem="İndirilemedi",
                detaylar=f"Hata: {err_msg[:60]} | Süre: {islem_suresi}",
                ayarlar=p
            )
        finally:
            ctrl['state'] = 'completed' if successful else 'failed'
            def restore_buttons():
                if not any(c.get('state') == 'running' for c in self.task_controls.values()):
                    self.btn_tumunu_baslat.configure(state="normal")
                    self.btn_format_ekle.configure(state="normal")
            self.after(0, restore_buttons)

    # --- DÖNÜŞTÜRÜCÜ & SIKIŞTIRICI İŞLEMLERİ ---
    def converter_format_degisti(self, fmt):
        if hasattr(self, 'codec_options'):
            from codec_options import FORMATS
            self.codec_options.set_context(self.combo_c_kategori.get(), fmt)
            if self.combo_c_kategori.get() == 'Video Dönüştür' and fmt in FORMATS:
                self.codec_options.pack(fill='x', padx=20, pady=4, after=self.combo_c_hedef_fmt)
            else:
                self.codec_options.pack_forget()
        if self.combo_c_kategori.get() == 'Görsel Formatı Değiştir' and fmt in ('JPG / JPEG', 'WEBP'):
            preferences = self.ayarlari_oku()
            value = preferences.get('webp_quality' if fmt == 'WEBP' else 'jpeg_quality', preferences.get('image_quality', 95))
            self.image_quality.delete(0, 'end'); self.image_quality.insert(0, str(value))

    def converter_kategori_degisti(self, secim):
        source = getattr(self, '_conversion_source', None)
        if source and secim not in source.categories:
            secim = source.categories[0]
            self.combo_c_kategori.set(secim)
        if hasattr(self, 'codec_options'):
            self.codec_options.set_context(secim, '')
            self.codec_options.pack_forget()
        if secim in ('Video Dönüştür', 'Ses Dönüştür', 'Videoyu Sese Dönüştür'):
            self.frame_sikistirma_box.pack(fill='x', padx=20, pady=(4, 12), after=self.combo_c_hedef_fmt)
        else:
            self.frame_sikistirma_box.pack_forget()
            self.chk_sikistir_aktif.set_state(False)
            self.frame_sikistirma_box.configure(fg_color=brand.SURFACE)
        self.convert_help.configure(text='')
        self.btn_donustur_baslat.configure(text='Dönüştürmeyi / Sıkıştırmayı Başlat')
        duration = self.get_source_duration(self.secili_donusturulecek_dosya) if getattr(self, 'secili_donusturulecek_dosya', None) else 0
        self.lbl_calc_info.configure(text=Message('Süre: {0} | Hesaplamaya hazır.', saniyeyi_zamana_cevir(duration)) if duration > 0 else 'Hesaplanan Değer: Süre bekleniyor...')
        if secim == 'Görsel Formatı Değiştir':
            self.image_options_frame.pack(fill='x', padx=20, pady=5, before=self.c_prog_bar)
        else:
            self.image_options_frame.pack_forget()
        if secim == "Video → Fotoğraf":
            self.combo_c_hedef_fmt.configure(values=["Kare seçimi → PNG / JPEG / WebP / TIFF"])
            self.combo_c_hedef_fmt.set("Kare seçimi → PNG / JPEG / WebP / TIFF")
            self.btn_donustur_baslat.configure(text='Kare seçimini aç')
            self.convert_help.configure(text='Yerel videodan kare seçin; indirme gerekmez.')
            return
        if secim == 'Belge Dönüştür (yerel Word)':
            from document_convert import available, supported_targets
            values = (supported_targets(getattr(self, 'secili_donusturulecek_dosya', '') or '') or ['DOCX / RTF / ODT kaynak seçin']) if available() else ['Yerel Word motoru bulunamadı']
            self.combo_c_hedef_fmt.configure(values=values); self.combo_c_hedef_fmt.set(values[0])
            self.convert_help.configure(text='DOCX / RTF / ODT kaynak • TXT biçimi kaybeder; ODT/HTML yerleşimi değişebilir.')
            return
        from conversion_formats import available as extra_formats
        if secim == "Video Dönüştür":
            # MP4 first: the most widely playable result (was MOV).
            self.combo_c_hedef_fmt.configure(values=["MP4 (Evrensel)", "MOV (QuickTime)", "MKV", "AVI", "WebM", "Apple ProRes 422 HQ", "DNxHR (Kurgu Master)", *extra_formats(secim)])
            self.combo_c_hedef_fmt.set("MP4 (Evrensel)")
            self.converter_format_degisti("MP4 (Evrensel)")
        elif secim == "Videoyu Sese Dönüştür":
            yeni_secenekler = ["MP3", "WAV", "WAV (32-bit float)", "AAC", "M4A", "FLAC", "OGG", "Opus", "AIFF", "ALAC", *extra_formats(secim)]
            self.combo_c_hedef_fmt.configure(values=yeni_secenekler)
            self.combo_c_hedef_fmt.set(yeni_secenekler[0])
        elif secim == "Ses Dönüştür":
            self.combo_c_hedef_fmt.configure(values=["MP3", "WAV", "WAV (32-bit float)", "FLAC", "AAC", "OGG", "Opus", "M4A", "AIFF", "ALAC", *extra_formats(secim)])
            self.combo_c_hedef_fmt.set("MP3")
        elif secim == "Görsel Formatı Değiştir":
            self.combo_c_hedef_fmt.configure(values=["PNG", "JPG / JPEG", "WEBP", "BMP", "TIFF", "ICO", *extra_formats(secim)])
            self.combo_c_hedef_fmt.set("PNG")
        elif secim == "Belge / Görsel -> PDF":
            self.combo_c_hedef_fmt.configure(values=["PDF Belgesi"])
            self.combo_c_hedef_fmt.set("PDF Belgesi")
        source = getattr(self, '_conversion_source', None)
        kind = {'Video Dönüştür':'video','Ses Dönüştür':'audio','Videoyu Sese Dönüştür':'audio','Görsel Formatı Değiştir':'photo'}.get(secim)
        if source and kind:
            values = [v for v in self.combo_c_hedef_fmt._source_values if v in (source.targets or {}).get(kind, [])]
            self.combo_c_hedef_fmt.configure(values=values)
            if not values:
                self.combo_c_hedef_fmt.set('');return
            self.combo_c_hedef_fmt.set(values[0])
        preference = {'Video Dönüştür':'convert_video', 'Ses Dönüştür':'convert_audio', 'Videoyu Sese Dönüştür':'convert_audio', 'Görsel Formatı Değiştir':'convert_image'}.get(secim)
        if preference:
            from settings_store import FORMAT_CHOICES
            value = self.ayarlari_oku().get(preference)
            from desktop_conversion_filter import preferred_target
            self.combo_c_hedef_fmt.set(preferred_target(self.combo_c_hedef_fmt._source_values, value))
        self.converter_format_degisti(self.combo_c_hedef_fmt.get())

    def donusturulecek_dosya_sec(self):
        if self.btn_donustur_baslat.cget('state') == 'disabled':return
        yol = filedialog.askopenfilename(title="Dosya Seçin")
        if yol:self.conversion_sources([yol])

    def conversion_sources(self, paths):
        if self.btn_donustur_baslat.cget('state') == 'disabled':return
        # Several files or a folder go to the batch queue instead of one-file conversion.
        if hasattr(self, 'open_batch_convert') and (len(paths) > 1 or (len(paths) == 1 and os.path.isdir(paths[0]))):
            from batch_convert import SUPPORTED_SUFFIXES
            expanded = []
            for path in paths:
                if os.path.isdir(path):
                    for folder, _dirs, files in os.walk(path):
                        expanded += [os.path.join(folder, f) for f in sorted(files) if os.path.splitext(f)[1].lower() in SUPPORTED_SUFFIXES]
                else:expanded.append(path)
            self.open_batch_convert(expanded);return
        from native_drop import single_path
        try:yol=single_path(paths)
        except (ValueError,OSError) as exc:
            messagebox.showwarning('Dosya seçimi',str(exc),parent=self);return
        # Source selection stays responsive; a newer selection supersedes this probe.
        generation = getattr(self, '_conversion_probe_generation', 0) + 1
        self._conversion_probe_generation = generation
        if not getattr(self, '_conversion_probe_pending', False):
            self._conversion_probe_status = self.lbl_c_durum._source_text.get('text', 'Hazır')
        self._conversion_probe_pending = True
        self.lbl_c_durum.configure(text='Analiz ediliyor…')
        result = queue.Queue()
        def details():
            # Preview shape, size line and duration: known when the page changes.
            for look in (getattr(self, 'inspect_size_source', None), self.get_source_duration):
                try:look and look(yol)
                except Exception:pass
        encoders = {}
        def encoder_choices():
            options = getattr(self, 'codec_options', None)
            if options is None or options.available:return
            try:
                from codec_options import capabilities
                encoders.update(capabilities())
            except Exception:pass   # the options panel asks again and shows why
        def probe():
            try:
                from desktop_conversion_filter import inspect_source
                side = threading.Thread(target=details, daemon=True);side.start()
                source = inspect_source(yol, ffprobe_yolunu_getir())
                if 'Video Dönüştür' in source.categories:encoder_choices()
                side.join(3)
                result.put((source, None))
            except Exception as exc:
                result.put((None, str(exc)))
        threading.Thread(target=probe, daemon=True).start()
        def ready():
            if generation != self._conversion_probe_generation:return
            try:source, error = result.get_nowait()
            except queue.Empty:self.after(40, ready);return
            self._conversion_probe_pending = False
            if error:
                self.lbl_c_durum.configure(text=self._conversion_probe_status)
                messagebox.showwarning('Dosya seçimi', error, parent=self);return
            def show():
                self.lbl_c_durum.configure(text=self._conversion_probe_status)
                if encoders and not self.codec_options.available:self.codec_options.available = encoders
                self._conversion_source = source
                self.combo_c_kategori.configure(values=list(source.categories))
                if self.combo_c_kategori.get() not in source.categories:
                    self.combo_c_kategori.set(source.categories[0])
                self._accept_conversion_source(yol)
                self.converter_kategori_degisti(self.combo_c_kategori.get())
                # What the periodic checks would add later, one by one.
                workspace = getattr(self, 'design_workspace', None)
                if workspace is not None:workspace.refresh_once()
                estimate = getattr(self, 'refresh_size_estimate', None)
                if estimate is not None:estimate()
            polish = getattr(self, 'ui_polish', None)
            if polish is not None and polish.ws.tab == 'convert':polish.frozen(show)
            else:show()
        self.after(40, ready)

    def _accept_conversion_source(self, yol):
        if yol and os.path.isfile(yol):
            self.secili_donusturulecek_dosya = yol
            categories = getattr(getattr(self, '_conversion_source', None), 'categories', ())
            if 'Video Dönüştür' in categories:
                from frame_extract import prepare_source
                self._frame_preparation=prepare_source(yol,ffmpeg_yolunu_getir(),ffprobe_yolunu_getir(),os.path.join(self.c_hedef_klasor,'frame-logs'))
            if 'Ses Dönüştür' in categories or 'Videoyu Sese Dönüştür' in categories:
                self.source_analysis_start(yol)
            else:
                self.source_analysis.cancel()
                self.source_integrated_lufs = None
                self.source_analysis_state = 'idle'
                self.source_lufs_label.configure(text=Message('Kaynak: {0}', '—'))
                self.update_computed_gain()
            self.lbl_secilen_dosya_adi.configure(text=os.path.basename(yol), text_color=brand.BRAND_BLUE)
            result=queue.Queue()
            threading.Thread(target=lambda:result.put(self.get_source_duration(yol)),daemon=True).start()
            def duration_ready():
                if self.secili_donusturulecek_dosya!=yol:return
                try:dur=result.get_nowait()
                except queue.Empty:self.after(40,duration_ready);return
                self.lbl_calc_info.configure(text=Message('Süre: {0} | Hesaplamaya hazır.', saniyeyi_zamana_cevir(dur)))
                self.on_size_entry_change()
            if yol in {key[0] for key in getattr(self,'_duration_cache',{})}:
                result.put(self.get_source_duration(yol));duration_ready()
            else:self.after(40,duration_ready)

            if self.combo_c_kategori.get() == 'Belge Dönüştür (yerel Word)':
                self.converter_kategori_degisti(self.combo_c_kategori.get())

    def donustur_islemini_baslat(self):
        if getattr(self, '_conversion_probe_pending', False):
            return
        if self.btn_donustur_baslat.cget('state') == 'disabled':
            return
        if not hasattr(self, 'secili_donusturulecek_dosya') or not self.secili_donusturulecek_dosya or not os.path.exists(self.secili_donusturulecek_dosya):
            messagebox.showwarning("Dosya Eksik", "Lütfen bir dosya seçin.")
            return

        kat = self.combo_c_kategori.get()
        fmt = self.combo_c_hedef_fmt.get()
        kaynak = self.secili_donusturulecek_dosya
        try:
            from desktop_conversion_filter import validate_source
            validate_source(getattr(self, '_conversion_source', None), kaynak, kat, fmt)
            if fmt not in self.combo_c_hedef_fmt._source_values:
                raise ValueError('Bu kaynak için geçersiz hedef format. Hedefi yeniden seçin.')
        except (ValueError, OSError) as exc:
            messagebox.showerror('Dönüştürme ayarı', str(exc), parent=self)
            return
        if kat == "Video → Fotoğraf":
            from frame_extract import FrameWindow
            FrameWindow(self, kaynak, self.c_hedef_klasor, ffmpeg_yolunu_getir(), ffprobe_yolunu_getir())
            return
        sikistir = bool(getattr(self.chk_sikistir_aktif, 'is_on', False))
        target_bitrate = self.entry_tbitrate.get().strip()
        try:
            if sikistir:
                sikistirma_ayarini_dogrula(kat, fmt, target_bitrate)
            if kat == 'Belge Dönüştür (yerel Word)':
                from document_convert import supported_targets, available
                if not available():
                    raise ValueError('Yerel Microsoft Word motoru bulunamadı. Belgeler çevrimiçi gönderilmez.')
                if fmt not in supported_targets(kaynak):
                    raise ValueError('Bu kaynak için doğrulanan belge hedefi yok. DOCX, RTF veya ODT kaynak seçin.')
        except ValueError as exc:
            messagebox.showerror('Dönüştürme ayarı', str(exc))
            return
        hedef_klasor = getattr(self, 'c_hedef_klasor', '') or os.path.dirname(kaynak)
        if not os.path.isdir(hedef_klasor):
            messagebox.showerror('Çıktı klasörü', 'Çıktı klasörü bulunamadı; kaynak klasörüne yazılmadı.')
            return

        self.btn_donustur_baslat.configure(state="disabled")
        self.c_prog_bar.set(0.0)
        self.lbl_c_durum.configure(text="İşleniyor...", text_color=brand.BRAND_BLUE)
        self.lbl_c_metrik.configure(text="%0 | Kalan: Hesaplanıyor...")

        options = None
        if kat == 'Video Dönüştür' and hasattr(self, 'codec_options'):
            try:
                selection = self.codec_options.snapshot()
                from codec_options import validate_compression
                validate_compression(selection,sikistir)
                options = {'encoder':selection} if selection else None
            except ValueError as exc:
                self.btn_donustur_baslat.configure(state='normal')
                messagebox.showerror('Dönüştürme ayarı', str(exc)); return
        if kat == 'Görsel Formatı Değiştir':
            try:
                quality = int(self.image_quality.get())
                size = tuple(map(int, self.image_size.get().lower().split('x'))) if self.image_size.get().strip() else None
                if not 1 <= quality <= 100 or (size and (len(size) != 2 or min(size) < 1)):
                    raise ValueError('Kalite 1–100; boyut genişlik x yükseklik olmalı.')
                options = dict(quality=quality,size=size,metadata=bool(self.image_metadata.get()),orientation=bool(self.image_orientation.get()),lossless=bool(self.image_lossless.get()),alpha=self.image_alpha.get())
            except ValueError as e:
                self.btn_donustur_baslat.configure(state='normal')
                messagebox.showerror('Görsel ayarı', str(e)); return
        if hasattr(self,"conversion_resize") and kat in ("Video Dönüştür","Görsel Formatı Değiştir"):
            try:
                options=options or {}
                options["resize"]=self.conversion_resize.snapshot()
            except ValueError as exc:
                self.btn_donustur_baslat.configure(state="normal")
                messagebox.showerror("Çözünürlük",str(exc));return
        pixel_art=getattr(self,'conversion_pixel_art',None)
        pixel_options=pixel_art.snapshot() if pixel_art is not None and kat=='Görsel Formatı Değiştir' else None
        if pixel_options:
            from modern_pixel_art import BUILTIN_FORMATS
            if fmt not in BUILTIN_FORMATS:
                self.btn_donustur_baslat.configure(state='normal')
                messagebox.showerror('Pixel art','Pixel art yalnız PNG, JPEG, WebP, BMP, TIFF ve ICO çıktısında kullanılabilir.');return
            options=options or {}
            options['pixel_art']=pixel_options
        # Puzzle cut lines (and an optional 3D-printer STL) on the same image output.
        puzzle_options=pixel_art.puzzle_snapshot() if pixel_art is not None and kat=='Görsel Formatı Değiştir' and hasattr(pixel_art,'puzzle_snapshot') else None
        if puzzle_options:
            from modern_pixel_art import BUILTIN_FORMATS
            if fmt not in BUILTIN_FORMATS:
                self.btn_donustur_baslat.configure(state='normal')
                messagebox.showerror('Puzzle çıktısı','Pixel art yalnız PNG, JPEG, WebP, BMP, TIFF ve ICO çıktısında kullanılabilir.');return
            options=options or {}
            options['puzzle']=puzzle_options
            stl=pixel_art.stl_snapshot()
            if stl:options['_stl']=stl
        self._convert_cancel_event.clear()
        self.btn_donustur_iptal.configure(state='normal' if kat in ('Video Dönüştür', 'Ses Dönüştür', 'Videoyu Sese Dönüştür', 'Görsel Formatı Değiştir') else 'disabled')
        threading.Thread(target=self.donustur_worker, args=(kaynak, kat, fmt, sikistir, target_bitrate, hedef_klasor, options), daemon=True).start()

    def donustur_islemini_iptal(self):
        self._convert_cancel_event.set()
        process = getattr(self, '_convert_process', None)
        try:
            if process is not None and process.poll() is None:
                process.terminate()
            self.btn_donustur_iptal.configure(state='disabled')
            self.lbl_c_durum.configure(text='İptal ediliyor…', text_color=brand.BRAND_ORANGE)
        except OSError as exc:
            messagebox.showwarning('İptal', Message('İşlem durdurulamadı; tekrar deneyebilirsiniz.\n{0}', exc))

    def donustur_worker(self, kaynak, kat, fmt, sikistir, target_bitrate, hedef_klasor="", options=None):
        # Tk state belongs to the main thread, including history rows.
        def ui(callback,*args,**kwargs):
            self.after(0,lambda:callback(*args,**kwargs))
        ad, _ = os.path.splitext(os.path.basename(kaynak))
        ad_temiz = dosya_adi_temizle(ad)
        islem_id = uuid.uuid4().hex[:8]
        cikis = ""
        format_degisti = False
        baslangic_zamani = time.time()

        try:
            if hedef_klasor and not os.path.isdir(hedef_klasor):
                raise ValueError('Çıktı klasörü bulunamadı; kaynak klasörüne yazılmadı.')
            dizin = hedef_klasor or os.path.dirname(kaynak)
            allowed = {
                'Video Dönüştür': ['MOV (QuickTime)','MP4 (Evrensel)','MKV','AVI','WebM','Apple ProRes 422 HQ','DNxHR (Kurgu Master)'],
                'Ses Dönüştür': ['MP3','WAV','WAV (32-bit float)','FLAC','AAC','OGG','Opus','M4A','AIFF','ALAC'],
                'Videoyu Sese Dönüştür': ['MP3','WAV','WAV (32-bit float)','FLAC','AAC','OGG','Opus','M4A','AIFF','ALAC'],
                'Görsel Formatı Değiştir': ['PNG','JPG / JPEG','WEBP','BMP','TIFF','ICO'],
                'Belge / Görsel -> PDF': ['PDF Belgesi'],
                'Belge Dönüştür (yerel Word)': ['PDF','DOCX','RTF','ODT','HTML','TXT']}
            from conversion_formats import available as extra_formats
            for extra_category in ('Video Dönüştür','Ses Dönüştür','Videoyu Sese Dönüştür','Görsel Formatı Değiştir'):
                allowed[extra_category]=allowed[extra_category]+extra_formats(extra_category)
            if kat not in allowed or fmt not in allowed[kat]:
                raise ValueError('Desteklenmeyen kategori/format birleşimi; dosya uzantısı değiştirilmedi.')
            from desktop_conversion_filter import inspect_source, validate_source
            validate_source(inspect_source(kaynak, ffprobe_yolunu_getir()), kaynak, kat, fmt)
            from desktop_quota import accept_source
            accept_source(kaynak)
            if sikistir:
                sikistirma_ayarini_dogrula(kat, fmt, target_bitrate)
            if options and options.get('encoder'):
                from codec_options import validate_compression
                validate_compression(options['encoder'],sikistir)
            toplam_sure = 0 if kat == 'Görsel Formatı Değiştir' else self.get_source_duration(kaynak)

            import conversion_formats
            extra_kind = conversion_formats.kind(fmt) if conversion_formats.is_extra(kat, fmt) else None
            if extra_kind == 'image':
                cikis = os.path.join(dizin, f"{ad_temiz}_{islem_id}_converted{conversion_formats.image_extension(fmt)}")
                quality = int((options or {}).get('quality', 75 if sikistir else 95))
                image_warnings = conversion_formats.convert_image(kaynak, cikis, fmt, ffmpeg_yolunu_getir(), quality)
                if image_warnings:
                    self.after(0, lambda text='\n'.join(localization.tr(w) for w in image_warnings): ui(messagebox.showwarning,'Görsel formatı bilgisi', text))
                ui(self.c_prog_bar.set,1.0)
                eylem_tipi = "Dönüştürüldü"
            elif extra_kind:
                # Extra FFmpeg targets run, decode and validate like the built-in ones below.
                cikis, cmd = conversion_formats.command(kat, fmt, kaynak, dizin, f"{ad_temiz}_{islem_id}", ffmpeg_yolunu_getir(),
                                                        compress=sikistir, target_kbps=target_bitrate)
            elif kat == 'Belge Dönüştür (yerel Word)':
                from document_convert import convert_document
                cikis = convert_document(kaynak, dizin, fmt)
            elif kat == "Görsel Formatı Değiştir":
                ext_map = {"PNG": ".png", "JPG / JPEG": ".jpg", "WEBP": ".webp", "BMP": ".bmp", "TIFF": ".tiff", "ICO": ".ico"}
                hedef_ext = ext_map.get(fmt, ".png")
                cikis = os.path.join(dizin, f"{ad_temiz}_{islem_id}_converted{hedef_ext}")
                from image_convert import convert_image
                image_warnings = convert_image(kaynak, cikis, fmt, sikistir, options)
                if image_warnings:
                    self.after(0, lambda text='\n'.join(localization.tr(w) for w in image_warnings): ui(messagebox.showwarning,'Görsel formatı bilgisi', text))
                ui(self.c_prog_bar.set,1.0)
                eylem_tipi = "Sıkıştırıldı" if sikistir else "Dönüştürüldü"

            elif kat == "Belge / Görsel -> PDF":
                cikis = os.path.join(dizin, f"{ad_temiz}_{islem_id}_converted.pdf")
                with Image.open(kaynak) as img:
                    if img.mode != "RGB":
                        img = img.convert("RGB")
                    img.save(cikis, "PDF", resolution=100.0)
                ui(self.c_prog_bar.set,1.0)
                eylem_tipi = "Dönüştürüldü"

            elif kat == "Videoyu Sese Dönüştür":
                ses_fmt = fmt.upper()
                ffmpeg_bin = ffmpeg_yolunu_getir()
                if ses_fmt.startswith("WAV"):
                    cikis = os.path.join(dizin, f"{ad_temiz}_{islem_id}_sese_cevrildi.wav")
                    cmd = [ffmpeg_bin, '-y', '-i', kaynak, '-vn', '-c:a', wav_codec_sec(kaynak, 'float' in fmt), cikis]
                elif ses_fmt in ('OPUS','M4A'):
                    cikis = os.path.join(dizin, f'{ad_temiz}_{islem_id}_converted.' + ses_fmt.lower())
                    cmd = [ffmpeg_bin, '-y', '-i', kaynak, '-vn', '-c:a', 'libopus' if ses_fmt=='OPUS' else 'aac', '-b:a', '192k', cikis]
                elif ses_fmt in ('AIFF','ALAC'):
                    from conversion_capabilities import AUDIO
                    ext, codec = AUDIO[ses_fmt]
                    cikis = os.path.join(dizin, f'{ad_temiz}_{islem_id}_converted.' + ext)
                    cmd = [ffmpeg_bin, '-y', '-i', kaynak, '-map', '0:a:0', '-vn', '-c:a', codec, cikis]
                elif ses_fmt == "FLAC":
                    cikis = os.path.join(dizin, f"{ad_temiz}_{islem_id}_sese_cevrildi.flac")
                    cmd = [ffmpeg_bin, '-y', '-i', kaynak, '-vn', '-c:a', 'flac', cikis]
                elif ses_fmt == "AAC":
                    cikis = os.path.join(dizin, f"{ad_temiz}_{islem_id}_sese_cevrildi.aac")
                    cmd = [ffmpeg_bin, '-y', '-i', kaynak, '-vn', '-c:a', 'aac', '-b:a', '320k', cikis]
                elif ses_fmt == "OGG":
                    cikis = os.path.join(dizin, f"{ad_temiz}_{islem_id}_sese_cevrildi.ogg")
                    cmd = [ffmpeg_bin, '-y', '-i', kaynak, '-vn', '-c:a', 'libvorbis', cikis]
                else:
                    cikis = os.path.join(dizin, f"{ad_temiz}_{islem_id}_sese_cevrildi.mp3")
                    cmd = [ffmpeg_bin, '-y', '-i', kaynak, '-vn', '-c:a', 'libmp3lame', '-b:a', '320k', cikis]

            else:
                ffmpeg_bin = ffmpeg_yolunu_getir()
                bitrate_arg = []
                if sikistir:
                    if target_bitrate and str(target_bitrate).isdigit():
                        br_val = int(target_bitrate)
                        max_br = int(br_val * 1.2)
                        buf_sz = int(br_val * 2)
                        bitrate_arg = ['-b:v', f"{br_val}k", '-maxrate', f"{max_br}k", '-bufsize', f"{buf_sz}k", '-preset', 'faster']
                    else:
                        bitrate_arg = ['-crf', '28', '-preset', 'faster', '-b:a', '128k']

                if kat == "Ses Dönüştür":
                    if fmt.startswith("WAV"):
                        cikis = os.path.join(dizin, f"{ad_temiz}_{islem_id}_converted.wav")
                        cmd = [ffmpeg_bin, '-y', '-i', kaynak, '-vn', '-c:a', wav_codec_sec(kaynak, 'float' in fmt), cikis]
                    elif fmt == 'Opus':
                        cikis = os.path.join(dizin, f'{ad_temiz}_{islem_id}_converted.opus')
                        cmd = [ffmpeg_bin, '-y', '-i', kaynak, '-vn', '-c:a', 'libopus', '-b:a', '192k', cikis]
                    elif fmt in ('AIFF','ALAC'):
                        from conversion_capabilities import AUDIO
                        ext, codec = AUDIO[fmt]
                        cikis = os.path.join(dizin, f'{ad_temiz}_{islem_id}_converted.' + ext)
                        cmd = [ffmpeg_bin, '-y', '-i', kaynak, '-map', '0:a:0', '-vn', '-c:a', codec, cikis]
                    elif fmt == "FLAC":
                        cikis = os.path.join(dizin, f"{ad_temiz}_{islem_id}_converted.flac")
                        cmd = [ffmpeg_bin, '-y', '-i', kaynak, '-vn', '-c:a', 'flac', cikis]
                    elif fmt == "MP3":
                        cikis = os.path.join(dizin, f"{ad_temiz}_{islem_id}_converted.mp3")
                        cmd = [ffmpeg_bin, '-y', '-i', kaynak, '-vn', '-c:a', 'libmp3lame', '-b:a', '320k', cikis]
                    elif fmt == "AAC":
                        cikis = os.path.join(dizin, f"{ad_temiz}_{islem_id}_converted.aac")
                        cmd = [ffmpeg_bin, '-y', '-i', kaynak, '-vn', '-c:a', 'aac', '-b:a', '320k', cikis]
                    elif fmt == "OGG":
                        cikis = os.path.join(dizin, f"{ad_temiz}_{islem_id}_converted.ogg")
                        cmd = [ffmpeg_bin, '-y', '-i', kaynak, '-vn', '-c:a', 'libvorbis', cikis]
                    else:
                        cikis = os.path.join(dizin, f"{ad_temiz}_{islem_id}_converted.m4a")
                        cmd = [ffmpeg_bin, '-y', '-i', kaynak, '-vn', '-c:a', 'aac', '-b:a', '320k', cikis]
                else:
                    if "ProRes" in fmt:
                        cikis = os.path.join(dizin, f"{ad_temiz}_{islem_id}_prores.mov")
                        cmd = [ffmpeg_bin, '-y', '-i', kaynak, '-c:v', 'prores_ks', '-profile:v', '3', '-c:a', 'pcm_s16le', cikis]
                    elif "DNxHR" in fmt:
                        cikis = os.path.join(dizin, f"{ad_temiz}_{islem_id}_dnxhr.mov")
                        # DNxHR is written as BT.709; convert untagged/BT.601 sources instead of only relabelling them.
                        cmd = [ffmpeg_bin, '-y', '-i', kaynak, '-c:v', 'dnxhd', '-profile:v', 'dnxhr_hq', '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv422p', '-colorspace', 'bt709', '-c:a', 'pcm_s16le', cikis]
                    elif "MOV" in fmt:
                        cikis = os.path.join(dizin, f"{ad_temiz}_{islem_id}_converted.mov")
                        if sikistir:
                            cmd = [ffmpeg_bin, '-y', '-i', kaynak, '-c:v', 'libx264', '-pix_fmt', 'yuv420p'] + bitrate_arg + ['-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-f', 'mov', cikis]
                        else:
                            cmd = [ffmpeg_bin, '-y', '-i', kaynak, '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'fast', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-f', 'mov', cikis]
                    elif "MP4" in fmt:
                        cikis = os.path.join(dizin, f"{ad_temiz}_{islem_id}_converted.mp4")
                        if sikistir:
                            cmd = [ffmpeg_bin, '-y', '-i', kaynak, '-c:v', 'libx264', '-pix_fmt', 'yuv420p'] + bitrate_arg + ['-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', cikis]
                        else:
                            cmd = [ffmpeg_bin, '-y', '-i', kaynak, '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'fast', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', cikis]
                    elif "MKV" in fmt:
                        cikis = os.path.join(dizin, f"{ad_temiz}_{islem_id}_converted.mkv")
                        if sikistir:
                            cmd = [ffmpeg_bin, '-y', '-i', kaynak, '-c:v', 'libx264'] + bitrate_arg + ['-c:a', 'copy', cikis]
                        else:
                            cmd = [ffmpeg_bin, '-y', '-i', kaynak, '-c:v', 'copy', '-c:a', 'copy', cikis]
                    elif "AVI" in fmt:
                        cikis = os.path.join(dizin, f"{ad_temiz}_{islem_id}_converted.avi")
                        cmd = [ffmpeg_bin, '-y', '-i', kaynak, '-c:v', 'mpeg4', '-vtag', 'xvid', '-q:v', '3', '-c:a', 'libmp3lame', cikis]
                    else:
                        cikis = os.path.join(dizin, f"{ad_temiz}_{islem_id}_converted.webm")
                        # Without -row-mt libvpx-vp9 encodes each frame on one core: 30 s of 1080p60
                        # took 94 s; with it and -cpu-used 4, 31 s (SSIM 0.9847 -> 0.9839, size +2 %).
                        cmd = [ffmpeg_bin, '-y', '-i', kaynak, '-c:v', 'libvpx-vp9', '-row-mt', '1', '-cpu-used', '4'] + bitrate_arg + ['-c:a', 'libopus', cikis]

            kaynak_uzanti = os.path.splitext(kaynak)[1].lower().replace('.', '')
            cikis_uzanti = os.path.splitext(cikis)[1].lower().replace('.', '')
            format_degisti = (kaynak_uzanti != cikis_uzanti)

            if 'cmd' in locals():
                if kat == 'Video Dönüştür' and options and options.get('encoder') and not extra_kind:
                    from codec_options import apply_codecs
                    cmd = apply_codecs(cmd, options['encoder'])
                if kat == 'Video Dönüştür' and options and options.get('resize') and not (extra_kind and ('-vf' in cmd or '-filter_complex' in cmd)):
                    from media_resize import apply_video_resize
                    source_metadata=medya_ciktisini_dogrula(kaynak)
                    source_video=next(s for s in source_metadata['streams'] if s['codec_type']=='video')
                    from media_validation import plain_geometry
                    if not plain_geometry(source_video):
                        raise ValueError('Ölçekleme için önce döndürülmüş/anamorfik kaynağı normalleştirin.')
                    cmd,resize_expected=apply_video_resize(cmd,source_video['width'],source_video['height'],options['resize'])
                elif kat == 'Video Dönüştür':
                    # 641x361 and similar: 4:2:0 encoders refuse odd sizes, so round down by one pixel.
                    odd_video=next((s for s in medya_ciktisini_dogrula(kaynak)['streams'] if s.get('codec_type')=='video'),{})
                    cmd=conversion_formats.even_dimensions(cmd,odd_video.get('width'),odd_video.get('height'))
                cancel_event = getattr(self, '_convert_cancel_event', None)
                if cancel_event and cancel_event.is_set():
                    raise DonusturmeIptal()
                startupinfo = hidden_startupinfo()
                # Fail before encoding when the target disk clearly cannot hold a source-sized output.
                media_failure.ensure_space(dizin, os.path.getsize(kaynak) if os.path.isfile(kaynak) else 0)

                process = subprocess.Popen(cmd, stderr=subprocess.PIPE, stdout=subprocess.DEVNULL, universal_newlines=True, encoding='utf-8', errors='ignore', startupinfo=startupinfo, creationflags=CREATE_NO_WINDOW)
                adopt(process)
                self._convert_process = process
                if cancel_event and cancel_event.is_set():
                    process.terminate()

                time_pattern = re.compile(r"time=(\d+):(\d+):(\d+\.\d+)")
                encode_start = time.time()
                stderr_lines = []
                while True:
                    line = process.stderr.readline()
                    stderr_lines.append(line)
                    if not line and process.poll() is not None:
                        break
                    match = time_pattern.search(line)
                    if match:
                        h, m, s = map(float, match.groups())
                        gecen_sn = h * 3600 + m * 60 + s
                        progress = min(1.0, gecen_sn / max(1.0, toplam_sure))
                        
                        elapsed = time.time() - encode_start
                        if progress > 0.02 and elapsed > 1.0:
                            toplam_tahmin = elapsed / progress
                            kalan_sn = max(0, int(toplam_tahmin - elapsed))
                            kalan_str = dogal_sure_formati(kalan_sn)
                        else:
                            kalan_str = "Hesaplanıyor..."

                        self.after(0, lambda p=progress, k=kalan_str: ui(self.c_prog_bar.set,p))
                        self.after(0, lambda p=progress, k=kalan_str: ui(self.lbl_c_metrik.configure,text=Message('%{0} | Kalan: {1}', int(p*100), k)))

                process.stderr.close()
                log_dir = os.path.join(dizin, 'conversion-logs'); os.makedirs(log_dir, exist_ok=True)
                log_path = os.path.join(log_dir, islem_id + '.json')
                with open(log_path, 'w', encoding='utf-8') as log:
                    json.dump({'command':cmd,'exit':process.returncode,'stderr':''.join(stderr_lines),'cancel_requested':bool(cancel_event and cancel_event.is_set())}, log, ensure_ascii=False, indent=2)
                if cancel_event and cancel_event.is_set():
                    raise DonusturmeIptal()
                if process.returncode != 0:
                    category = media_failure.classify(''.join(stderr_lines))
                    if category == 'storage_exhausted':
                        media_failure.remove_partial(cikis)  # free the space the unfinished file took
                    friendly = media_failure.user_message(category, log_path)
                    if friendly:
                        raise RuntimeError(localization.tr(friendly))
                    raise Exception(f'FFmpeg kod {process.returncode}. Günlük: {log_path}\n' + ''.join(stderr_lines)[-900:])
                output_metadata = medya_ciktisini_dogrula(cikis)
                if "resize_expected" in locals():
                    actual_video=next(s for s in output_metadata["streams"] if s["codec_type"]=="video")
                    if (actual_video["width"],actual_video["height"])!=resize_expected:raise ValueError("resize_output_mismatch")
                if kat == 'Video Dönüştür' and options and options.get('encoder') and not extra_kind:
                    from codec_options import verify_codecs
                    verify_codecs(output_metadata, options['encoder'])
                    with open(os.path.join(log_dir, islem_id + '-probe.json'), 'w', encoding='utf-8') as log:
                        json.dump({'requested':options['encoder'],'actual':output_metadata}, log, ensure_ascii=False, indent=2)
                def codec_of(kind):
                    return next((cmd[i + 1] for i in range(len(cmd) - 1) if cmd[i] == kind), None)
                donusturme_decodunu_dogrula(cikis, os.path.join(log_dir, islem_id + '-decode.json'),
                                           cancel_event, lambda p: setattr(self, '_convert_process', p),
                                           copied=codec_of('-c:v') == 'copy' and codec_of('-c:a') == 'copy')
                if cancel_event and cancel_event.is_set():
                    raise DonusturmeIptal()

            ui(self.c_prog_bar.set,1.0)
            ui(self.lbl_c_durum.configure,text="Tamamlandı!", text_color=brand.REORDER_GREEN)
            ui(self.lbl_c_metrik.configure,text="%100 | Hazır")

            sure_sn = int(time.time() - baslangic_zamani)
            islem_suresi = dogal_sure_formati(sure_sn)
            dosya_boyutu = dosya_boyutu_getir(cikis)
            uzanti = os.path.splitext(cikis)[1].upper().replace(".", "")

            if sikistir and format_degisti:
                eylem_tipi = "Sıkıştırıldı & Dönüştürüldü"
                isim_eki = " [Sıkıştırıldı & Dönüştürüldü]"
            elif sikistir:
                eylem_tipi = "Sıkıştırıldı"
                isim_eki = " [Sıkıştırıldı]"
            elif format_degisti:
                eylem_tipi = "Dönüştürüldü"
                isim_eki = " [Dönüştürüldü]"
            else:
                eylem_tipi = "İşlendi"
                isim_eki = ""

            from output_naming import output_name
            from media_publication import publish_reserved
            from pathlib import Path
            meta=locals().get('output_metadata',{})
            video=next((v for v in meta.get('streams',[]) if v.get('codec_type')=='video'),{})
            width,height=video.get('width'),video.get('height')
            if kat=='Görsel Formatı Değiştir':
                try:
                    with Image.open(cikis) as image:width,height=image.size
                except (OSError,ValueError):
                    # Formats Pillow cannot read (JPEG XL): size from FFprobe, also proving it decodes.
                    probed=next(s for s in medya_ciktisini_dogrula(cikis)['streams'] if s.get('codec_type')=='video')
                    width,height=probed.get('width'),probed.get('height')
            name=output_name(ad_temiz,width=width,height=height,duration=toplam_sure if toplam_sure>0 else None,codec=video.get('codec_name') or fmt)
            target=Path(dizin)/(name+'.'+uzanti.lower())
            with target.open('xb'):pass
            reserved=target.stat()
            try:publish_reserved(Path(cikis),target,getattr(self,'_convert_cancel_event',threading.Event()),{})
            except Exception:
                current=target.stat()
                if current.st_size==0 and (current.st_dev,current.st_ino)==(reserved.st_dev,reserved.st_ino):target.unlink()
                if getattr(self,'_convert_cancel_event',threading.Event()).is_set():raise DonusturmeIptal()
                raise
            cikis=str(target)
            self._convert_last_output=cikis

            ui(self.gecmise_ekle,
                baslik=f"{os.path.basename(cikis)}",
                yol=cikis,
                eylem=eylem_tipi,
                detaylar=f"Tür: {uzanti} | Boyut: {dosya_boyutu} | Süre: {islem_suresi}"
            )

            return {'path':cikis,'state':'completed'}

        except DonusturmeIptal:
            self.after(0, lambda: ui(self.c_prog_bar.set,0))
            self.after(0, lambda: ui(self.lbl_c_durum.configure,text='İptal edildi', text_color=brand.BRAND_ORANGE))
            self.after(0, lambda: ui(self.lbl_c_metrik.configure,text='Tamamlanmamış çıktı başarı olarak kaydedilmedi.'))
            ui(self.gecmise_ekle,baslik=ad_temiz, yol='HATA_OLUSTU', eylem='İptal Edildi', detaylar='Kullanıcı iptal etti; varsa kısmi çıktı inceleme için korundu.')
            return {'state':'interrupted'}
        except Exception as e:
            # This run's own temporary output (name carries islem_id) failed validation or encoding.
            if cikis and islem_id in os.path.basename(cikis) and os.path.isfile(cikis):
                try:os.remove(cikis)
                except OSError:pass
            ui(self.c_prog_bar.set,0)
            ui(self.lbl_c_durum.configure,text="Hata Oluştu!", text_color=brand.DANGER_RED)
            ui(self.lbl_c_metrik.configure,text="Başarısız")
            ui(messagebox.showerror,"Hata", Message('İşlem başarısız:\n{0}', e))

            sure_sn = int(time.time() - baslangic_zamani)
            islem_suresi = dogal_sure_formati(sure_sn)

            if sikistir and format_degisti:
                hata_eylemi = "Dönüştürülemedi & Sıkıştırılamadı"
            elif sikistir:
                hata_eylemi = "Sıkıştırılamadı"
            elif format_degisti:
                hata_eylemi = "Dönüştürülemedi"
            else:
                hata_eylemi = "İşlem Başarısız"

            ui(self.gecmise_ekle,
                baslik=f"{ad_temiz}",
                yol="HATA_OLUSTU",
                eylem=hata_eylemi,
                detaylar=f"Hata: {str(e)[:60]} | Süre: {islem_suresi}"
            )
            return {'state':'failed'}
        finally:
            self._convert_process = None
            self.after(0, lambda: self.btn_donustur_baslat.configure(state="normal"))
            if hasattr(self, 'btn_donustur_iptal'):
                self.after(0, lambda: self.btn_donustur_iptal.configure(state='disabled'))

    # --- GEÇMİŞ & ARŞİV PANELİ ---
    def gecmisi_oku(self):
        if not os.path.exists(HISTORY_FILE):
            return []
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            return []

    def gecmise_ekle(self, baslik, yol, eylem="İndirildi", detaylar="İşlem tamamlandı", ayarlar=None):
        simdi = datetime.now()
        kayit = {
            "title": baslik,
            "path": yol,
            "eylem": eylem,
            "detaylar": detaylar,
            "tarih": simdi.strftime("%d.%m.%Y"),
            "saat": simdi.strftime("%H:%M:%S"),
            "ayarlar": ayarlar or {}
        }
        def ekle(kayitlar):
            if yol != "HATA_OLUSTU":
                kayitlar = [k for k in kayitlar if k.get("path") != yol]
            return [kayit, *kayitlar][:60]
        try:
            update_history(HISTORY_FILE, ekle)
        except Exception as exc:
            hata = f"İşlem geçmişi kaydedilemedi. Mevcut geçmiş korundu.\n{exc}"
            self.after(0, lambda text=hata: messagebox.showwarning("Geçmiş", text))
        self.gecmisi_yedekle()
        self.after(0, self.gecmisi_yenile)

    def gecmis_yedek_yolu(self):
        from history_backup import backup_path
        return backup_path(HISTORY_FILE, preference_file('history.json', '.universal_downloader_history.json'))

    def gecmisi_geri_yukle(self, kaynak):
        """Merge a backup text file (or an old history.json) into the archive."""
        from history_backup import restore
        sonuc = restore(HISTORY_FILE, kaynak)
        self.gecmisi_yedekle()
        self.gecmisi_yenile()
        return sonuc

    def gecmisi_yedekle(self):
        """Copy new archive records into the never-shortened text backup."""
        from history_backup import sync
        try:
            sync(HISTORY_FILE, self.gecmis_yedek_yolu())
            self.gecmis_yedek_hatasi = None
        except (OSError, ValueError) as exc:
            self.gecmis_yedek_hatasi = str(exc)

    def on_ayara_geri_git(self, ayarlar):
        if not ayarlar:
            messagebox.showinfo("Bilgi", "Bu kayıtta geri yüklenebilecek ayar bulunamadı.")
            return

        self.sekme_degistir("indir")

        if ayarlar.get("link"):
            self.entry_url.delete(0, 'end')
            self.entry_url.insert(0, ayarlar["link"])
            self.url_degisti_algila()

        if ayarlar.get("cozunurluk"):
            self.combo_coz.set(ayarlar["cozunurluk"])
        if ayarlar.get("v_secim"):
            self.combo_vfmt.set(ayarlar["v_secim"])
        if ayarlar.get("a_secim"):
            self.combo_afmt.set(ayarlar["a_secim"])
        if ayarlar.get("tur"):
            self.combo_tur.set(ayarlar["tur"])
        self.download_media_changed()

        if ayarlar.get("cuts"):
            self.secili_kesitler = [dict(c) for c in ayarlar["cuts"]]
            self.kesit_listesini_guncelle()
        else:
            self.secili_kesitler.clear()
            self.kesit_listesini_guncelle()

        self.download_codecs.restore(ayarlar.get('download_codecs'))
        self.ses_ayarlarini_yukle(ayarlar)
        if not self.norm_panel_acik:
            self.toggle_norm_paneli()


        messagebox.showinfo("Ön Ayar Yüklendi", "Videonun tüm kesit ve ses ayarları indirme paneline başarıyla yüklendi.")

    def gecmisi_yenile(self):
        from library_panel import refresh
        refresh(self, ses_etiketi, dogal_sure_formati, saniyeyi_zamana_cevir)

    def arsiv_sekme_yukseklik_sifirla(self, scroll_widget):
        self.arsiv_sekme_yuksekligi = 110
        scroll_widget.configure(height=110)
        self.ayarlari_kaydet()

    def secilenleri_sil_onayli(self):
        silinecekler = [yol for yol, var in self.secili_ogeler.items() if var.get()]
        if not silinecekler:
            messagebox.showinfo("Seçim Yok", "Kaldırılacak kayıtları işaretleyin.")
            return

        if not messagebox.askyesno("Doğrulama", Message('Seçilen {0} kaydı silmek istiyor musunuz?', len(silinecekler))):
            return

        try:
            update_history(HISTORY_FILE, lambda rows: [k for k in rows if k.get("path") not in silinecekler])
        except Exception as exc:
            messagebox.showwarning("Geçmiş", Message('Geçmiş güncellenemedi; mevcut dosya korundu.\n{0}', exc))
        self.gecmisi_yenile()

if __name__ == "__main__":
    import crash_log
    crash_log.install('modern')
    app = ModernDownloaderStudio()
    crash_log.attach_tk(app)
    from window_reveal import reveal_when_settled
    reveal_when_settled(app)
    app.mainloop()
