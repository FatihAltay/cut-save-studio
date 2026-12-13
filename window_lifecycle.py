"""Refuse ordinary window closure while work owns processes or unsaved completion state."""
from localized_dialogs import messagebox

def active_work(window):
 if getattr(window,'_background_helper',False):return False
 if getattr(window,'busy',False) is True:return True
 button=getattr(window,'btn_donustur_baslat',None)
 if button is not None and button.cget('state')=='disabled':return True
 if any(c.get('state')=='running' for c in getattr(window,'task_controls',{}).values()):return True
 return any(active_work(child) for child in window.winfo_children())

def close_when_idle(window):
 if active_work(window):
  messagebox.showwarning('İşlem devam ediyor','Kapatmadan önce işlemi iptal edin veya tamamlanmasını bekleyin. Çalışan işlem korunuyor.',parent=window)
  return False
 window.destroy();return True
