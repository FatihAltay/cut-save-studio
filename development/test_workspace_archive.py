"""Archive fixture only: read/selection/hover/preset callbacks, no deletion."""
import os,sys,json,ctypes,importlib.util
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
out=ROOT/'development/design-evidence'
os.environ.update(LOCALAPPDATA=str(out/'archive-local'),APPDATA=str(out/'archive-roaming'),SCS_DEV_STATE_DIR=str(out/'archive-state'))
spec=importlib.util.spec_from_file_location('launcher',ROOT/'development/run_dev.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
from desktop_preview_bootstrap import create_app
from desktop_design_preview import install
from desktop_workspace_colors import PALETTES
from PIL import ImageGrab
import localization as loc
import localized_widgets as ctk
app=create_app(mod.studio);errors=[];app.report_callback_exception=lambda t,v,tb:errors.append(str(v));install(app);w=app.design_workspace
app.update()  # CTk first mainloop runs a nested update() that can swallow after(quit)
def pump(ms=180):app.after(ms,app.quit);app.mainloop()
def shot(name):
 pump(120);hwnd=ctypes.windll.user32.GetParent(app.winfo_id());ctypes.windll.user32.RedrawWindow(hwnd,None,None,0x185);pump(40);ImageGrab.grab(window=hwnd).save(out/name)
def walk(root):
 for child in root.winfo_children():yield child;yield from walk(child)
report={'locales':{},'missing_existing_translations':{},'overflow':[],'errors':errors}
try:
 pump(600);app.state('normal');app.geometry('1300x880+20+20');app.sekme_degistir('convert');app.library_toggle.invoke();pump()
 fixture=next((out/'Turkce uzun dosya yolu ve bosluklar').glob('*.png'))
 record={'path':str(fixture),'title':'Studio test · 1280 × 720','eylem':'İndirildi','detaylar':'PNG · 1280 × 720','tarih':'2026-10-15','saat':'00:00','ayarlar':{'cuts':[{'st':0,'en':1}]}}
 for code in loc.LANGUAGES:
  loc.set_language(code);w.localize();report['locales'][code]=[]
  for theme in ('dark','light'):
   app.apply_theme(theme,initial=True);pump()
   for state,records in [('empty',[]),('filled',[record])]:
    app.gecmisi_oku=lambda records=records:records;app.gecmisi_yenile();w.colors.apply();w.typography.apply();pump()
    missing=[]
    for widget in walk(app.sag_frame):
     source=getattr(widget,'_source_text',{}).get('text')
     key=source.source if isinstance(source,loc.Message) else source
     if key and not isinstance(source,loc.RawText) and isinstance(key,str) and key in loc.catalogs['en'] and code!='tr' and key not in loc.catalogs[code]:missing.append(key)
     if isinstance(widget,ctk.CTkButton) and widget.winfo_ismapped():
      if widget.winfo_rootx()+widget.winfo_width()>app.winfo_rootx()+app.winfo_width():report['overflow'].append([code,theme,state,str(source)])
    if missing:report['missing_existing_translations'][code]=sorted(set(report['missing_existing_translations'].get(code,[])+missing))
    shot(f'archive-{code}-{theme}-{state}.png')
    if records:
     card=app.library_records[0];card.select.toggle();pump(40);assert card.selection.get()
     card.light.set_active(True);pump(40);assert card.light.cget('background')==PALETTES[theme]['selection']
     card.light.set_active(False);pump(40)
     card.toggle_cuts();pump();assert card.cut_body.winfo_ismapped();card.toggle_cuts()
     if code=='tr':shot('archive-selected-'+theme+'.png')
    report['locales'][code].append([theme,state])
  print('archive',code,flush=True)
 callbacks=[];app.on_ayara_geri_git=lambda settings:callbacks.append(settings)
 card=app.library_records[0];next(b for b in card.action_buttons if getattr(b,'_source_text',{}).get('text')=='Ön Ayara Geri Git').invoke();assert callbacks==[record['ayarlar']]
 assert fixture.exists();report['preset_callback_once']=True;report['fixture_preserved']=True
 report['status']=('PASS_LAYOUT_WITH_TRANSLATION_GAPS' if report['missing_existing_translations'] else 'PASS') if not errors and not report['overflow'] else 'NEEDS_FIX'
finally:
 (out/'archive-results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');app.public_url_panel.close();app.destroy()
print(json.dumps({'status':report.get('status'),'locales':len(report['locales']),'overflow':report['overflow'],'translation_gap_locales':len(report['missing_existing_translations']),'errors':errors}))
