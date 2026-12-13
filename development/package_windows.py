"""Package an already built onedir. No installation or publication is performed."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app_version import VERSION, NUMERIC_VERSION, CHANNEL


def quote(value):
    return str(value).replace('$', '$$').replace('"', '$\\"')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--bundle', required=True)
    p.add_argument('--makensis', required=True)
    p.add_argument('--output', required=True)
    a = p.parse_args()
    bundle = Path(a.bundle).resolve()
    if not (bundle / 'CutSaveStudio.exe').is_file():
        p.error('Built application missing')
    output = Path(a.output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    filename = f'CutSaveStudio-{VERSION}-windows-x64-setup.exe'
    target = output / filename
    if target.exists():
        p.error('Refusing to overwrite an existing artifact; use a fresh staging folder')
    files = sorted(x for x in bundle.rglob('*') if x.is_file())
    forbidden = ('.env', '.db', '.sqlite', '.sqlite3', 'cookies.txt')
    if any(x.name.lower() in forbidden or x.suffix.lower() in forbidden for x in files):
        p.error('Private data found in bundle')
    # Explicit ownership list: uninstall does not recursively erase an install folder.
    deletes = '\n'.join('Delete "$INSTDIR\\' + quote(x.relative_to(bundle)) + '"' for x in files)
    dirs = sorted((x for x in bundle.rglob('*') if x.is_dir()), key=lambda x: len(x.parts), reverse=True)
    removals = '\n'.join('RMDir "$INSTDIR\\' + quote(x.relative_to(bundle)) + '"' for x in dirs)
    key = f'Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\CutSaveStudio-{VERSION}'
    script = output / 'installer.nsi'
    script.write_text(f'''Unicode true
!include "MUI2.nsh"
Name "Cut Save Studio {VERSION} (Beta)"
OutFile "{quote(target)}"
InstallDir "$LOCALAPPDATA\\Programs\\CutSaveStudio\\{VERSION}"
RequestExecutionLevel user
SetCompressor /SOLID lzma
VIProductVersion "{'.'.join(map(str, NUMERIC_VERSION))}"
VIAddVersionKey "ProductName" "Cut Save Studio"
VIAddVersionKey "FileDescription" "Cut Save Studio Beta installer"
VIAddVersionKey "FileVersion" "{VERSION}"
VIAddVersionKey "LegalCopyright" "Cut Save Studio"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"
Section "Application (required)"
SectionIn RO
SetShellVarContext current
SetOutPath "$INSTDIR"
File /r "{quote(bundle)}\\*"
WriteUninstaller "$INSTDIR\\Uninstall.exe"
CreateDirectory "$SMPROGRAMS\\Cut Save Studio {VERSION}"
CreateShortcut "$SMPROGRAMS\\Cut Save Studio {VERSION}\\Cut Save Studio.lnk" "$INSTDIR\\CutSaveStudio.exe"
WriteRegStr HKCU "{key}" "DisplayName" "Cut Save Studio {VERSION} (Beta)"
WriteRegStr HKCU "{key}" "DisplayVersion" "{VERSION}"
WriteRegStr HKCU "{key}" "UninstallString" '$\\"$INSTDIR\\Uninstall.exe$\\"'
WriteRegDWORD HKCU "{key}" "NoModify" 1
WriteRegDWORD HKCU "{key}" "NoRepair" 1
SectionEnd
Section /o "Desktop shortcut"
CreateShortcut "$DESKTOP\\Cut Save Studio {VERSION}.lnk" "$INSTDIR\\CutSaveStudio.exe"
SectionEnd
Section "Uninstall"
SetShellVarContext current
{deletes}
Delete "$INSTDIR\\Uninstall.exe"
{removals}
RMDir "$INSTDIR"
Delete "$SMPROGRAMS\\Cut Save Studio {VERSION}\\Cut Save Studio.lnk"
RMDir "$SMPROGRAMS\\Cut Save Studio {VERSION}"
Delete "$DESKTOP\\Cut Save Studio {VERSION}.lnk"
DeleteRegKey HKCU "{key}"
SectionEnd
''', encoding='utf-8-sig')
    subprocess.run([a.makensis, str(script)], check=True)
    digest = hashlib.file_digest(target.open('rb'), 'sha256').hexdigest()
    record = dict(platform='windows', architecture='x64', version=VERSION, channel=CHANNEL,
                  filename=filename, size_bytes=target.stat().st_size, sha256=digest,
                  minimum_os='Windows x64; clean-system acceptance pending', release_notes='First desktop beta; not approved for public release.',
                  download_url=None, build_status='PASS', test_status='NOT_TESTED',
                  signing_status='UNSIGNED', publication_status='NOT_PUBLISHED',license_status='REVIEW_REQUIRED')
    (output / 'release-manifest.json').write_text(json.dumps({'schema_version': 1, 'artifacts': [record]}, indent=2))
    (output / 'SHA256SUMS.txt').write_text(f'{digest}  {filename}\n')
    print(target)


if __name__ == '__main__':
    main()
