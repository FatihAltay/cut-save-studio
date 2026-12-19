"""Real HWND screenshots, live pointer, locale/layout/state evidence."""
import os,sys,json,ctypes,importlib.util,time,unicodedata
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
out=ROOT/'development/design-evidence';out.mkdir(exist_ok=True)
os.environ.update(LOCALAPPDATA=str(out/'polish-local'),APPDATA=str(out/'polish-roaming'),SCS_DEV_STATE_DIR=str(out/'polish-state'))
spec=importlib.util.spec_from_file_location('launcher',ROOT/'development/run_dev.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
from desktop_preview_bootstrap import create_app
from desktop_design_preview import install
from desktop_download_copy import CATALOGS,MISSING,lookup
from desktop_workspace_colors import PALETTES
from PIL import ImageGrab
import localization as loc
import localized_widgets as ctk
app=create_app(mod.studio);errors=[];app.report_callback_exception=lambda t,v,tb:errors.append(str(v));install(app);w=app.design_workspace;panel=app.public_url_panel
def pump(ms=180):app.after(ms,app.quit);app.mainloop()
def shot(name):
 pump(120);hwnd=ctypes.windll.user32.GetParent(app.winfo_id());ctypes.windll.user32.RedrawWindow(hwnd,None,None,0x185);pump(40);ImageGrab.grab(window=hwnd).save(out/name)
def rect(widget):return [widget.winfo_rootx()-app.winfo_rootx(),widget.winfo_rooty()-app.winfo_rooty(),widget.winfo_width(),widget.winfo_height()]
report={'locales':{},'overflow':[],'errors':errors,'limitations':['Translations are drafts, not reviewed by native speakers','No remote download or player runtime was exercised','No screen-reader or physical Explorer drag audit']}
try:
 pump(600);app.state('normal');app.geometry('1050x720+20+20');pump()
 for code in loc.LANGUAGES:
  if os.environ.get('SCS_QUICK_CHECK') and code!='tr':continue
  loc.set_language(code);w.localize();pump(60)
  assert set(CATALOGS['en'])<=set(CATALOGS[code]),code
  report['locales'][code]=[]
  for theme in ('dark','light'):
   app.apply_theme(theme,initial=True);pump(100);app.sekme_degistir('indir')
   for mode in (False,True):
    panel.switch_mode(mode);pump(180)
    records=[]
    for widget,key in panel.text_widgets:
     if not widget.winfo_exists() or not widget.winfo_ismapped():continue
     text=str(widget.cget('text'));font=widget.cget('font')
     if isinstance(widget,ctk.CTkButton) and not int(widget._text_label.cget('wraplength')) and font.measure(text)>widget.winfo_width()-16:report['overflow'].append([code,theme,mode,key,font.measure(text),widget.winfo_width()])
     if widget.winfo_rootx()+widget.winfo_width()>app.winfo_rootx()+app.winfo_width():report['overflow'].append([code,theme,mode,key,'outside window'])
     records.append({'key':key,'text':text,'rect':rect(widget),'font':font.actual()})
    report['locales'][code].append({'theme':theme,'mode':mode,'controls':records})
    panel.body._parent_canvas.yview_moveto(0);shot(f'polish-{code}-{theme}-'+('cuts' if mode else 'full')+'.png')
    if mode:panel.body._parent_canvas.yview_moveto(1);shot(f'polish-{code}-{theme}-cuts-bottom.png');panel.body._parent_canvas.yview_moveto(0)
  print('locale',code,flush=True)
 loc.set_language('tr');w.localize();app.apply_theme('dark',initial=True);pump();app.sekme_degistir('indir');pump()
 positions=[]
 for mode in (False,True,False,True):
  panel.switch_mode(mode);pump();positions.append({'mode':mode,'entry':rect(panel.entry),'body':rect(panel.body),'scrollbar':bool(panel.body._scrollbar.winfo_ismapped())})
 report['gutter']=positions;assert len({r['entry'][0] for r in positions})==1  # the 'legacy' hint label was removed in 5ba2f7a
 calls=[];choose=panel.switch_mode
 def chosen(value):calls.append(value);choose(value)
 panel.switch_mode=chosen;panel.tab_buttons[0]._canvas.focus_force();pump()
 for key in ('Return','Right','Left','space'):panel.tab_buttons[0]._canvas.event_generate('<'+key+'>');pump(60)
 assert calls==[False,True,False,False],calls
 report['segment_keyboard_callbacks']=calls;panel.switch_mode=choose
 title=next(a for a,k in panel.text_widgets if k=='title');font=title.cget('font')
 report['font']={'actual':font.actual(),'metrics':font.metrics(),'widths':{c:font.measure(c) for c in 'ivIİl1'},'all_same_family':w.typography.family('Video indir i v I İ l 1')}
 # SetCursorPos is restricted to this fixture window; restore original pointer.
 user=ctypes.windll.user32;point=ctypes.wintypes.POINT();user.GetCursorPos(ctypes.byref(point));hover=[]
 app.sekme_degistir('convert');pump();button=next(b for b in app.frame_dosya_secim.winfo_children() if isinstance(b,ctk.CTkButton))
 app.lift();app.focus_force();pump(300)
 hwnd=user.GetParent(app.winfo_id());user.ShowWindow(hwnd,5);user.SetForegroundWindow(hwnd);pump(200)
 if user.GetForegroundWindow()!=hwnd:
  foreground_thread=user.GetWindowThreadProcessId(user.GetForegroundWindow(),None);current_thread=ctypes.windll.kernel32.GetCurrentThreadId()
  attached=user.AttachThreadInput(current_thread,foreground_thread,True)
  try:user.BringWindowToTop(hwnd);user.SetForegroundWindow(hwnd)
  finally:
   if attached:user.AttachThreadInput(current_thread,foreground_thread,False)
  pump(200)
 pointer_available=user.GetForegroundWindow()==hwnd
 events={'enter':0,'leave':0}
 def counted(key):events[key]+=1
 button.bind('<Enter>',lambda e:counted('enter'),add='+');button.bind('<Leave>',lambda e:counted('leave'),add='+')
 frames=[]
 try:
  for theme in ('dark','light'):
   app.apply_theme(theme,initial=True);pump()
   for n in range(20):
    if pointer_available:user.SetCursorPos(button.winfo_rootx()+button.winfo_width()//2,button.winfo_rooty()+button.winfo_height()//2)
    else:button._canvas.event_generate('<Enter>')
    pump(20)
    hover.append({'theme':theme,'phase':'enter','color':button.cget('text_color'),'native':button._text_label.cget('fg')})
    if n<4:frames.append(ImageGrab.grab(window=user.GetParent(app.winfo_id())))
    if pointer_available:user.SetCursorPos(app.winfo_rootx()+70,app.winfo_rooty()+12)
    else:button._canvas.event_generate('<Leave>')
    pump(20)
    hover.append({'theme':theme,'phase':'leave','color':button.cget('text_color'),'native':button._text_label.cget('fg')})
    if n<4:frames.append(ImageGrab.grab(window=user.GetParent(app.winfo_id())))
  report['hover']=hover
  assert all(r['native'].lower()==PALETTES[r['theme']]['text'].lower() for r in hover),hover
  report['pointer_events']=events;report['pointer_window']={'expected':hwnd,'foreground':user.GetForegroundWindow(),'button_rect':rect(button)}
  report['physical_pointer_verified']=pointer_available
  if not pointer_available:report['limitations'].append('Windows foreground activation was refused; hover loop used native Tk Enter/Leave events, not real pointer delivery.')
  assert min(events.values())>=20,(events,report['pointer_window'])
  frames[0].save(out/'polish-hover.gif',save_all=True,append_images=frames[1:],duration=160,loop=0)
 finally:user.SetCursorPos(point.x,point.y)
 for theme in ('dark','light'):
  app.apply_theme(theme,initial=True);pump();app.sekme_degistir('convert');pump()
  report.setdefault('footer',{})[theme]={key:rect(getattr(w.execution_footer,key)) for key in ('start','cancel','progress','status')}
  for r in report['footer'][theme].values():assert r[1]>=0 and r[1]+r[3]<=app.winfo_height(),r
  shot('polish-convert-'+theme+'.png')
 original_cancel=app.btn_donustur_iptal.cget('command');cancelled=[]
 original_state=app.btn_donustur_iptal.cget('state');app.btn_donustur_iptal.configure(state='normal',command=lambda:cancelled.append(True));w.execution_footer.sync()
 w.execution_footer.cancel._canvas.focus_force();pump(50);w.execution_footer.cancel._canvas.event_generate('<Return>');pump(50)
 assert cancelled==[True],cancelled;report['cancel_keyboard_callback_once']=True
 app.btn_donustur_iptal.configure(command=original_cancel,state=original_state)
 tabs=[t for t in ('indir','convert','pixel','sites','edit') if t in w.nav_markers]  # the editor tab was removed
 assert {'indir','convert'}<=set(tabs),sorted(w.nav_markers)
 for tab in tabs:
  app.sekme_degistir(tab);pump();app.refresh_navigation();pump()
  assert w.nav_markers[tab].winfo_ismapped(),tab
 report['nav_indicators']=True;report['missing_keys']=sorted(MISSING);assert not MISSING,MISSING
 samples=[]
 for _ in range(12):
  start=time.perf_counter();w.colors.apply();w.typography.apply();samples.append((time.perf_counter()-start)*1000)
 report['style_refresh_ms']={'samples':samples,'max':max(samples),'mean':sum(samples)/len(samples)}
 report['status']='PASS' if not errors and not report['overflow'] else 'NEEDS_FIX'
finally:
 (out/'polish-results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
 if app.panel_edit:app.panel_edit.shutdown()
 app.public_url_panel.close();app.destroy()
print(json.dumps({'status':report.get('status'),'locales':len(report['locales']),'overflow':report['overflow'],'errors':errors},ensure_ascii=False))
