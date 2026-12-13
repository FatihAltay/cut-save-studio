"""Native-only onedir build; explicit assets and supplied dependency roots."""
import argparse,pathlib,subprocess,sys,os,json,hashlib,shutil,platform
from datetime import datetime
R=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(R))
from app_version import VERSION,NUMERIC_VERSION,APP_ID,MAC_BUILD
p=argparse.ArgumentParser();p.add_argument('--ffmpeg-root',required=True);p.add_argument('--vlc-root',required=True);p.add_argument('--deno',required=True);p.add_argument('--output',required=True);p.add_argument('--notices-root');p.add_argument('--extra-binary',action='append',default=[]);args=p.parse_args()
engines=pathlib.Path(args.ffmpeg_root).resolve();vlc=pathlib.Path(args.vlc_root).resolve();deno=pathlib.Path(args.deno).resolve()
if platform.machine().lower() not in ('amd64','x86_64','arm64','aarch64'):p.error('Unsupported native architecture')
if sys.platform=='win32' and platform.machine().lower() not in ('amd64','x86_64'):p.error('Windows ARM is not a target')
suffix='.exe' if os.name=='nt' else '';out=pathlib.Path(args.output).resolve();out.mkdir(parents=True,exist_ok=True)
inputs=[engines/(x+suffix) for x in ('ffmpeg','ffprobe')]+[deno]
for file in inputs:
 if not file.is_file():p.error('Missing runtime: '+str(file))
 subprocess.run([str(file),'--version' if file==deno else '-version'],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
if os.name=='nt':
 import pefile
 for file in inputs+[vlc/'libvlc.dll',vlc/'libvlccore.dll']:
  if pefile.PE(str(file),fast_load=True).FILE_HEADER.Machine!=0x8664:p.error('Non-x64 binary: '+file.name)
build=R/'development/build'/datetime.now().strftime('%Y%m%d-%H%M%S-%f');build.mkdir(parents=True)
# The contributed tkinterdnd2 hook selects the native architecture/Tcl ABI.
# collect-all would add every platform's binaries again as opaque data.
command=[sys.executable,'-m','PyInstaller','--noconfirm','--onedir','--windowed','--name','CutSaveStudio','--distpath',str(out),'--workpath',str(build/'work'),'--specpath',str(build),'--paths',str(R),'--collect-all','customtkinter','--hidden-import','tkinterdnd2','--collect-submodules','yt_dlp','--collect-all','yt_dlp_ejs','--copy-metadata','yt-dlp','--copy-metadata','yt-dlp-ejs','--hidden-import','web.url_worker','--hidden-import','crash_log','--hidden-import','ytdlp_component','--hidden-import','web.parallel_fetch','--collect-all','ctranslate2','--collect-all','sentencepiece','--collect-all','curl_cffi','--hidden-import','subtitle_translate','--hidden-import','PIL._tkinter_finder']
for folder in ('locales','assets/preview-fonts'):command+=['--add-data',str(R/folder)+os.pathsep+folder]
command+=['--add-data',str(R/'assets/shared')+os.pathsep+'assets/shared']
command+=['--add-data',str(R/'app_icon.ico')+os.pathsep+'.']
for relative in ('release_manifest.json','document_convert.ps1','LICENSE'):
 file=R/relative
 if file.is_file():command+=['--add-data',str(file)+os.pathsep+str(pathlib.Path(relative).parent)]
for file in inputs:command+=['--add-binary',str(file)+os.pathsep+'bin']
for file in args.extra_binary:
 if not pathlib.Path(file).is_file():p.error('Missing explicit native dependency')
 command+=['--add-binary',str(pathlib.Path(file).resolve())+os.pathsep+'.']
if os.name=='nt':
 # Explicitly require the Windows session encryption module and its metadata.
 import win32crypt
 command+=['--hidden-import','win32crypt','--copy-metadata','pywin32']
 for file in engines.glob('*.dll'):command+=['--add-binary',str(file)+os.pathsep+'bin']
# VLC plugins are loaded dynamically; retain their native directory structure.
if os.name=='nt':
 from stage_vlc_runtime import stage
 staged_vlc=build/'vlc-runtime';stage(vlc,staged_vlc)
 command+=['--add-data',str(staged_vlc)+os.pathsep+'vlc']
else:
 # Native libraries must be analyzed, not silently copied as opaque data.
 for file in vlc.rglob('*'):
  if file.is_file():
   binary=('.so' in file.name or file.suffix=='.dylib')
   command+=['--add-binary' if binary else '--add-data',str(file)+os.pathsep+str(pathlib.Path('vlc')/file.relative_to(vlc).parent)]
if os.name=='nt':
 ver=build/'version.txt';n=NUMERIC_VERSION
 ver.write_text("VSVersionInfo(ffi=FixedFileInfo(filevers="+repr(n)+",prodvers="+repr(n)+",mask=0x3f,flags=2,OS=0x40004,fileType=1,subtype=0,date=(0,0)),kids=[StringFileInfo([StringTable('040904B0',[StringStruct('ProductName','Cut Save Studio'),StringStruct('FileDescription','Cut Save Studio Modern'),StringStruct('FileVersion','"+VERSION+"'),StringStruct('ProductVersion','"+VERSION+"')])]),VarFileInfo([VarStruct('Translation',[1033,1200])])])")
 command+=['--version-file',str(ver),'--icon',str(R/'assets/shared/favicon.ico')]
if sys.platform=='darwin':command+=['--osx-bundle-identifier',APP_ID,'--target-architecture','arm64' if platform.machine()=='arm64' else 'x86_64']
command.append(str(R/'desktop_entry.py'));subprocess.run(command,cwd=R,check=True)
if os.name=='nt':
 internal=out/'CutSaveStudio/_internal'
 for pattern in ('win32crypt.pyd','pywintypes*.dll'):
  if len(list(internal.rglob(pattern)))!=1:raise RuntimeError('Missing or ambiguous packaged DPAPI dependency: '+pattern)
from collect_package_notices import collect
notice_root=out/'CutSaveStudio.app/Contents/Resources' if sys.platform=='darwin' else out/'CutSaveStudio'
collect(notice_root,engines,vlc,build/'work/CutSaveStudio/PYZ-00.pyz')
if args.notices_root:
 # Long upstream Rust/V8 paths exceed NSIS/Windows path limits. Deduplicate
 # content into short filenames while retaining every source name in an index.
 dest=notice_root/'THIRD_PARTY_LICENSES'/'native-supplement';dest.mkdir(parents=True)
 index=[];origin=pathlib.Path(args.notices_root)
 for file in sorted(origin.rglob('*')):
  if not file.is_file():continue
  payload=file.read_bytes();digest=hashlib.sha256(payload).hexdigest();name=digest[:24]+'.txt'
  (dest/name).write_bytes(payload)
  index.append({'source':file.relative_to(origin).as_posix(),'file':name,'sha256':digest})
 (dest/'INDEX.json').write_text(json.dumps(index,ensure_ascii=False,indent=2),encoding='utf-8')
record={'version':VERSION,'system':platform.system(),'architecture':platform.machine(),'inputs':{x.name:{'sha256':hashlib.sha256(x.read_bytes()).hexdigest(),'bytes':x.stat().st_size} for x in inputs},'build_status':'PASS','native_acceptance':'NOT TESTED','signing':'UNSIGNED'}
(out/'build-record.json').write_text(json.dumps(record,indent=2));print(out)
