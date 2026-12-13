"""Fixed offline checks of the canonical packaged UI and multi-output pipeline."""
def run(folder):
    import os,json,sys,subprocess,hashlib
    from pathlib import Path
    out=Path(folder).resolve();out.mkdir(parents=True,exist_ok=False)
    os.environ.update(LOCALAPPDATA=str(out/'local'),APPDATA=str(out/'roaming'))
    import StudioPro as studio
    studio.SETTINGS_FILE=str(out/'settings.json');studio.HISTORY_FILE=str(out/'history.json');studio.CLIPBOARD_AVAILABLE=False
    Path(studio.SETTINGS_FILE).write_text(json.dumps({'indir_klasor':str(out),'conv_klasor':str(out),'cookie_dosyasi':''}))
    from desktop_app import create_app
    from desktop_theme_control import ThemeButton
    from download_thumbnail_copy import LABELS
    from download_preferences import cookie_options
    import localization
    localization.set_language('tr')
    app=create_app(studio);errors=[];checks=[]
    app.report_callback_exception=lambda t,v,tb:errors.append(str(v))
    def inspect():
        try:
            p=app.public_url_panel
            assert app.state()=='normal' and app.winfo_ismapped()
            assert app.service_selected=='indir' and p.winfo_ismapped()
            assert isinstance(app.theme_switch,ThemeButton)
            assert [b.cget('text') for b in p.tab_buttons]==['Tamamı','Kesitler']
            assert not p.asset_buttons and p.outputs_ui.cover_box.cget('text')==LABELS['tr']
            assert any(w.cget('text')=='Video indir' for w,k in p.text_widgets if k=='title')
            marker=app.design_workspace.nav_markers['indir']
            assert (marker.cget('width'),marker.cget('height'))==(3,24)
            for fmt,var in p.outputs_ui.selected.items():var.set(fmt in ('MP3','WAV','MP4','MOV'))
            assert len(p.outputs_ui.snapshot())==4
            assert cookie_options(True,str(out/'missing-cookies.txt'))=={}
            checks.extend(['canonical default factory','scope-only UI','multiple formats','localized thumbnail','neutral rail 3x24','optional stale cookie'])
        except Exception as e:errors.append(repr(e))
        finally:app.quit()
    app.geometry('1300x880');app.after(1600,inspect)
    try:app.mainloop()
    finally:app.public_url_panel.close();app.destroy()
    assert not errors,errors
    from runtime_paths import media_engine
    from desktop_url_download import DesktopRenderer
    from native_download_queue import DownloadQueue
    from download_output_plan import build_plan
    from edit_engine import probe
    from PIL import Image
    source=out/'synthetic-source.mp4';cover=out/'synthetic-cover.png'
    subprocess.run([media_engine('ffmpeg'),'-v','error','-nostdin','-n','-f','lavfi','-i','color=s=64x64:r=10','-f','lavfi','-i','sine=sample_rate=48000','-t','6','-c:v','libx264','-c:a','aac',str(source)],check=True,capture_output=True)
    Image.new('RGB',(64,36),'red').save(cover)
    metadata=dict(duration=6,has_audio=True,_thumbnail=str(cover),formats=[dict(id='direct',width=64,height=64,fps=10,vcodec='h264',acodec='aac',bytes=source.stat().st_size)])
    values=dict(resolution=64,container='Auto',video_codec='Auto',audio_codec='Auto',fps=None)
    groups=[dict(name='Selected',time_cuts=[dict(start_seconds=1,end_seconds=2),dict(start_seconds=4,end_seconds=5)])]
    plan=build_plan(metadata,values,groups,[dict(format=f) for f in ('MP3','WAV','MP4','MOV','PNG')])
    queue=DownloadQueue(out/'queue');jid=queue.add(source,plan,out,thumbnail=cover)
    results=queue.run(jid,DesktopRenderer(),lambda row:None)
    assert len(results)==5
    for result in results[:4]:
        assert abs(float(probe(result['path'])['format']['duration'])-2)<.15
        subprocess.run([media_engine('ffmpeg'),'-v','error','-xerror','-i',result['path'],'-f','null','-'],check=True,capture_output=True)
    from app_version import VERSION
    (out/'results.json').write_text(json.dumps(dict(status='PASS',version=VERSION,frozen=bool(getattr(sys,'frozen',False)),checks=checks,selected_seconds=2,outputs=[dict(name=Path(r['path']).name,sha256=hashlib.sha256(Path(r['path']).read_bytes()).hexdigest()) for r in results],physical_clean_system='NOT_TESTED'),indent=2),encoding='utf-8')
