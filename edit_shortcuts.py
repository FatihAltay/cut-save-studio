"""Context-scoped assignments, shared by timeline dispatch and preferences UI."""
import tkinter as tk
import sys
import localized_widgets as ctk
from localization import tr,Message
from settings_store import read_settings,save_settings
from localized_dialogs import messagebox
import ui_theme as brand

DEFAULTS={'select':'v','razor':'c','zoom_wheel':'Ctrl+Wheel','play':'space','previous':'Left','next':'Right','start':'Home','end':'End','split':'Ctrl+k','delete':'Delete','undo':'Ctrl+z','redo':'Ctrl+Shift+z','snap':'s','zoom_in':'plus','zoom_out':'minus','fit':'f','move_left':'Alt+Left','move_right':'Alt+Right','source_in':'i','source_out':'o'}
LABELS={'select':'Seçim aracı','razor':'Kesme aracı','zoom_wheel':'İmleç merkezli zoom','play':'Oynat / duraklat','previous':'Önceki kare','next':'Sonraki kare','start':'Başa git','end':'Sona git','split':'Oynatma kafasında böl','delete':'Sil','undo':'Geri al','redo':'Yinele','snap':'Yakalamayı aç / kapat','zoom_in':'Yakınlaştır','zoom_out':'Uzaklaştır','fit':'Sığdır','move_left':'Kesiti önceye taşı','move_right':'Kesiti sonraya taşı','source_in':'Kaynak IN','source_out':'Kaynak OUT'}
def context(action):return 'source' if action.startswith('source_') else 'timeline'
def alt_mask():return 0x20000 if sys.platform=='win32' else 8
RESERVED={'Alt+F4','Alt+space','Alt+Tab'}
def chord(event,wheel=False):
 state=event.state;parts=[]
 if state&4:parts.append('Ctrl')
 if state&alt_mask():parts.append('Alt')
 if state&1:parts.append('Shift')
 key='Wheel' if wheel else event.keysym
 if key in ('Shift_L','Shift_R','Control_L','Control_R','Alt_L','Alt_R'):return None
 if len(key)==1:key=key.lower()
 # Plus already encodes Shift on standard keyboard layouts.
 if key=='plus' and 'Shift' in parts:parts.remove('Shift')
 return '+'.join(parts+[key])

class Assignments:
 def __init__(self,path):
  self.path=path;self.values=dict(DEFAULTS)
  saved=read_settings(path).get('edit_shortcuts',{})
  if isinstance(saved,dict):
   for action,value in saved.items():
    if action in DEFAULTS and isinstance(value,str) and value not in RESERVED and (not value or value.endswith('Wheel')==(action=='zoom_wheel')):self.values[action]=value
 def match(self,event,scope='timeline',wheel=False):
  value=chord(event,wheel)
  return next((a for a,v in self.values.items() if v and v==value and context(a)==scope),None)
 def assign(self,action,value):
  if action not in DEFAULTS or not isinstance(value,str) or value in RESERVED:raise ValueError('Invalid shortcut action')
  if value and value.endswith('Wheel')!=(action=='zoom_wheel'):
   raise ValueError(tr('Bu eylem için fare tekerleği kullanın.' if action=='zoom_wheel' else 'Bu eylem için klavye tuşu kullanın.'))
  collision=next((a for a,v in self.values.items() if a!=action and v and v==value and context(a)==context(action)),None)
  if collision:raise ValueError(tr(Message('Kısayol çakışması: {0}',Message(LABELS[collision]))))
  updated={**self.values,action:value};save_settings(self.path,{'edit_shortcuts':updated});self.values=updated
 def reset(self):save_settings(self.path,{'edit_shortcuts':DEFAULTS});self.values=dict(DEFAULTS)

class ShortcutPreferences(ctk.CTkFrame):
 def __init__(self,parent,app):
  super().__init__(parent,fg_color='transparent');self.app=app;self.assignments=app.edit_shortcuts;self.capture=None
  ctk.CTkLabel(self,text='Klavye ve fare kısayolları',anchor='w').pack(fill='x')
  self.search=ctk.CTkEntry(self,placeholder_text='Kısayol ara');self.search.pack(fill='x');self.search.bind('<KeyRelease>',lambda e:self.render())
  self.rows=ctk.CTkFrame(self,fg_color='transparent');self.rows.pack(fill='x')
  self.notice=ctk.CTkLabel(self,text='',wraplength=320);self.notice.pack(fill='x')
  self.notice.pack_configure(before=self.rows)
  ctk.CTkButton(self,text='Bütün kısayolları sıfırla',**brand.text_action_style(),command=self.reset_all).pack(fill='x')
  self.render()
 def render(self):
  for w in self.rows.winfo_children():w.destroy()
  q=self.search.get().casefold()
  for action in DEFAULTS:
   label=tr(LABELS[action])
   if q and q not in (label+' '+self.assignments.values[action]).casefold():continue
   row=ctk.CTkFrame(self.rows,fg_color='transparent');row.pack(fill='x',pady=3)
   ctk.CTkLabel(row,text=Message('{0} · {1}',Message(LABELS[action]),Message('Kaynak' if context(action)=='source' else 'Kurgu')),anchor='w').pack(fill='x')
   entry=ctk.CTkEntry(row,width=160);entry.insert(0,self.assignments.values[action]);entry.pack(side='left')
   entry.bind('<KeyPress>',lambda e,a=action,w=entry:self.catch(e,a,w))
   entry.bind('<MouseWheel>',lambda e,a=action,w=entry:self.catch(e,a,w,True))
   for text,value in [('Temizle',''),('Varsayılan',DEFAULTS[action])]:
    ctk.CTkButton(row,text=text,width=62,**brand.text_action_style(),command=lambda a=action,v=value:self.set(a,v)).pack(side='left')
 def catch(self,event,action,entry,wheel=False):
  if event.keysym=='Tab' and not wheel:return
  if event.keysym=='Escape' and not wheel:self.search.focus_set();return 'break'
  value=chord(event,wheel)
  if value in RESERVED:return
  if value:
   try:self.assignments.assign(action,value);entry.delete(0,'end');entry.insert(0,value);self.notice.configure(text='Kaydedildi')
   except (OSError,ValueError) as exc:self.notice.configure(text=str(exc))
  return 'break'
 def set(self,a,v):
  try:self.assignments.assign(a,v);self.render();self.notice.configure(text='Kaydedildi')
  except (OSError,ValueError) as exc:self.notice.configure(text=str(exc))
 def reset_all(self):
  if not messagebox.askyesno('Kısayollar','Bütün kısayollar varsayılana dönsün mü?',parent=self):return
  try:self.assignments.reset();self.render()
  except (OSError,ValueError) as exc:self.notice.configure(text=str(exc))
