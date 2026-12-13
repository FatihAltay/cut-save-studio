"""Real Tk acceptance for the opt-in prototype, isolated data and synthetic media."""
import os,sys,time,json,ctypes,importlib.util,hashlib,string
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
out=ROOT/'development/design-evidence';out.mkdir(exist_ok=True)
os.environ.update(LOCALAPPDATA=str(out/'test-local'),APPDATA=str(out/'test-roaming'),SCS_DEV_STATE_DIR=str(out/'test-state'))
spec=importlib.util.spec_from_file_location('design_launcher',ROOT/'development/run_dev.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
from desktop_design_preview import install
from desktop_design_copy import KEYS,ROWS
import localization as loc
from PIL import Image,ImageDraw,ImageGrab
import threading
if os.environ.get('SCS_QUICK_CHECK'):
 import faulthandler
 faulthandler.dump_traceback_later(25,repeat=True)
from desktop_preview_bootstrap import create_app
app=create_app(mod.studio);errors=[];threading.excepthook=lambda args:errors.append(str(args.exc_value));app.report_callback_exception=lambda t,v,tb:errors.append(str(v));install(app)
mod.studio.messagebox.showerror=lambda title,message:errors.append(str(message))
mod.studio.messagebox.showwarning=lambda title,message:errors.append('warning: '+str(message))
mod.studio.messagebox.showinfo=lambda title,message:None
w=app.design_workspace
results={'languages':{},'checks':{},'limitations':['No physical Explorer drag gesture','No native-speaker review','No screen-reader audit','OS DPI setting was not changed; CTk widget scaling tested']}
# CTk's first mainloop runs a nested update() that can swallow after(quit) when
# that update outlasts the delay (the Archive now builds its cards when shown).
app.update()
def pump(seconds=.25):
 app.after(max(1,int(seconds*1000)),app.quit)
 app.mainloop()
def wait_for(condition,timeout=10):
 # Mapping a freshly packed page is asynchronous: 0.2-0.6 s normally and
 # 1.5-3 s right after a CTk scaling change (every hidden widget re-lays out).
 # A fixed pump(.25) made the page checks pass or fail by timing alone.
 deadline=time.monotonic()+timeout
 while not condition() and time.monotonic()<deadline:pump(.1)
 return condition()
def screenshot(name):
 # Bound event servicing: update() can keep draining periodic media callbacks.
 pump(.1);hwnd=ctypes.windll.user32.GetParent(app.winfo_id());ImageGrab.grab(window=hwnd).save(out/name)
def descendants(root):
 for child in root.winfo_children():
  yield child
  yield from descendants(child)
try:
 pump(1);app.state('normal');app.geometry('1300x880+20+20');pump()
 screenshot('after-home.png')
 assert set(ROWS)==set(loc.LANGUAGES)
 for code in loc.LANGUAGES:
  if os.environ.get('SCS_QUICK_CHECK') and code!='tr':continue
  loc.set_language(code);w.localize();pump(.15)
  assert all(k in loc.catalogs[code] and loc.catalogs[code][k] for k in KEYS)
  assert all(not list(string.Formatter().parse(loc.catalogs[code][k]))[0][1] for k in KEYS)
  checks=[]
  for geometry,theme in [('1300x880+20+20','dark'),('1050x720+20+20','light')]:
   app.geometry(geometry);app.apply_theme(theme,initial=True);pump(.15)
   for tab in ('home','convert'):
    app.sekme_degistir(tab);pump(.3)
    visible=w.home if tab=='home' else app.panel_convert
    wait_for(visible.winfo_ismapped)
    assert visible.winfo_ismapped(),(code,geometry,tab,app.tab,app.state(),errors)
    clipped=[]
    for widget in descendants(w.home if tab=='home' else app.panel_convert):
     source_text=getattr(widget,'_source_text',{}).get('text')
     if source_text not in (*KEYS,'Gelişmiş ayarlar  +','Gelişmiş ayarlar  −') or not widget.winfo_ismapped():continue
     try:
      font=widget.cget('font');text=str(widget.cget('text'))
      try:wrap=widget.cget('wraplength')
      except Exception:wrap=0
      native=getattr(widget,'_text_label',None) or getattr(widget,'_label',None)
      if not wrap and native and native.winfo_reqwidth()>widget.winfo_width()+2:clipped.append(text)
     except AttributeError:pass
    assert not clipped,(code,geometry,tab,clipped)
    assert app.btn_nav_convert.cget('width')==48
    assert app.btn_nav_indir.cget('width')==48
    screenshot(f'locale-{code}-{tab}-{theme}.png')
    checks.append({'screen':tab,'size':geometry.split('+')[0],'theme':theme,'original_icon_rail_width':48,'new_copy_horizontal_fit':True})
  results['languages'][code]={'catalog_keys':len(KEYS)+2,'fallback_for_new_keys':False,'placeholders':'PASS (no variable placeholders)','rendered':checks,'rtl':code in ('ar','ug'),'linguistic_review':'NOT_REVIEWED'}
 loc.set_language('tr');w.localize();app.apply_theme('dark',initial=True);app.geometry('1300x880+20+20');app.sekme_degistir('convert');pump()
 # Long path, spaces and Turkish characters; generated test media, no personal media.
 media=out/'Turkce uzun dosya yolu ve bosluklar';media.mkdir(exist_ok=True)
 source=media/('ornek-renk-ve-detay-kontrolu-'+'uzun-ad-'*9+'.png')
 im=Image.new('RGB',(1280,720),'#17334f');d=ImageDraw.Draw(im)
 for x in range(1280):d.line((x,0,x,720),fill=(25+x//10,48+x//20,85+x//12))
 for y in range(100,650,80):d.line((90,y,1190,y),fill='#87b6c4',width=2)
 d.ellipse((490,130,830,470),fill='#efaa6b');d.rectangle((160,470,1110,540),fill='#f3e6d0');im.save(source)
 app.combo_c_kategori.set('Görsel Formatı Değiştir');app.converter_kategori_degisti(app.combo_c_kategori.get())
 assert w.preview_drop is not None and app.conversion_drop is not None
 event=SimpleNamespace(data=app.tk.call('list',str(source)))
 w.preview_drop.drop(event);pump(1.5)
 assert Path(app.secili_donusturulecek_dosya)==source.resolve()
 before=app.conversion_source_settings.snapshot()
 w.toggle_advanced();wait_for(w.advanced.winfo_ismapped);screenshot('debug-advanced.png');assert w.advanced.winfo_ismapped(),(w.tab,w.advanced.pack_info(),w.advanced.winfo_geometry(),w.advanced.master.winfo_geometry(),app.panel_convert.winfo_ismapped())
 w.toggle_advanced();wait_for(lambda:not w.advanced.winfo_ismapped());assert not w.advanced.winfo_ismapped()
 assert app.conversion_source_settings.snapshot()==before
 results['checks']['advanced_preserves_values']=True
 # Real existing conversion callback and queued worker.
 app.combo_c_hedef_fmt.set('WEBP');app.converter_format_degisti('WEBP')
 app.c_hedef_klasor=str(out);app.label_c_klasor.configure(text='design-evidence')
 screenshot('after-convert-selected.png')
 with patch.object(mod.studio.messagebox,'showwarning') as warning:
  bad=out/'invalid.txt';bad.write_text('fixture')
  w.preview_drop.drop(SimpleNamespace(data=app.tk.call('list',str(bad))))
  deadline=time.monotonic()+20
  while getattr(app,'_conversion_probe_pending',False) and time.monotonic()<deadline:pump(.04)
  assert warning.called and Path(app.secili_donusturulecek_dosya)==source.resolve()
 app.btn_donustur_baslat.configure(state='disabled');w.preview_drop.drop(event)
 assert Path(app.secili_donusturulecek_dosya)==source.resolve();app.btn_donustur_baslat.configure(state='normal')
 results['checks']['native_drop_valid_invalid_busy']=True
 w.execution_footer.sync();w.execution_footer.start.invoke();deadline=time.monotonic()+30
 while app.btn_donustur_baslat.cget('state')=='disabled' and time.monotonic()<deadline:pump(.1)
 assert app.btn_donustur_baslat.cget('state')=='normal','Conversion never completed'
 outputs=list(out.glob('CSS_*.webp'));assert outputs,'No WEBP output'
 assert any(json.loads(p.read_text(encoding='utf-8'))['state']=='completed' for p in app.conversion_queue.root.glob('*.json')),'Queue not completed'
 with Image.open(outputs[-1]) as output:assert output.size==(1280,720)
 results['checks']['real_png_to_webp']={'path':str(outputs[-1]),'dimensions':[1280,720]}
 # Own-process focus and keyboard dispatch. No external input injection.
 app.sekme_degistir('convert');pump();w.home_link._canvas.focus_force();wait_for(lambda:app.focus_get()==w.home_link._canvas);assert app.focus_get()==w.home_link._canvas
 w.home_link._canvas.event_generate('<Return>');pump();assert w.tab=='home'
 results['checks']['content_home_keyboard_enter_focus']=True
 import customtkinter as ctk
 for scale in (1.0,1.25,1.5):
  ctk.set_widget_scaling(scale);pump();app.sekme_degistir('convert');wait_for(app.panel_convert.winfo_ismapped);assert app.panel_convert.winfo_ismapped()
  screenshot(f'scaling-{scale}.png')
 ctk.set_widget_scaling(1.0);app.geometry('1300x880+20+20');pump()
 results['checks']['ctk_scaling']=[1,1.25,1.5]
 app.sekme_degistir('edit');wait_for(app.panel_convert.winfo_ismapped);assert app.panel_edit is None and app.panel_convert.winfo_ismapped()
 assert not app.f_nav_edit.winfo_ismapped() and 'edit' not in w.nav
 assert not hasattr(app,'open_web_project')
 app.sekme_degistir('indir');wait_for(app.public_url_panel.winfo_ismapped);assert app.public_url_panel.winfo_ismapped() and hasattr(app,'modern_cuts')
 results['checks']['editor_removed_segmented_download_preserved']=True
 results['errors']=errors;assert not errors,errors
 results['status']='PASS'
finally:
 (out/'design-test-results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
 if app.panel_edit:app.panel_edit.shutdown()
 app.destroy()
print(json.dumps({'status':results.get('status','FAIL'),'languages':len(results['languages']),'checks':results['checks'],'errors':errors},ensure_ascii=False))
