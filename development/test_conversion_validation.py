import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import run_dev
from document_convert import supported_targets
m=run_dev.studio
for ext in ('docx','RTF','odt'):
 assert len(supported_targets('Türkçe & [test].'+ext))==6
for ext in ('pdf','html','md','txt','mp4'):
 assert supported_targets('test.'+ext)==[]
for fmt in ('AVI','Apple ProRes 422 HQ','DNxHR (Kurgu Master)'):
 try:m.sikistirma_ayarini_dogrula('Video Dönüştür',fmt,'1200')
 except ValueError:pass
 else:raise AssertionError(fmt)
for rate in ('0','-1','oops','1.2'):
 try:m.sikistirma_ayarini_dogrula('Video Dönüştür','MP4 (Evrensel)',rate)
 except ValueError:pass
 else:raise AssertionError(rate)
for fmt in ('MOV (QuickTime)','MP4 (Evrensel)','MKV','WebM'):
 for rate in ('','1200'):m.sikistirma_ayarini_dogrula('Video Dönüştür',fmt,rate)
print('PASS source-target allowlist; ignored compression formats rejected; invalid bitrate rejected; supported combinations retained')
