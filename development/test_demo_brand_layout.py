"""Mapped own-window layout evidence, not a physical mouse acceptance claim."""
from pathlib import Path
prefix=Path(__file__).with_name('test_demo_brand_photo.py').read_text(encoding='utf8').split('try:\n positions={}')[0]
exec(prefix)
from PIL import ImageGrab
import ctypes
try:
 app.title('Cut Save Studio - HEADER AUDIT');app.geometry('1100x850');app.deiconify()
 app.update();time.sleep(.2);app.update()
 positions={}
 for tab in ('indir','convert','edit','home','web','contact','account'):
  app.sekme_degistir(tab)
  for _ in range(5):app.update();time.sleep(.04)
  app.workspace_brand.arrange();app.update()
  h=app.workspace_brand
  positions[tab]=[h.title.winfo_rootx()-app.winfo_rootx(),h.title.winfo_rooty()-app.winfo_rooty(),h.subtitle.winfo_rootx()-app.winfo_rootx(),h.subtitle.winfo_rooty()-app.winfo_rooty()]
  assert h.title.winfo_ismapped() and h.subtitle.winfo_ismapped()
  if tab in ('convert','edit'):
   ImageGrab.grab(window=ctypes.windll.user32.GetParent(app.winfo_id())).save(out/(tab+'.png'))
 assert len({tuple(v) for v in positions.values()})==1,positions
 assert positions['convert'][0]>0 and positions['convert'][1]>0
 assert not errors,errors
 (out/'layout.json').write_text(json.dumps({'status':'PASS','positions':positions,'physical_mouse':False},indent=2),encoding='utf8');print(out)
finally:
 if app.panel_edit:app.panel_edit.shutdown()
 app.destroy()
