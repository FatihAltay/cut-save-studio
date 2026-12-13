"""Closed synthetic-media acceptance for the frozen source/aspect controls."""
def run(folder):
    import os,json,subprocess
    from pathlib import Path
    out=Path(folder).resolve();out.mkdir(parents=True,exist_ok=False)
    os.environ.update(LOCALAPPDATA=str(out/'local'),APPDATA=str(out/'roaming'),SCS_DEV_STATE_DIR=str(out/'state'))
    from runtime_paths import media_engine
    from media_resize import apply_video_resize,resolve_resize
    from web.limits import media_kind
    from edit_engine import capabilities
    def command(args):
        result=subprocess.run(args,capture_output=True,timeout=45,creationflags=0x08000000 if os.name=='nt' else 0)
        if result.returncode:raise RuntimeError('synthetic media command failed')
        return result.stdout
    ff=media_engine('ffmpeg');fp=media_engine('ffprobe');source=out/'source.mp4'
    command([ff,'-v','error','-f','lavfi','-i','testsrc2=s=320x180:r=30:d=1','-c:v','libx264',str(source)])
    metadata=media_kind(source,True);assert metadata['video_codec']=='h264' and metadata['container']=='MP4' and not metadata['has_audio']
    records=[]
    for mode in ('fit','pad','crop','stretch'):
        output=out/(mode+'.mp4');resize={'width':180,'height':180,'mode':mode}
        args,dims=apply_video_resize([ff,'-v','error','-i',str(source),'-c:v','libx264',str(output)],320,180,resize)
        command(args);data=json.loads(command([fp,'-v','error','-count_frames','-show_streams','-of','json',str(output)]));v=data['streams'][0]
        assert (v['width'],v['height'])==dims and int(v['nb_read_frames'])==30
        command([ff,'-v','error','-xerror','-i',str(output),'-f','null','-']);records.append({'mode':mode,'size':dims,'frames':30})
    from desktop_conversion_filter import inspect_source, AUDIO as AUDIO_CATEGORY
    from conversion_capabilities import AUDIO, available
    tone=out/'tone.mp3'
    command([ff,'-v','error','-f','lavfi','-i','sine=d=0.4','-c:a','libmp3lame',str(tone)])
    inspected=inspect_source(tone,fp)
    assert inspected.categories==(AUDIO_CATEGORY,) and set(inspected.targets)=={'audio'}
    assert set(media_kind(source,True)['allowed_targets'])=={'video'}
    for fmt in ('AIFF','ALAC'):
        assert fmt in available()['audio'] and fmt in inspected.targets['audio']
        ext,codec=AUDIO[fmt];output=out/(fmt.lower()+'.'+ext)
        command([ff,'-v','error','-i',str(tone),'-map','0:a:0','-vn','-c:a',codec,str(output)])
        command([ff,'-v','error','-xerror','-i',str(output),'-f','null','-'])
        meta=json.loads(command([fp,'-v','error','-show_streams','-of','json',str(output)]))
        assert [stream['codec_name'] for stream in meta['streams']]==[codec]
        records.append({'format':fmt,'codec':codec,'decode':'PASS'})
    import StudioPro
    (out/'state').mkdir(exist_ok=True)
    StudioPro.SETTINGS_FILE=str(out/'state/settings.json');StudioPro.HISTORY_FILE=str(out/'state/history.json')
    app=StudioPro.ModernDownloaderStudio();app.withdraw()
    try:
        app.codec_options.available=capabilities()
        app.combo_c_kategori.set('Video Dönüştür');app.converter_kategori_degisti('Video Dönüştür')
        controller=app.conversion_source_settings;app.conversion_source_metadata=metadata;controller.update(metadata,('synthetic',1,1))
        assert app.combo_c_hedef_fmt.get()=='MP4 (Evrensel)'
        app.conversion_resize.choose_ratio('1:1');app.conversion_resize.mode.set('Ortadan kırp');controller.capture()
        assert controller.overrides['resize']['mode']=='crop'
        controller.update(metadata,('synthetic',1,1));assert app.conversion_resize.snapshot()['mode']=='crop'
        controller.reset();assert app.conversion_resize.snapshot() is None
    finally:
        if app.panel_edit:app.panel_edit.shutdown()
        app.destroy()
    (out/'results.json').write_text(json.dumps({'status':'PASS','source_metadata':True,'native_preferences_isolated':True,'reset':True,'cases':records},indent=2))
