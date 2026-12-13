"""Refuse conversion while an independently owned Word session is open."""
import sys,json,time,subprocess
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R))
import win32com.client
from document_convert import convert_document
existing=subprocess.check_output(['powershell','-NoProfile','-Command','@(Get-Process WINWORD -ErrorAction SilentlyContinue).Count'],text=True).strip()
assert existing=='0','Do not create sentinel while user Word is open'
out=R.parent/'audit-evidence'/('word-ownership-'+str(time.time_ns()));out.mkdir()
word=win32com.client.DispatchEx('Word.Application');doc=None
try:
 doc=word.Documents.Add();doc.Content.Text='Sentinel document must stay intact';visible=word.Visible;alerts=word.DisplayAlerts
 src=R.parent/'audit-evidence/documents-1792438049870565300/Sentetik belge.docx'
 try:convert_document(src,out,'PDF',timeout=15)
 except RuntimeError:pass
 else:raise AssertionError('existing Word session accepted')
 assert word.Documents.Count==1 and 'Sentinel document' in doc.Content.Text
 assert word.Visible==visible and word.DisplayAlerts==alerts
 log=json.loads(next((out/'document-logs').glob('*.json')).read_text(encoding='utf8'))
 assert 'existing sessions are preserved' in log['stderr'] and not log['word_attached']
 (out/'result.json').write_text(json.dumps({'status':'PASS','existing_document_preserved':True,'settings_preserved':True}),encoding='utf8')
 print(out,'PASS')
finally:
 if doc:doc.Close(0)
 word.Quit()
