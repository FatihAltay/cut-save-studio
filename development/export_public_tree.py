"""Copy the tracked files into a fresh folder for the first public commit.

Why: the private repository's history still contains the removed web service,
admin and account code. Publishing a new repository whose first commit is this
export shows only the current open-source desktop edition. Nothing is pushed.

Usage:  python development/export_public_tree.py <empty target folder>
Then (owner, by hand): cd <target>; git init; git add -A; git commit -m "Initial public release"
"""
import os, re, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Internal tooling and files that contain local machine paths.
EXCLUDE_PREFIXES = ('.agents/',
                    # The public repository is the Modern edition only. The frozen
                    # Classic edition stays private and is never mixed in.
                    'classic_ui/')
EXCLUDE_FILES = {
    'development/Open-Design-Preview.ps1',
    'development/upload-feedback-acceptance.json',
    'development/web_reference.cjs',
    'development/unified-download-acceptance.json',
    # Owner-only publication steps with local machine paths; handed over separately.
    'docs/YAYIN_REHBERI.md',
    # Classic-only entry points and launchers (Modern never imports them).
    'SaveCutStudio_Classic.py',
    'classic_shared.py',
    'Cut_Save_Studio_Classic_Baslat.bat',
    'Demo_Audit_Classic.bat',
    # Tests that also assert the private Classic edition never loads a Modern
    # module; without classic_ui/ in the public tree they cannot run there.
    'development/test_ctk_scaling_replay.py',
    'development/test_split_scroll_coupling.py',
    'development/test_window_monitor_fit.py',
    # Leftovers of the retired web service (container build and port setting).
    # web/*.py stays: it is the download and conversion engine Modern imports.
    '.dockerignore',
    'web/.env.example',
}
# Public copies drop their Classic mentions; each old text must still be present.
PUBLIC_EDITS = {
    'README.md': [('.venv\\Scripts\\python SaveCutStudio_Classic.py         # Klasik\n', '')],
    'CONTRIBUTING.md': [
        ('4. Klasik arayüz (`classic_ui/`) bilerek dondurulmuştur; yalnız hata düzeltmeleri kabul edilir.\n', ''),
        ('5. Pull request', '4. Pull request')],
    '.github/workflows/desktop-smoke.yml': [("      - 'classic_ui/**'\n", '')],
    'DESKTOP_RELEASE.md': [('Classic is frozen. Advertising', 'Advertising')],
    'development/FILE_DROP_ACCEPTANCE.md': [
        ('The packaged Modern desktop is covered. The frozen `classic_ui` reference was not\nchanged. Native',
         'The packaged Modern desktop is covered. Native')],
}
CLASSIC_CODE = re.compile(r'SaveCutStudio_Classic|classic_ui|classic_shared')
SELF = 'development/export_public_tree.py'  # contains the secret patterns themselves
SECRET = re.compile(r'(AIza[0-9A-Za-z_-]{30,}|sk_live_|ghp_[0-9A-Za-z]{30}|github_pat_|-----BEGIN [A-Z ]*PRIVATE KEY'
                    r'|GOCSPX-|apps\.googleusercontent\.com)')
LOCAL_PATH = re.compile(r'[A-Za-z]:[\\/]+Users[\\/]+[^\\/\s"\']+', re.I)


def tracked():
    out = subprocess.run(['git', 'ls-files', '-z'], cwd=ROOT, capture_output=True, check=True).stdout
    return [p for p in out.decode('utf-8').split('\0') if p]


def main(target):
    target = Path(target).resolve()
    if target.exists() and any(target.iterdir()):
        raise SystemExit('Target folder must be empty: %s' % target)
    copied, skipped, findings = 0, [], []
    for rel in tracked():
        if rel.startswith(EXCLUDE_PREFIXES) or rel in EXCLUDE_FILES:
            skipped.append(rel); continue
        src = ROOT / rel
        if not src.is_file():
            continue
        dst = target / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst); copied += 1
        try:
            text = src.read_text(encoding='utf-8')
        except (UnicodeDecodeError, OSError):
            continue
        if rel in PUBLIC_EDITS:
            for old, new in PUBLIC_EDITS[rel]:
                if text.count(old) != 1:
                    findings.append(('public-edit-missing', rel)); continue
                text = text.replace(old, new)
            with open(dst, 'w', encoding='utf-8', newline='') as handle:
                handle.write(text)
        if CLASSIC_CODE.search(text) and rel != SELF:
            findings.append(('classic-reference', rel))
        if SECRET.search(text) and rel != SELF:
            findings.append(('secret-pattern', rel))
        if LOCAL_PATH.search(text):
            findings.append(('local-path', rel))
    print('copied %d files, skipped %d' % (copied, len(skipped)))
    for kind, rel in findings:
        print('CHECK %s: %s' % (kind, rel))
    print('EXPORT ' + ('CLEAN' if not findings else 'REVIEW_NEEDED'))
    return 0 if not findings else 1


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1]))
