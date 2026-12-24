"""Modern conversion summary; the frozen Classic entry is not patched."""
from pathlib import Path
import threading
import localized_widgets as ctk
from localization import RawText
from size_estimate import estimate,describe
def install(app):
    label=ctk.CTkLabel(app.panel_convert,text='',anchor='w',justify='left',wraplength=580)
    app.native_size_summary=label
    label.pack(before=app.btn_donustur_baslat,fill='x',padx=20,pady=8)
    cache={};pending=set()
    def inspect(path,key):
        try:
            from web.limits import media_kind
            cache[key]=media_kind(path,True)
            if cache[key].get('kind')=='photo':
                from PIL import Image
                with Image.open(path) as im:cache[key].update(raw_width=im.width,raw_height=im.height)
        except Exception:cache[key]={}
        finally:pending.discard(key)
    def inspect_now(path):
        """Worker thread: the file's details are known before the page shows it."""
        stat=Path(path).stat();key=(str(Path(path)),stat.st_size,stat.st_mtime_ns)
        if key not in cache and key not in pending:pending.add(key);inspect(Path(path),key)
    app.inspect_size_source=inspect_now
    shown=[None]
    def show(text):
        # Every 600 ms: only a new text is drawn.
        if shown[0]!=text or str(label.cget('text'))!=str(text):shown[0]=text;label.configure(text=text)
    def refresh():
        if not app.winfo_exists():return
        try:
            path=Path(getattr(app,'secili_donusturulecek_dosya','') or '')
            if path.is_file():
                stat=path.stat();key=(str(path),stat.st_size,stat.st_mtime_ns)
                if key not in cache and key not in pending:
                    if len(cache)>16:cache.clear()
                    pending.add(key);threading.Thread(target=inspect,args=(path,key),daemon=True).start()
                meta=dict(cache.get(key,{}))
                if meta.get('kind')=='photo' and not app.image_orientation.get():
                    meta.update(width=meta.get('raw_width'),height=meta.get('raw_height'))
                app.conversion_source_metadata=meta
                if hasattr(app,"conversion_source_settings"):app.conversion_source_settings.update(meta,key)
                if hasattr(app,'conversion_resize'):
                    meta=dict(meta)
                    dims=app.conversion_resize.dimensions(meta)
                    if dims:meta.update(width=dims[0],height=dims[1])
                compressed=app.chk_sikistir_aktif.is_on
                rate=float(app.entry_tbitrate.get() or 0) if compressed else None
                fmt=app.combo_c_hedef_fmt.get()
                selection=app.codec_options.snapshot() if hasattr(app,'codec_options') and app.combo_c_kategori.get()=='Video Dönüştür' else None
                selection=selection or {}
                if selection and not compressed:rate=float(selection['video_bitrate']) if selection.get('video_bitrate') else None
                audio=int(selection.get('bitrate') or (128 if compressed else 0)) if meta.get('has_audio') else 0
                ac=selection.get('audio','AAC' if compressed else 'Profile')
                if ac.startswith('PCM'):audio=48000*2*(32 if '32' in ac else 16)/1000
                if fmt in ('AIFF','ALAC') and app.combo_c_kategori.get() in ('Ses Dönüştür','Videoyu Sese Dönüştür'):
                    ac=fmt;rate=0
                    selection={'video':'','container':'M4A' if fmt=='ALAC' else 'AIFF'}
                    audio=int(meta.get('sample_rate') or 48000)*int(meta.get('channels') or 2)*16/1000 if fmt=='AIFF' else 0
                value=estimate(float(meta.get('duration') or 0),rate,audio,container=selection.get('container',fmt),video_codec=selection.get('video','H.264' if compressed else 'Kalite profili / quality profile'),audio_codec=ac,width=meta.get('width'),height=meta.get('height'),fps=meta.get('fps'))
                if meta.get('has_audio') and not audio:
                    value.update(low=None,high=None,audio_kbps='otomatik / automatic')
                line=describe(value)
                if meta.get('kind')=='photo':
                    line=f"{fmt} · {meta.get('width')} × {meta.get('height')} · kalite {app.image_quality.get()}\nDosya boyutu içerik ve formata bağlıdır; önceden kesin sayı verilemez."
                show(RawText(line))
            else:show('')
        except (ValueError,OSError):show(RawText('Boyut belirsiz: geçerli kaynak ve bitrate gerekli.'))
    app.refresh_size_estimate=refresh
    def tick():
        if not app.winfo_exists():return
        refresh();app.after(600,tick)
    app.after(600,tick)
