"""Exercise the real no-argument entry; capture only this process's client window."""
import os, sys, json, ctypes, faulthandler
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
out=ROOT/'development/test-outputs/product-scope';out.mkdir(parents=True,exist_ok=True)
os.environ.update(LOCALAPPDATA=str(out/'local'),APPDATA=str(out/'roaming'),SCS_DEV_STATE_DIR=str(out/'state'))
import development.run_dev as dev
import desktop_app, desktop_entry
import customtkinter
from desktop_theme_control import ThemeButton
from desktop_workspace_colors import PALETTES
from PIL import ImageGrab
faulthandler.dump_traceback_later(240,exit=True)  # 15 cases; each tab switch settles under a still picture
factory=desktop_app.create_app
errors=[];rows=[];index=0
cases=[('indir',theme,width,height,scale) for scale in (1,1.25,1.5) for width,height in ((1300,880),(1050,720)) for theme in ('dark','light')]
cases += [('archive','dark',1300,880,1)]
cases += [('multi',theme,1300,880,1) for theme in ('dark','light')]
def create():
    app=factory(dev.studio)
    app.report_callback_exception=lambda t,v,tb:errors.append(str(v))
    def select():
        tab,theme,width,height,scale=cases[index]
        customtkinter.set_widget_scaling(scale);customtkinter.set_window_scaling(1)
        app.geometry(f'{width}x{height}+0+0');app.apply_theme(theme)
        app.sekme_degistir('indir' if tab in ('archive','multi') else tab)
        if tab=='multi':
            if app.library_visible:app.library_toggle.invoke()
            for fmt,var in app.public_url_panel.outputs_ui.selected.items():var.set(fmt in ('MP3','WAV','MP4','MOV'))
            app.public_url_panel.outputs_ui.layout()
        if tab=='archive' and not app.library_visible:app.library_toggle.invoke()
        app.after(1200,inspect)
    def inspect():
        global index
        try:
            tab,theme,width,height,scale=cases[index]
            assert isinstance(app.theme_switch,ThemeButton)
            assert not app._prototype_original_theme_switch.winfo_ismapped()
            workspace=app.design_workspace
            assert app.winfo_ismapped() and app.state()=='normal',(app.winfo_ismapped(),app.state(),app.wm_geometry(),app.attributes('-alpha'))
            marker=workspace.nav_markers['indir']
            print('STATE',tab,app.state(),app.winfo_ismapped(),app.service_selected,marker.place_info(),app.nav_frame.winfo_ismapped(),flush=True)
            if tab=='indir':
                assert marker.winfo_ismapped()
                assert (int(marker.cget('width')),int(marker.cget('height')))==(3,24)
                assert marker.cget('background')==PALETTES[theme]['text']
                assert marker.place_info()['x']=='0'
                button=app.public_url_panel.start_button
                assert button.cget('fg_color')==PALETTES[theme]['disabled' if button.cget('state')=='disabled' else 'action']
                panel=app.public_url_panel;group=panel.tab_buttons[0].master
                actual_scale=panel._get_widget_scaling()
                assert panel.shell.winfo_width()/actual_scale<=getattr(panel,'max_width',820)+2,(panel.winfo_width(),panel.shell.winfo_width(),actual_scale,panel.shell.pack_info(),panel._shell_fit)
                assert group.winfo_width()/actual_scale<=456, (group.winfo_width(),actual_scale,group.pack_info(),[(b.cget('width'),b.winfo_width()) for b in [*panel.tab_buttons,*panel.asset_buttons.values()]])
                body_left=panel.body.winfo_rootx();body_width=panel.body.winfo_width()
                assert abs((group.winfo_rootx()+group.winfo_width()/2)-(body_left+body_width/2))<5
                for mode_button in [*panel.tab_buttons,*panel.asset_buttons.values()]:
                    assert mode_button.winfo_width()/actual_scale<=222
                    assert mode_button.winfo_rootx()+mode_button.winfo_width()<=body_left+body_width+2
            user=ctypes.windll.user32
            hwnd=user.GetParent(app.winfo_id());pid=ctypes.c_ulong()
            user.GetWindowThreadProcessId(hwnd,ctypes.byref(pid));assert pid.value==os.getpid()
            shot=ImageGrab.grab(window=hwnd)
            filename=f'{index}-{tab}-{theme}-{width}-{scale}.png';shot.save(out/filename)
            rows.append(dict(tab=tab,theme=theme,width=width,widget_scale=scale,status='PASS',screenshot=filename,
                             nonblack=any(b>0 for a,b in shot.convert('RGB').getextrema())))
            index+=1
            if index<len(cases):select()
            else:stop()
        except Exception as exc:
            import traceback
            errors.append(traceback.format_exc());print('ERROR',errors[-1],flush=True);stop()
    def stop():
        # A quit during a transition's nested event loop is lost: ask until mainloop() returns.
        app.quit();app.after(50,stop)
    app.after(1200,select)
    original_loop=app.mainloop
    def loop():
        try:original_loop()
        finally:app.public_url_panel.close();app.destroy()
    app.mainloop=loop
    return app
with patch.object(desktop_app,'create_app',create),patch.object(sys,'argv',['CutSaveStudio.exe']):
    desktop_entry.main()
faulthandler.cancel_dump_traceback_later()
(out/'results.json').write_text(json.dumps(dict(status='FAIL' if errors else 'PASS',entry='desktop_entry.main without arguments',rows=rows,errors=errors,visual_acceptance='REVIEW_REQUIRED'),indent=2),encoding='utf-8')
assert not errors,errors
assert len(rows)==len(cases)
print('PRODUCT_STARTUP_PASS',len(rows),flush=True)
