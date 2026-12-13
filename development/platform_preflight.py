"""Headless source/capability preflight. Never labels native/build tests PASS."""
import json, platform, sys, importlib, tempfile, pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from document_engines import capabilities
from platform_compat import CREATE_NO_WINDOW, user_directory
rows=[]
for module in ('platform_compat','runtime_paths','audio_processing','audio_protection','edit_models','edit_engine','document_engines'):
    importlib.import_module(module);rows.append({'module':module,'import':'PASS'})
with tempfile.TemporaryDirectory(prefix='scs-platform-') as tmp:
    path=pathlib.Path(tmp)/'Türkçe & [Україна].txt';path.write_text('Save Cut Studio',encoding='utf-8')
    assert path.read_text(encoding='utf-8')=='Save Cut Studio'
print(json.dumps({'platform':platform.platform(),'architecture':platform.machine(),'python':sys.version,
  'imports':rows,'unicode_path':'PASS','flags':CREATE_NO_WINDOW,'document_engines':capabilities(),
  'build':'NOT_TESTED','installation':'NOT_TESTED','native_gui':'NOT_TESTED','real_media':'NOT_TESTED'},ensure_ascii=True,indent=2))
