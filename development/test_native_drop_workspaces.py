"""Real hidden Tk app; generated media; drop callbacks, not an Explorer gesture."""
import os,sys,time,json,hashlib,importlib.util,subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
out=ROOT/'development/test-outputs'/('native-drops-'+str(time.time_ns()));out.mkdir(parents=True)
os.environ.update(LOCALAPPDATA=str(out/'local'),APPDATA=str(out/'roaming'),SCS_DEV_STATE_DIR=str(out/'state'))
from PIL import Image
from runtime_paths import media_engine
media=out/'Türkçe kaynaklar';media.mkdir()
photo=media/'iki boşluk Türkçe.png';Image.new('RGB',(64,64),'blue').save(photo)
music=out/'music.wav';subprocess.run([media_engine('ffmpeg'),'-v','error','-f','lavfi','-i','sine=duration=1','-c:a','pcm_s16le',str(music)],check=True,capture_output=True)
bad=out/'bad.txt';bad.write_text('synthetic')
spec=importlib.util.spec_from_file_location('drop_launcher',ROOT/'development/run_dev.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
app=mod.studio.ModernDownloaderStudio();app.withdraw();errors=[];warnings=[]
app.report_callback_exception=lambda t,v,tb:errors.append(str(v))
def drop(handler,*paths):
    assert handler is not None,'native drop backend unavailable'
    handler.drop(SimpleNamespace(data=app.tk.call('list',*(str(p) for p in paths))))
    if handler is app.conversion_drop:
        pump(lambda:not getattr(app,'_conversion_probe_pending',False))
def pump(condition):
    until=time.monotonic()+30
    while time.monotonic()<until:
        app.update()
        if condition():return
        time.sleep(.02)
    raise AssertionError('UI preparation timed out: '+str({k:r.get('error') for k,r in getattr(app.panel_edit,'records',{}).items()})+' callbacks: '+str(errors))
try:
    with patch.object(mod.studio.messagebox,'showwarning',side_effect=lambda *a,**k:warnings.append(a)):
        app.combo_c_kategori.set('Görsel Formatı Değiştir');app.converter_kategori_degisti(app.combo_c_kategori.get())
        drop(app.conversion_drop,photo);assert Path(app.secili_donusturulecek_dosya)==photo
        with patch.object(mod.studio.filedialog,'askopenfilename',return_value=str(photo)):app.donusturulecek_dosya_sec()
        pump(lambda:not getattr(app,'_conversion_probe_pending',False))
        assert Path(app.secili_donusturulecek_dosya)==photo
        # An unusable file warns; several files or a folder go to the batch queue instead.
        batches=[];app.open_batch_convert=lambda paths:batches.append(list(paths))
        for paths in [(bad,),(photo,music),(out,)]:drop(app.conversion_drop,*paths)
        assert len(warnings)==1 and len(batches)==2 and Path(app.secili_donusturulecek_dosya)==photo,(warnings,batches)
        assert [Path(p) for p in batches[0]]==[photo,music] and Path(music) in [Path(p) for p in batches[1]]
        app.btn_donustur_baslat.configure(state='disabled');drop(app.conversion_drop,music)
        assert len(warnings)==1 and len(batches)==2;app.btn_donustur_baslat.configure(state='normal')
        app.sekme_degistir('edit');app.update()
        assert app.panel_edit is None, 'Retired editor must not be reachable'
        assert not app.f_nav_edit.winfo_manager(), 'Retired editor navigation visible'
        assert str(app.btn_nav_edit.cget('state')) == 'disabled'
        assert not hasattr(app, 'open_web_project'), 'Retired project handoff exposed'
        assert not hasattr(app, 'project_handoff_button')
        # Explicit diagnostic-only archived UI; not reachable from product navigation.
        from edit_panel import EditPanel
        panel=EditPanel(app);app.panel_edit=panel
        drop(panel.file_drop,photo,photo);pump(lambda:bool(panel.records) and all(r['model'] for r in panel.records.values()))
        assert len(panel.records)==1
        drop(panel.file_drop,photo);assert len(panel.records)==1
        panel.busy=True;drop(panel.file_drop,bad);panel.busy=False;assert len(warnings)==1
        from native_layers import LayerDialog
        layers=LayerDialog(panel);layers.withdraw()
        drop(layers.file_drops[0],photo);drop(layers.file_drops[1],music)
        assert Path(layers.paths['visual'])==photo and Path(layers.paths['music'])==music
        drop(layers.file_drops[1],photo);assert Path(layers.paths['music'])==music
        drop(layers.file_drops[0],photo,music);assert 'one file' in layers.status.cget('text')
        layers.close()
        from native_project_handoff import ProjectHandoffDialog
        from portable_project import FORMAT,VERSION,dumps
        recipe={'kind':'photo','format':'PNG','compression':'none'}
        manifest={'format':FORMAT,'version':VERSION,'operation':'convert','media':'relink-originals','name':'Drop test','settings':recipe,'items':[{'id':'a'*32,'name':photo.name,'size':photo.stat().st_size,'sha256':hashlib.sha256(photo.read_bytes()).hexdigest(),'settings':recipe,'source_properties':{}}]}
        project=out/'test.cssproject.json';project.write_text(dumps(manifest),encoding='utf-8')
        dialog=ProjectHandoffDialog(app);dialog.withdraw();drop(dialog.project_drop,project)
        assert dialog.manifest['name']=='Drop test'
        drop(dialog.sources_drop,photo,music);pump(lambda:not dialog.busy)
        assert dialog.bindings,'drop must use the original hash-verified relink path'
        previous=dialog.manifest;drop(dialog.project_drop,bad);assert dialog.manifest is previous
        dialog.close()
    assert not errors,errors
    (out/'results.json').write_text(json.dumps({'status':'PASS','retired_editor_unreachable':True,'archived_engine_diagnostic':True,'native_tkdnd_registration':True,'callback_delivery':True,'os_gesture':False,'conversion_picker_drop':True,'busy_invalid_multi':True,'editor_probe_dedup':True,'layers':True,'project_hash_relink':True},indent=2))
    print('PASS '+str(out))
finally:
    if getattr(app,'panel_edit',None):app.panel_edit.shutdown()
    app.destroy()
