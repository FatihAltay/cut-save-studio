"""Cookie options shared by metadata, playlist and download; never reads browsers."""
from pathlib import Path
from localization import LocalizedError

def cookie_options(enabled,path, *, required=False):
 if not enabled:return {}
 if not path or not Path(path).is_file():
  if not required:return {}
  raise LocalizedError('Çerez açık: geçerli bir çerez dosyası seçin veya çerez kullanımını kapatın.')
 return {'cookiefile':str(path)}
