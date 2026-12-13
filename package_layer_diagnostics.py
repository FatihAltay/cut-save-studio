"""Fixed offline frozen Modern layer acceptance; no arbitrary scripts or media."""
def run(folder):
    """Own hidden Modern UI, real preview/export, restart and tamper checks."""
    import os,sys,time,json,importlib.util,subprocess,io,array,math
    from pathlib import Path
    ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
    out=Path(folder).resolve();out.mkdir(parents=True,exist_ok=False)
    os.environ.update(APPDATA=str(out/'roaming'),LOCALAPPDATA=str(out/'localappdata'),SCS_DEV_STATE_DIR=str(out/'state'))
    from runtime_paths import media_engine
    from PIL import Image
    ff=media_engine('ffmpeg');fp=media_engine('ffprobe')
    os.environ['PATH']=str(Path(ff).parent)+os.pathsep+os.environ.get('PATH','')
    def command(args):
     p=subprocess.run(args,capture_output=True,timeout=45);assert p.returncode==0,p.stderr.decode(errors='replace');return p.stdout
    command([ff,'-v','error','-f','lavfi','-i','color=blue:s=320x180:r=30:d=2','-f','lavfi','-i','sine=f=440:r=48000:d=2','-c:v','libx264','-c:a','aac',str(out/'base.mp4')])
    command([ff,'-v','error','-f','lavfi','-i','sine=f=880:r=48000:d=2','-af','volume=8','-c:a','pcm_s16le',str(out/'music.wav')])
    logo=Image.new('RGBA',(100,100),(0,255,0,255));logo.paste((0,0,0,0),(0,0,30,30));logo.save(out/'logo.png')
    import StudioPro
    (out/'state').mkdir(exist_ok=True)
    StudioPro.SETTINGS_FILE=str(out/'state/settings.json');StudioPro.HISTORY_FILE=str(out/'state/history.json')
    from StudioPro import ModernDownloaderStudio
    app=ModernDownloaderStudio();app.withdraw();errors=[];app.report_callback_exception=lambda t,v,tb:errors.append(str(v));results={}
    def pump(until,seconds=45):
     end=time.monotonic()+seconds
     while time.monotonic()<end:
      app.update()
      if until():return
      time.sleep(.02)
     raise AssertionError('UI timeout: '+str(panel.status.cget('text'))+' / '+str(panel.result.cget('text')))
    def fill(entry,value):entry.delete(0,'end');entry.insert(0,str(value))
    def verify(path):
     command([ff,'-v','error','-xerror','-i',str(path),'-f','null','-'])
     meta=json.loads(command([fp,'-v','error','-count_frames','-show_streams','-of','json',str(path)]))
     assert int(next(s for s in meta['streams'] if s['codec_type']=='video')['nb_read_frames'])==60
     for n,green in [(14,False),(15,True),(44,True),(45,False)]:
      im=Image.open(io.BytesIO(command([ff,'-v','error','-i',str(path),'-vf',f'select=eq(n\\,{n})','-frames:v','1','-f','image2pipe','-vcodec','png','-'])))
      r,g,b=im.getpixel((250,40))[:3];assert (g>180 and g>b*2)==green,(n,(r,g,b));im.save(out/f'{Path(path).stem}-frame-{n}.png')
     raw=array.array('f');raw.frombytes(command([ff,'-v','error','-i',str(path),'-vn','-ac','1','-ar','48000','-f','f32le','-']))
     def amp(f,a,b):
      part=raw[int(a*48000):int(b*48000)];return 2*abs(sum(x*complex(math.cos(2*math.pi*f*i/48000),math.sin(2*math.pi*f*i/48000)) for i,x in enumerate(part)))/len(part)
     assert amp(880,.7,1.2)>amp(440,.7,1.2)*5
     assert amp(880,.1,.4)<.002 and amp(880,1.6,1.9)<.002
     assert amp(880,.5,.53)<amp(880,.7,.73)*.5 and amp(880,1.47,1.5)<amp(880,.7,.73)*.5
     return {'frames':60,'timing_frames':[15,44],'audio_start':.5,'audio_end':1.5,'decode_exit':0}
    try:
     from edit_models import EditClip
     from edit_engine import EditRenderer,RenderCancelled
     from local_edit_queue import LocalEditQueue
     app.sekme_degistir('edit');app.update()
     assert app.panel_edit is None, 'Retired editor must not be reachable'
     assert not app.f_nav_edit.winfo_manager(), 'Retired editor navigation visible'
     assert str(app.btn_nav_edit.cget('state')) == 'disabled'
     assert not hasattr(app, 'open_web_project'), 'Retired project handoff exposed'
     assert not hasattr(app, 'project_handoff_button')
     # Explicit diagnostic-only archived UI; not reachable from product navigation.
     from edit_panel import EditPanel
     panel=EditPanel(app);app.panel_edit=panel;panel.durable_queue=LocalEditQueue(out/'queue')
     panel.add_sources([str(out/'base.mp4')]);pump(lambda:bool(panel.records) and all(r.get('model') for r in panel.records.values()))
     sid=next(iter(panel.records));panel.clips=[EditClip(sid,0,60)];panel.refresh_sequence()
     panel.open_layers();dialog=panel.layer_dialog
     dialog.choose('visual',str(out/'logo.png'));dialog.choose('music',str(out/'music.wav'))
     for key,values in {'visual':{'start':.5,'duration':1,'source_start':0,'x':50,'y':0,'width':50,'height':50},'music':{'start':.5,'duration':1,'source_start':.2,'gain_db':0,'fade_in':.1,'fade_out':.1}}.items():
      for field,value in values.items():fill(dialog.fields[key,field],value)
     fill(dialog.gain,-20);dialog.apply_button.invoke();dialog.apply_button.invoke();pump(lambda:not panel.busy)
     assert panel.native_layers and panel.native_layers.music,str(dialog.status.cget('text'))
     assert panel.native_layers.visual.start==.5 and panel.native_layers.music.gain_db==0
     dialog.close();panel.open_layers();dialog=panel.layer_dialog;fill(dialog.gain,-50);dialog.close();assert panel.native_layers.source_gain_db==-20
     # Real existing libVLC preview, not a substitute UI.
     panel.play_sequence();pump(lambda:not panel.proxy_busy)
     assert panel.player and panel.player.path,str(panel.status.cget('text'))
     preview=Path(panel.player.path);results['preview']=verify(preview)
     pump(lambda:panel.player.tick()>.05,10);panel.player.player.set_pause(1);results['libvlc_playback']=True
     panel.export(str(out));panel.export(str(out));pump(lambda:not panel.busy)
     outputs=list(out.glob('CSS_*.mp4'));assert len(outputs)==1,str(panel.result.cget('text'))
     results['export']=verify(outputs[0]);assert len(list((out/'queue').glob('*.json')))==1
     # Same plan survives a fresh queue object and interruption, with no partial reuse.
     queue=LocalEditQueue(out/'restart-queue');jid=queue.add(panel.plan(),out);cancelled=EditRenderer();cancelled.cancel()
     try:queue.run(jid,cancelled,lambda p:None)
     except RenderCancelled:pass
     else:raise AssertionError('cancel ignored')
     assert LocalEditQueue(out/'restart-queue').pending()[0]['state']=='interrupted'
     resumed=LocalEditQueue(out/'restart-queue').run(jid,EditRenderer(),lambda p:None);results['restart']=verify(resumed['path'])
     # Real UI cancellation signal is wired to a real rendering worker.
     panel.clips=[EditClip(sid,0,60)]*30;panel.refresh_sequence();panel.layer_canvas=(1920,1080)
     before=set(out.glob('CSS_*.mp4'));panel.export(str(out));pump(lambda:bool(panel.renderer.process),20);panel.cancel();pump(lambda:not panel.busy)
     assert set(out.glob('CSS_*.mp4'))==before,'cancelled output published'
     assert any(r['state']=='interrupted' for r in panel.durable_queue.pending());results['ui_cancel']=True
     panel.clips=[EditClip(sid,0,60)];panel.layer_canvas=None;panel.refresh_sequence()
     tamper=LocalEditQueue(out/'tamper-queue');jid=tamper.add(panel.plan(),out)
     with (out/'music.wav').open('ab') as f:f.write(b'x')
     try:tamper.run(jid,EditRenderer(),lambda p:None)
     except ValueError as exc:assert str(exc)=='queue_layer_source_changed'
     else:raise AssertionError('tampered audio accepted')
     results['tamper_rejected']=True;assert not errors,errors
     results.update(status='PASS',retired_editor_unreachable=True,archived_engine_diagnostic=True,hidden_tk=True,repeated_apply_export=True,dialog_back=True,errors=errors)
     (out/'results.json').write_text(json.dumps(results,indent=2))
    finally:
     if app.panel_edit:app.panel_edit.shutdown()
     app.destroy()
