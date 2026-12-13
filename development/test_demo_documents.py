"""Real isolated Word conversions; existing process ownership checked before mutation."""
import sys,json,time,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R))
from docx import Document
from docx.shared import Inches
from PIL import Image
from document_convert import convert_document,TARGETS
out=R.parent/'audit-evidence'/('documents-'+str(time.time_ns()));out.mkdir()
script=(R/'document_convert.ps1').read_text()
assert script.index('$existingWord -contains')<script.index('$word.Visible=')
assert script.index('if ($existingWord.Count')<script.index('$word=New-Object')
assert 'if ($owned)' in script
im=out/'image.png';Image.new('RGB',(160,90),'orange').save(im)
doc=Document();doc.add_heading('Türkçe belge testi',0)
doc.add_paragraph('İstanbul ığüşöç İĞÜŞÖÇ — Cut Save Studio')
doc.add_paragraph('Kalın metin').runs[0].bold=True
table=doc.add_table(rows=2,cols=2);table.cell(0,0).text='Başlık';table.cell(1,1).text='Değer 42'
doc.add_picture(str(im),width=Inches(1));doc.add_page_break();doc.add_paragraph('İkinci sayfa')
source=out/'Sentetik belge.docx';doc.save(source)
sources=[source]
for fmt in ('RTF','ODT'):sources.append(Path(convert_document(source,out/'inputs',fmt,timeout=40)))
rows=[]
for src in sources:
 sha=hashlib.sha256(src.read_bytes()).hexdigest()
 for fmt in TARGETS:
  try:
   dest=Path(convert_document(src,out/(src.suffix[1:]+'-'+fmt),fmt,timeout=40))
   log=json.loads(next((dest.parent/'document-logs').glob('*.json')).read_text(encoding='utf-8'))
   meta=json.loads(log['stdout'].strip().splitlines()[-1])
   assert meta['status']=='PASS' and 'İstanbul' in meta['text'] and 'İkinci sayfa' in meta['text']
   if fmt not in ('TXT',):assert meta['tables']>=1 and meta['images']>=1
   if fmt=='DOCX': assert 'İstanbul' in '\n'.join(p.text for p in Document(dest).paragraphs)
   if fmt=='PDF':assert dest.read_bytes().startswith(b'%PDF')
   if fmt=='TXT':assert 'İstanbul' in dest.read_text(encoding='utf-8-sig')
   rows.append(dict(source=src.suffix,target=fmt,status='PASS',bytes=dest.stat().st_size,metadata=meta))
  except Exception as e: rows.append(dict(source=src.suffix,target=fmt,status='FAIL',error=str(e)))
  (out/'results.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
  print(rows[-1]['source'],fmt,rows[-1]['status'],flush=True)
 assert hashlib.sha256(src.read_bytes()).hexdigest()==sha
print(out);assert all(r['status']=='PASS' for r in rows)
