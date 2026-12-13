"""Launch a supplied candidate with NO arguments; capture only its owned window."""
import os,sys,time,json,ctypes,subprocess
from ctypes import wintypes as w
from pathlib import Path
from PIL import ImageGrab
exe=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=False)
profile=out/'profile';profile.mkdir()
env={**os.environ,'USERPROFILE':str(profile),'APPDATA':str(out/'roaming'),'LOCALAPPDATA':str(out/'local'),'PATH':os.environ['SystemRoot']+'\\System32;'+os.environ['SystemRoot']}
config=out/'roaming/Save Cut Studio/config';config.mkdir(parents=True)
(config/'settings.json').write_text(json.dumps(dict(indir_klasor=str(out),conv_klasor=str(out),cookie_dosyasi='',language='tr',theme='dark')))
startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=0
p=subprocess.Popen([str(exe)],cwd=out,env=env,startupinfo=startup)
u=ctypes.WinDLL('user32');u.GetWindowThreadProcessId.argtypes=[w.HWND,ctypes.POINTER(w.DWORD)];u.IsWindowVisible.argtypes=[w.HWND];u.GetWindowTextW.argtypes=[w.HWND,w.LPWSTR,ctypes.c_int];u.PostMessageW.argtypes=[w.HWND,w.UINT,w.WPARAM,w.LPARAM]
callback=ctypes.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM);windows=[]
@callback
def collect(hwnd,param):
 pid=w.DWORD();u.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
 if pid.value==p.pid and u.IsWindowVisible(hwnd):
  title=ctypes.create_unicode_buffer(300);u.GetWindowTextW(hwnd,title,300)
  if 'Cut Save Studio' in title.value:windows.append((hwnd,title.value))
 return True
try:
 deadline=time.monotonic()+25
 while time.monotonic()<deadline:
  assert p.poll() is None,'candidate_exited'
  u.EnumWindows(collect,0)
  if windows:break
  time.sleep(.5)
 assert windows,'candidate_window_missing'
 hwnd,title=windows[0]
 u.SetWindowPos.argtypes=[w.HWND,w.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,w.UINT]
 u.SetWindowPos(hwnd,None,0,0,1300,880,0x0004)
 time.sleep(3)
 shot=ImageGrab.grab(window=hwnd);shot.save(out/'default-startup.png')
 assert shot.width>500 and shot.height>400 and any(b>a for a,b in shot.convert('RGB').getextrema())
 (out/'results.json').write_text(json.dumps(dict(status='PASS',arguments=[],executable=str(exe),pid=p.pid,title=title,capture='own process window only',size=shot.size,visual_review='REQUIRED',clean_system='NOT_TESTED'),indent=2))
 print('FROZEN_DEFAULT_STARTUP_PASS',flush=True)
finally:
 for hwnd,title in windows:u.PostMessageW(hwnd,0x0010,0,0)
 try:p.wait(timeout=20)
 except subprocess.TimeoutExpired:p.terminate();p.wait(timeout=10)
