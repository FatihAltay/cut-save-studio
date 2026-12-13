"""Read an actual PyInstaller candidate; emit supplemental notices without changing it."""
import argparse, hashlib, importlib.metadata as md, json, shutil, subprocess, sys
from pathlib import Path
from PyInstaller.archive.readers import ZlibArchiveReader


def audit(bundle, pyz, output):
    bundle, output = Path(bundle), Path(output)
    output.mkdir(parents=True, exist_ok=False)
    licenses = output / 'licenses'; licenses.mkdir()
    modules = {name.split('.')[0] for name in ZlibArchiveReader(str(pyz)).toc}
    mapping = md.packages_distributions()
    names = sorted({dist for name in modules for dist in mapping.get(name, [])})
    rows = []
    for name in names:
        dist = md.distribution(name); copied = []
        for item in dist.files or []:
            if any(word in item.name.upper() for word in ('LICENSE', 'COPYING', 'NOTICE')) and item.suffix not in ('.py', '.pyc'):
                source = Path(dist.locate_file(item))
                if source.is_file():
                    target = licenses / name / str(item).replace('..', '_').replace(':', '_')
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source, target); copied.append(str(target.relative_to(output)))
        rows.append({'distribution': name, 'version': dist.version,
                     'license_expression': dist.metadata.get('License-Expression'),
                     'notices': copied, 'status': 'NOTICE_COLLECTED' if copied else 'NOTICE_MISSING'})
    # Exact native input inventory, not a claim that all transitive licenses are resolved.
    files = [{'file': str(p.relative_to(bundle)), 'size': p.stat().st_size,
              'sha256': hashlib.file_digest(p.open('rb'), 'sha256').hexdigest()}
             for p in bundle.rglob('*') if p.is_file()]
    for source in [Path(sys.base_prefix)/'LICENSE.txt', *bundle.rglob('license.terms')]:
        if source.is_file():
            target = licenses / ('Python-LICENSE.txt' if source.name=='LICENSE.txt' else '_'.join(source.parts[-3:]))
            shutil.copyfile(source, target)
    ffmpeg = bundle/'_internal/bin/ffmpeg.exe'
    for flag in ('-version', '-buildconf', '-L'):
        p = subprocess.run([str(ffmpeg), flag], capture_output=True, timeout=20)
        (output/('ffmpeg'+flag+'.txt')).write_bytes(p.stdout+p.stderr)
        if p.returncode: raise RuntimeError('FFmpeg audit query failed')
    result = {'candidate': str(bundle), 'python_distributions': rows, 'files': files,
              'native_license_closure': 'REVIEW_REQUIRED', 'installer_modified': False}
    (output/'inventory.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--bundle',required=True);p.add_argument('--pyz',required=True);p.add_argument('--output',required=True)
    a=p.parse_args();r=audit(a.bundle,a.pyz,a.output)
    print(json.dumps({'files':len(r['files']),'distributions':len(r['python_distributions']),
                      'missing':[x['distribution'] for x in r['python_distributions'] if not x['notices']]}))
