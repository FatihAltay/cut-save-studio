"""Native private candidates, never release approval. Run only on disposable CI runners.

APT/Homebrew verify package origins; resolved versions/receipts are retained for a
subsequent reproducible lock. These first native candidates remain license/test pending.
"""
import argparse, hashlib, json, os, platform, plistlib, re, shutil, subprocess, sys, urllib.request, zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app_version import VERSION, CHANNEL, APP_ID, MAC_BUILD

DENO={
 'macos-arm64':('aarch64-apple-darwin','213a2f304f04d3c9cb5220669afad138f60a5aab1fe80962abdeb8f35807a472'),
 'macos-x64':('x86_64-apple-darwin','7d4524b82bcc557fe020a1a5b56956ed42b992ae5b28026e8ad5d17329533f5f'),
 'linux-x86_64':('x86_64-unknown-linux-gnu','394f07f4da2bebe6ce6f1e7ce0fa16429b29b08c35e3fac3fe25972676dff4b2')}

def run(args, **kwargs):
    return subprocess.run(list(map(str,args)),check=True,**kwargs)

def fetch(url, sha, target):
    with urllib.request.urlopen(url,timeout=60) as response,target.open('wb') as stream:
        shutil.copyfileobj(response,stream)
    with target.open('rb') as stream: actual=hashlib.file_digest(stream,'sha256').hexdigest()
    if actual!=sha:
        raise RuntimeError('Native tool checksum mismatch')

def main(target):
    expected='arm64' if target=='macos-arm64' else 'x86_64'
    if platform.machine()!=expected or (sys.platform=='darwin')!=target.startswith('macos'):
        raise RuntimeError('Native architecture/platform mismatch')
    if os.environ.get('GITHUB_ACTIONS')!='true':
        raise RuntimeError('Provisioning allowed only in disposable GitHub runner')
    root=ROOT/'development/build/ci';root.mkdir(parents=True,exist_ok=True)
    candidate=root/'candidate';candidate.mkdir()
    slug,digest=DENO[target];archive=root/'deno.zip'
    fetch(f'https://github.com/denoland/deno/releases/download/v2.9.6/deno-{slug}.zip',digest,archive)
    with zipfile.ZipFile(archive) as z:z.extract('deno',root)
    deno=root/'deno';deno.chmod(0o755)
    vlc=root/'vlc';vlc.mkdir()
    if sys.platform=='darwin':
        # Package manager receipts include bottle source/checksum, retained with evidence.
        formula=json.loads(subprocess.check_output(['brew','info','--json=v2','ffmpeg@7']))
        if formula['formulae'][0]['versions']['stable']!='7.1.5':
            raise RuntimeError('FFmpeg formula version changed; review lock before building')
        run(['brew','install','--force-bottle','ffmpeg@7'])
        receipts=subprocess.check_output(['brew','info','--json=v2','--installed'])
        (root/'native-packages.json').write_bytes(receipts)
        arch='arm64' if target=='macos-arm64' else 'intel64'
        checksum={'arm64':'64a89d93cdd30b0e97131743e246373db82d6826ea882d265d46d74b136da2b7',
                  'intel64':'1ef6c903e2dc026d4e58ddf7b2a9ed0eb6f8caf80a9a9f46f96490340b962707'}[arch]
        dmg=root/'vlc.dmg';mount=root/'vlc-mount';mount.mkdir()
        fetch(f'https://download.videolan.org/pub/videolan/vlc/3.0.24/macosx/vlc-3.0.24-{arch}.dmg',checksum,dmg)
        run(['hdiutil','attach','-readonly','-nobrowse','-mountpoint',mount,dmg])
        try:
            native=mount/'VLC.app/Contents/MacOS'
            shutil.copytree(native/'lib',vlc/'lib',symlinks=False)
            shutil.copytree(native/'plugins',vlc/'plugins',symlinks=False)
        finally:run(['hdiutil','detach',mount])
        engines=Path(subprocess.check_output(['brew','--prefix','ffmpeg@7'],text=True).strip())/'bin'
    else:
        run(['sudo','apt-get','update'])
        packages=['ffmpeg','libvlc5','libvlccore9','vlc-plugin-base','vlc-plugin-video-output','libxcb-cursor0','libxkbcommon-x11-0','libasound2t64','xvfb','patchelf','desktop-file-utils']
        # Fix resolved versions for this transaction; save exact versions for replay/review.
        pinned=[]
        for package in packages:
            policy=subprocess.check_output(['apt-cache','policy',package],text=True)
            version=next(line.split(':',1)[1].strip() for line in policy.splitlines() if 'Candidate:' in line)
            if version=='(none)':raise RuntimeError('APT runtime unavailable: '+package)
            pinned.append(package+'='+version)
        run(['sudo','apt-get','install','-y','--no-install-recommends',*pinned])
        (root/'native-packages.txt').write_bytes(subprocess.check_output(['dpkg-query','-W']))
        for name in ('libvlc.so.5','libvlccore.so.9'):
            shutil.copyfile(Path('/usr/lib/x86_64-linux-gnu')/name,vlc/name)
        shutil.copytree('/usr/lib/x86_64-linux-gnu/vlc/plugins',vlc/'plugins',symlinks=False)
        engines=Path('/usr/bin')
    out=root/'onedir'
    run([sys.executable,ROOT/'development/build_desktop.py','--ffmpeg-root',engines,'--vlc-root',vlc,'--deno',deno,'--output',out])
    app=out/'CutSaveStudio.app' if sys.platform=='darwin' else out/'CutSaveStudio'
    exe=app/'Contents/MacOS/CutSaveStudio' if sys.platform=='darwin' else app/'CutSaveStudio'
    env={**os.environ,'PATH':'/usr/bin:/bin'}
    prefix=[] if sys.platform=='darwin' else ['xvfb-run','-a']
    run([*prefix,exe,'--scs-runtime-check',root/'runtime.json'],env=env,timeout=120)
    run([*prefix,exe,'--scs-media-check',root/'media-check'],env=env,timeout=240)
    # Headless smoke is not a video/audio/GUI native acceptance.
    if sys.platform=='darwin':
        info=app/'Contents/Info.plist'
        with info.open('rb') as f:data=plistlib.load(f)
        data.update(CFBundleShortVersionString=VERSION.split('-')[0],CFBundleVersion=MAC_BUILD,CFBundleIdentifier=APP_ID)
        with info.open('wb') as f:plistlib.dump(data,f)
        # Examine every Mach-O dependency: no Homebrew/runner-only absolute paths allowed.
        minimum=[]
        for file in app.rglob('*'):
            if not file.is_file() or file.is_symlink():continue
            kind=subprocess.check_output(['file','-b',file],text=True)
            if 'Mach-O' not in kind:continue
            if expected not in subprocess.check_output(['lipo','-archs',file],text=True).split():
                raise RuntimeError('Wrong Mach-O architecture: '+file.name)
            deps=subprocess.check_output(['otool','-L',file],text=True)
            if any(x in deps for x in ('/opt/homebrew/','/usr/local/Cellar/','/Users/runner/')):
                raise RuntimeError('Unbundled Mach-O dependency: '+file.name)
            details=subprocess.check_output(['otool','-l',file],text=True)
            for block in details.split('Load command '):
                if 'LC_BUILD_VERSION' in block:match=re.search(r'\bminos\s+(\d+(?:\.\d+)*)',block)
                elif 'LC_VERSION_MIN_MACOSX' in block:match=re.search(r'\bversion\s+(\d+(?:\.\d+)*)',block)
                else:continue
                if match:minimum.append(match.group(1))
        if not minimum:raise RuntimeError('Minimum macOS could not be determined')
        minimum_version=max(minimum,key=lambda s:tuple(map(int,s.split('.'))))
        data['LSMinimumSystemVersion']=minimum_version
        with info.open('wb') as f:plistlib.dump(data,f)
        min_os='macOS '+minimum_version+'; native acceptance pending'
        run(['codesign','--force','--deep','--sign','-',app])
        stage=root/'dmg';stage.mkdir();shutil.copytree(app,stage/app.name,symlinks=True)
        (stage/'Applications').symlink_to('/Applications')
        artifact=candidate/f'CutSaveStudio-{VERSION}-{target}.dmg'
        run(['hdiutil','create','-volname','Cut Save Studio','-srcfolder',stage,'-format','UDZO',artifact])
        signing='AD_HOC'
    else:
        appdir=root/'CutSaveStudio.AppDir';appdir.mkdir()
        shutil.copytree(app,appdir/'usr/lib/CutSaveStudio')
        (appdir/'AppRun').write_text('#!/bin/sh\nHERE="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"\nexec "$HERE/usr/lib/CutSaveStudio/CutSaveStudio" "$@"\n')
        (appdir/'AppRun').chmod(0o755)
        (appdir/'cutsavestudio.desktop').write_text('[Desktop Entry]\nType=Application\nName=Cut Save Studio\nExec=AppRun\nIcon=cutsavestudio\nCategories=AudioVideo;\n')
        icons=list((ROOT/'assets/shared').glob('*512*.png'))
        if not icons:raise RuntimeError('512px application icon missing')
        shutil.copyfile(icons[0],appdir/'cutsavestudio.png')
        tool=root/'appimagetool.AppImage'
        fetch('https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage','ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0',tool)
        tool.chmod(0o755);run([tool,'--appimage-extract'],cwd=root,stdout=subprocess.DEVNULL)
        artifact=candidate/f'CutSaveStudio-{VERSION}-linux-x86_64.AppImage'
        run([root/'squashfs-root/AppRun',appdir,artifact],env={**os.environ,'ARCH':'x86_64'})
        min_os='Ubuntu 24.04 x86_64 build baseline; glibc 2.39; X11/XWayland; FUSE2 or extract-and-run; native acceptance pending'
        signing='UNSIGNED'
    with artifact.open('rb') as stream:sha=hashlib.file_digest(stream,'sha256').hexdigest()
    (candidate/'SHA256SUMS.txt').write_text(sha+'  '+artifact.name+'\n')
    record=dict(platform='macos' if target.startswith('macos') else 'linux',architecture=('x64' if target=='macos-x64' else expected),version=VERSION,channel=CHANNEL,filename=artifact.name,size_bytes=artifact.stat().st_size,sha256=sha,minimum_os=min_os,release_notes='Private first native candidate; runtime closure and licenses require review.',download_url=None,build_status='PASS',test_status='NOT_TESTED',signing_status=signing,publication_status='NOT_PUBLISHED',license_status='REVIEW_REQUIRED')
    (candidate/'release-manifest.json').write_text(json.dumps({'schema_version':1,'artifacts':[record]},indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--target',choices=DENO,required=True);main(p.parse_args().target)
