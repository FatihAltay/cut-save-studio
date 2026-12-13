"""Closed scroll-position acceptance shared by source and frozen candidates."""
def run(folder):
    import os,json
    from pathlib import Path
    out=Path(folder).resolve();out.mkdir(parents=True,exist_ok=False)
    os.environ.update(LOCALAPPDATA=str(out/'local'),APPDATA=str(out/'roam'))
    from runtime_paths import media_engine
    os.environ['PATH']=str(Path(media_engine('ffmpeg')).parent)+os.pathsep+os.environ.get('PATH','')
    import StudioPro
    (out/'state').mkdir()
    StudioPro.SETTINGS_FILE=str(out/'state/settings.json')
    StudioPro.HISTORY_FILE=str(out/'state/history.json')
    StudioPro.CLIPBOARD_AVAILABLE=False
    from desktop_app import create_app
    app=create_app(StudioPro)
    app.title('Cut Save Studio - isolated scroll regression')
    # Keep the test window off the user's working area; it remains mapped with real Tk geometry.
    app.geometry('1100x720+10000+10000')
    errors=[]
    app.report_callback_exception=lambda kind,value,tb:errors.append(str(value))
    def pump(ms):
        app.after(ms,app.quit);app.mainloop()
    def top(canvas):
        return canvas.canvasy(0)
    def stable(canvas,expected,ms=1200):
        for _ in range(ms//100):
            pump(100)
            assert abs(top(canvas)-expected)<=1,(expected,top(canvas),canvas.bbox('all'))
    results=[]
    try:
        pump(1500)
        panel=app.public_url_panel
        for geometry in ('1100x720','1000x600'):
            app.geometry(geometry+'+10000+10000');pump(500)
            for var in panel.outputs_ui.selected.values():var.set(True)
            panel.outputs_ui.layout();pump(500)
            canvas=panel.body._parent_canvas
            canvas.yview_moveto(.4);pump(30);expected=top(canvas)
            assert expected>0
            # Multiple real 450ms refresh_source callbacks and 600ms size ticks.
            stable(canvas,expected,2400)
            results.append(geometry+' background refresh: PASS')
            panel.outputs_ui.boxes['MOV'].toggle();stable(canvas,expected)
            panel.outputs_ui.boxes['MOV'].toggle();stable(canvas,expected)
            results.append(geometry+' format deselect/select: PASS')
            menu=panel.outputs_ui.controls['MP4'][0]
            menu._dropdown_callback(menu.cget('values')[-1]);stable(canvas,expected)
            results.append(geometry+' codec selection: PASS')
            # Explicitly updating existing colors must not reset scroll-host geometry.
            for _ in range(3):app.design_workspace.colors.apply();stable(canvas,expected,200)
            results.append(geometry+' explicit color refresh: PASS')
            for theme in ('light','dark'):
                app.apply_theme(theme,initial=True);stable(canvas,expected)
            results.append(geometry+' theme changes: PASS')
        assert not errors,errors
        (out/'results.json').write_text(json.dumps({'status':'PASS','results':results,'callback_errors':errors},indent=2),encoding='utf-8')
    finally:
        app.destroy()
