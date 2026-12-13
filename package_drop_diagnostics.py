"""Closed synthetic drop checks for the frozen app; never controls Explorer."""
def run(folder):
    import os,time,json,hashlib,wave
    from pathlib import Path
    from types import SimpleNamespace
    out=Path(folder).resolve();out.mkdir(parents=True,exist_ok=False)
    os.environ.update(LOCALAPPDATA=str(out/'local'),APPDATA=str(out/'roaming'),SCS_DEV_STATE_DIR=str(out/'state'))
    media=out/'Türkçe kaynaklar';media.mkdir()
    from PIL import Image
    photo=media/'iki boşluk Türkçe.png';Image.new('RGB',(64,64),'blue').save(photo)
    music=media/'ses.wav'
    with wave.open(str(music),'wb') as stream:
        stream.setparams((1,2,48000,0,'NONE','not compressed'));stream.writeframes(b'\0\0'*48000)
    bad=media/'bad.txt';bad.write_text('synthetic')
    import StudioPro
    (out/'state').mkdir(exist_ok=True)
    StudioPro.SETTINGS_FILE=str(out/'state/settings.json');StudioPro.HISTORY_FILE=str(out/'state/history.json')
    app=StudioPro.ModernDownloaderStudio();app.withdraw();errors=[];warnings=[]
    app.report_callback_exception=lambda t,v,tb:errors.append(str(v))
    StudioPro.messagebox.showwarning=lambda *a,**k:warnings.append(str(a))
    StudioPro.messagebox.showerror=lambda *a,**k:errors.append(str(a))
    def drop(handler,*paths):
        if handler is None:raise RuntimeError('Packaged tkdnd backend unavailable')
        handler.drop(SimpleNamespace(data=app.tk.call('list',*(str(p) for p in paths))))
    def pump(condition):
        until=time.monotonic()+30
        while time.monotonic()<until:
            app.update()
            if condition():return
            time.sleep(.02)
        raise RuntimeError('Packaged drop preparation timed out')
    try:
        app.combo_c_kategori.set('Görsel Formatı Değiştir');app.converter_kategori_degisti(app.combo_c_kategori.get())
        drop(app.conversion_drop,photo)
        pump(lambda:not getattr(app,'_conversion_probe_pending',False))
        assert Path(app.secili_donusturulecek_dosya)==photo
        for paths in [(bad,),(photo,music),(media,)]:
            drop(app.conversion_drop,*paths)
            pump(lambda:not getattr(app,'_conversion_probe_pending',False))
        assert len(warnings)==3 and Path(app.secili_donusturulecek_dosya)==photo
        app.btn_donustur_baslat.configure(state='disabled');drop(app.conversion_drop,music)
        assert len(warnings)==3;app.btn_donustur_baslat.configure(state='normal')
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
        panel.busy=True;drop(panel.file_drop,bad);panel.busy=False;assert len(warnings)==3
        from native_layers import LayerDialog
        layers=LayerDialog(panel);layers.withdraw()
        drop(layers.file_drops[0],photo);drop(layers.file_drops[1],music)
        assert Path(layers.paths['visual'])==photo and Path(layers.paths['music'])==music
        drop(layers.file_drops[1],photo);assert Path(layers.paths['music'])==music
        layers.close()
        from native_project_handoff import ProjectHandoffDialog
        from portable_project import FORMAT,VERSION,dumps
        recipe={'kind':'photo','format':'PNG','compression':'none'}
        manifest={'format':FORMAT,'version':VERSION,'operation':'convert','media':'relink-originals','name':'Frozen drop test','settings':recipe,'items':[{'id':'a'*32,'name':photo.name,'size':photo.stat().st_size,'sha256':hashlib.sha256(photo.read_bytes()).hexdigest(),'settings':recipe,'source_properties':{}}]}
        project=out/'test.cssproject.json';project.write_text(dumps(manifest),encoding='utf-8')
        dialog=ProjectHandoffDialog(app);dialog.withdraw();drop(dialog.file_drop,project)
        assert dialog.manifest['name']=='Frozen drop test'
        drop(dialog.sources_drop,photo,music);pump(lambda:not dialog.busy);assert dialog.bindings
        dialog.close();assert not errors,errors
        (out/'results.json').write_text(json.dumps({'status':'PASS','retired_editor_unreachable':True,'archived_engine_diagnostic':True,'native_tkdnd':True,'unicode_space_path':True,'conversion':True,'editor_multi_probe':True,'layers':True,'project_hash_relink':True,'busy_invalid_guards':True,'physical_os_gesture':'NOT_TESTED'},indent=2))
    finally:
        if app.panel_edit:app.panel_edit.shutdown()
        app.destroy()
