"""Real native acceptance: role fonts, neutral states, theme adapter and rail."""
import os,sys,json,ctypes,importlib.util,unicodedata
import faulthandler
faulthandler.dump_traceback_later(30,repeat=True)
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
out=ROOT/'development/design-evidence'
os.environ.update(LOCALAPPDATA=str(out/'revision-local'),APPDATA=str(out/'revision-roaming'),SCS_DEV_STATE_DIR=str(out/'revision-state'))
spec=importlib.util.spec_from_file_location('launcher',ROOT/'development/run_dev.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
from desktop_design_preview import install
from desktop_workspace_colors import PALETTES
from desktop_design_copy import ROWS
from theme_transition import rgb_luma
import ui_theme as brand
from PIL import ImageGrab,ImageChops,ImageDraw
import localization as loc
from desktop_preview_bootstrap import create_app
app=create_app(mod.studio);errors=[];app.report_callback_exception=lambda t,v,tb:errors.append(str(v))
app.update()  # CTk first mainloop runs a nested update() that can swallow after(quit)
def pump(ms=500):app.after(ms,app.quit);app.mainloop()
def shot(name):
 pump(120);hwnd=ctypes.windll.user32.GetParent(app.winfo_id());ctypes.windll.user32.RedrawWindow(hwnd,None,None,0x185);pump(40);im=ImageGrab.grab(window=hwnd);im.save(out/name);return im
def rect(w):return [w.winfo_rootx()-app.winfo_rootx(),w.winfo_rooty()-app.winfo_rooty(),w.winfo_width(),w.winfo_height()]
pump();app.state('normal');app.geometry('1300x880+20+20');app.apply_theme('dark',initial=True);app.sekme_degistir('convert');pump()
before=shot('revision-baseline.png');theme_rect=rect(app.theme_area)
nav_before={str(b):rect(b) for b in (app.btn_nav_indir,app.btn_nav_convert,app.btn_nav_edit,app.btn_settings,app.language_menu)}
install(app);pump();w=app.design_workspace
report={'font_loading':w.typography.diagnostics,'locales':{},'states':{},'errors':errors}
for code,value in ROWS.items():
 family=w.typography.family(value);need={ord(c) for c in value if unicodedata.category(c)[0] in 'LM'}
 missing=need-w.typography.coverages[family]
 report['locales'][code]={'family':family,'missing_codepoints':[hex(c) for c in sorted(missing)]}
 assert not missing,(code,family,missing)
report['font_metrics']={str(key):{'actual':font.actual(),'metrics':font.metrics(),'sample_width':font.measure('Video · 1920 × 1080 · İıŞş')} for key,font in w.typography.cache.items()}
ratio=lambda a,b:(max(rgb_luma(a),rgb_luma(b))+.05)/(min(rgb_luma(a),rgb_luma(b))+.05)
for theme,p in PALETTES.items():
 app.apply_theme(theme,initial=True);pump();app.sekme_degistir('convert');pump()
 button=w.execution_footer.start
 pairs={state:(p['onprimary'],p[state],4.5) for state in ('action','hover','pressed')}
 pairs.update(body=(p['muted'],p['panel'],4.5),disabled=(p['disabled_text'],p['disabled'],4.5),focus=(p['focus'],p['panel'],3),border=(p['controlborder'],p['panel'],3))
 report['states'][theme]={k:round(ratio(a,b),3) for k,(a,b,n) in pairs.items()}
 for key,(a,b,n) in pairs.items():assert ratio(a,b)>=n,(theme,key)
 assert button.cget('fg_color')==p['action']
 app.lbl_c_durum.configure(text_color=brand.DANGER_RED);w.colors.apply()
 assert app.lbl_c_durum.cget('text_color').lower()==brand.DANGER_RED.lower()
 assert ratio(brand.DANGER_RED,p['panel'])>=4.5
 app.lbl_c_durum.configure(text_color=brand.TEXT_SECONDARY);w.colors.apply()
 button._on_enter();assert button._canvas.itemcget('inner_parts','fill').lower()==p['hover'].lower();button._on_leave()
 w.colors.press(button);assert button.cget('fg_color')==p['pressed'];w.colors.release(button)
 button._canvas.focus_force();pump(80)
 assert button._canvas.cget('highlightcolor').lower()==p['focus'].lower()
 assert button.cget('border_color')==p['panel']
 button.configure(state='disabled');w.colors.apply();assert button.cget('fg_color')==p['disabled'];button.configure(state='normal');w.colors.apply()
 fixture=next((out/'Turkce uzun dosya yolu ve bosluklar').glob('*.png'))
 app.combo_c_kategori.set('Görsel Formatı Değiştir');app.converter_kategori_degisti(app.combo_c_kategori.get())
 app.donusturulecek_dosya_ayarla(str(fixture)) if hasattr(app,'donusturulecek_dosya_ayarla') else w.preview_drop.drop(type('Drop',(),{'data':app.tk.call('list',str(fixture))})())
 app.combo_c_hedef_fmt.set('WEBP');app.converter_format_degisti('WEBP');pump(900)
 shot('revision-convert-'+theme+'.png')
 app.sekme_degistir('home');pump();shot('revision-home-'+theme+'.png')
 app.sekme_degistir('indir');panel=app.public_url_panel;panel.switch_mode(False);pump();shot('revision-download-full-'+theme+'.png')
 for mode in (True,False,True):
  panel.switch_mode(mode);pump(80)
  assert panel.cut_mode==mode
  polished=getattr(app,'ui_polish',None) is not None
  for index,b in enumerate(panel.tab_buttons):
   if polished:
    # 2026-12-12 UI waves: underlined tabs, selection by colour + bar, no box.
    assert b.cget('text_color')==(p['text'] if index==int(mode) else p['muted'])
    assert b.cget('border_width')==0
    assert str(app.ui_polish.tab_bars[index].cget('background')).lower()==(p['text'] if index==int(mode) else p['divider']).lower()
    continue
   assert b.cget('text_color')==p['text']
   assert b.cget('font').cget('weight')=='bold'
   assert b.cget('border_width')==(1 if index==int(mode) else 0)
   assert b._workspace_selected==(index==int(mode))
 shot('revision-download-cuts-'+theme+'.png')
 panel.tab_buttons[1]._canvas.focus_force();pump(60);panel.entry.focus_set();pump(60)
 if getattr(app,'ui_polish',None) is not None:
  # Underlined tabs: after focus leaves, no box returns and the bar stays.
  assert panel.tab_buttons[1].cget('border_width')==0,'focus box left behind on FocusOut'
  assert str(app.ui_polish.tab_bars[1].cget('background')).lower()==p['text'].lower(),'selected underline lost on FocusOut'
 else:
  assert panel.tab_buttons[1].cget('border_width')==1,'selected segment loses border on FocusOut'
# Native button dispatch invokes persistence once per activation; no widget rebuild.
control=app.theme_switch;identity=str(control);calls=[];original=control.callback
def callback():calls.append(control.get());original()
control.callback=callback
control.focus_force();pump(80);assert app.focus_get()==control
control.event_generate('<Tab>');pump(80);assert app.focus_get()!=control
control.focus_force();pump(80)
for _ in range(4):control.invoke()
pump();assert len(calls)==4 and str(app.theme_switch)==identity
control.event_generate('<KeyPress-space>');control.event_generate('<KeyRelease-space>');pump()
assert len(calls)==5,('space_callback_count',len(calls))
control.event_generate('<Return>');pump();assert len(calls)==6
saved=json.loads(Path(mod.studio.SETTINGS_FILE).read_text(encoding='utf-8'))
assert saved['theme']==('light' if control.get() else 'dark')
report['theme_control']={'callbacks':len(calls),'same_widget':True,'settings_persisted':True,'space_enter':True,'tab_navigation':True}
app.apply_theme('dark',initial=True);app.sekme_degistir('convert');app.focus_force();pump()
after=shot('revision-final.png')
assert nav_before=={str(b):rect(b) for b in (app.btn_nav_indir,app.btn_nav_convert,app.btn_nav_edit,app.btn_settings,app.language_menu)},('rail_geometry',nav_before)
left=before.crop((0,0,54,880));right=after.crop((0,0,54,880))
x,y,ww,hh=theme_rect
for im in (left,right):
 ImageDraw.Draw(im).rectangle((0,y-2,54,y+hh+2),fill='black')
 ImageDraw.Draw(im).rectangle((0,0,3,880),fill='black')
assert ImageChops.difference(left,right).getbbox() is None,'rail pixels outside theme area'
report['rail_unchanged_except_theme_and_requested_indicator']=True
# Arabic/Uyghur specimen: UI labels plus mixed-direction filename, no bidi claim.
for code in ('ar','ug'):
 loc.set_language(code);w.localize();pump();shot('revision-script-'+code+'.png')
loc.set_language('tr');w.localize();app.sekme_degistir('convert');app.library_toggle.invoke();pump()
for theme in ('dark','light'):
 app.apply_theme(theme,initial=True);pump()
 for state in ('empty','selected'):
  records=[] if state=='empty' else [{'path':str(fixture),'title':'Studio test · 1280 × 720','eylem':'İndirildi','detaylar':'PNG · 1280 × 720','tarih':'2026-10-15','saat':'00:00','ayarlar':{'cuts':[{'st':0,'en':1}]}}]
  app.gecmisi_oku=lambda records=records:records;app.gecmisi_yenile();w.colors.apply();w.typography.apply();pump()
  if records:app.library_records[0].select.toggle();w.colors.apply();pump()
  shot('archive-final-'+state+'-'+theme+'.png')
assert not errors,errors
report['status']='PASS';(out/'revision-results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
app.public_url_panel.close();app.destroy();print(json.dumps(report,ensure_ascii=False))
