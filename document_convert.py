"""Offline Word engine; constrained conversion directions with explicit losses."""
from pathlib import Path
import os,subprocess,json,uuid
from localization import tr, Message
TARGETS={'PDF':(17,'pdf'),'DOCX':(16,'docx'),'RTF':(6,'rtf'),'ODT':(23,'odt'),'HTML':(10,'html'),'TXT':(7,'txt')}

def supported_targets(source):
    return list(TARGETS) if Path(source).suffix.lower() in ('.docx','.rtf','.odt') else []
def available():
    from document_engines import capabilities
    return capabilities()['word']['enabled']
def convert_document(source,folder,target,*,timeout=180):
    source=Path(source);folder=Path(folder)
    if not supported_targets(source):raise ValueError('Bu yerel belge motorunda doğrulanan kaynaklar DOCX, RTF ve ODT. PDF→DOCX, TXT/HTML/Markdown kaynak dönüşümü etkin değil.')
    if target not in TARGETS:raise ValueError('Desteklenmeyen hedef belge formatı.')
    if not available():raise RuntimeError('Yerel Microsoft Word motoru bulunamadı. Bu özellik Word kurulu bir Windows ortamı gerektirir; belge internete gönderilmez.')
    from windows_job import PrivateJob
    folder.mkdir(parents=True,exist_ok=True)
    code,ext=TARGETS[target];out=folder/f'{source.stem[:90]}_{uuid.uuid4().hex[:12]}.{ext}'
    with out.open('xb'):pass
    shell=str(Path(os.environ['SystemRoot'])/'System32'/'WindowsPowerShell'/'v1.0'/'powershell.exe')
    script=Path(__file__).with_suffix('.ps1').read_text(encoding='utf-8').split('\n',1)[1]
    script="$Source=$env:MSP_DOCUMENT_SOURCE; $Output=$env:MSP_DOCUMENT_OUTPUT; $Format=[int]$env:MSP_DOCUMENT_FORMAT; [Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false);\n"+script
    env=os.environ.copy();env.update(MSP_DOCUMENT_SOURCE=str(source.resolve()),MSP_DOCUMENT_OUTPUT=str(out.resolve()),MSP_DOCUMENT_FORMAT=str(code))
    # Execute our bundled command text, without changing Windows execution policy.
    cmd=[shell,'-NoProfile','-NonInteractive','-Command',script]
    logs=folder/'document-logs';logs.mkdir(exist_ok=True)
    timed_out=False
    with PrivateJob() as job:
        env['MSP_DOCUMENT_JOB']=job.name
        try:
            p=subprocess.run(cmd,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=0x08000000,timeout=timeout)
            evidence={'command':cmd,'exit':p.returncode,'stderr':p.stderr.decode(errors='replace'),'stdout':p.stdout.decode(errors='replace')}
        except subprocess.TimeoutExpired as exc:
            timed_out=True
            evidence={'command':cmd,'exit':None,'timeout':timeout,'stderr':(exc.stderr or b'').decode(errors='replace'),'stdout':(exc.stdout or b'').decode(errors='replace')}
    evidence['private_job_closed']=True
    # PowerShell error records can echo the entire command, including this marker
    # as source code. Only the standalone emitted line proves attachment.
    evidence['word_attached']=any(line.strip()=='MSP_WORD_ATTACHED' for line in evidence['stderr'].splitlines())
    (logs/(out.stem+'.json')).write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
    if timed_out:
        message = 'Belge dönüşümü zaman aşımına uğradı. İşleme ait süreçler kapatıldı. Günlük: {0}' if evidence['word_attached'] else 'Word başlangıcında zaman aşımı. Süreç temizliği doğrulanamadı. Günlük: {0}'
        raise RuntimeError(tr(Message(message, str(logs))))
    if p.returncode or not out.stat().st_size:raise RuntimeError(tr(Message('Belge dönüştürülemedi. Ayrıntı: {0}\n{1}', str(logs), evidence['stderr'][-800:])))
    return str(out)
