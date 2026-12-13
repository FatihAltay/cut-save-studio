"""Capability discovery does not claim verified cross-platform conversion."""
import shutil, sys

def capabilities():
    word=False
    if sys.platform=='win32':
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT,'Word.Application'):word=True
        except OSError:pass
    libreoffice=shutil.which('libreoffice') or shutil.which('soffice')
    return {'word':{'available':word,'enabled':word,'platform':'Windows',
                    'sources':['DOCX','RTF','ODT'],'targets':['PDF','DOCX','RTF','ODT','HTML','TXT']},
            'libreoffice':{'available':bool(libreoffice),'enabled':False,
                         'reason':'Adapter conversion/layout acceptance pending; detection alone does not enable formats.'}}
