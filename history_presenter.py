"""Translate app-generated history details at display time without rewriting records."""
import re
from localization import Message,RawText

def duration_text(value):
 parts=re.findall(r'(\d+) (sa|dk|sn)',value)
 if parts and ' '.join(n+' '+u for n,u in parts)==value:
  messages=[Message('{0} '+u,n) for n,u in parts]
  return Message(' '.join('{'+str(i)+'}' for i in range(len(messages))),*messages)
 return RawText(value)

def details_text(value):
 if not isinstance(value,str):return RawText(str(value))
 match=re.fullmatch(r'Tür: (.*?) \| Boyut: (.*?) \| Süre: (.*?)(?: \| CLIPPING UYARISI: (.*))?',value)
 if match:
  fmt,size,duration,warning=match.groups()
  detail=Message('Tür: {0} | Boyut: {1} | Süre: {2}',RawText(fmt),RawText(size),duration_text(duration))
  if warning:return Message('{0} | CLIPPING UYARISI: {1}',detail,RawText(warning))
  return detail
 if value.startswith('Hata: ') and ' | Süre: ' in value:
  error,duration=value[6:].rsplit(' | Süre: ',1)
  return Message('Hata: {0} | Süre: {1}',RawText(error),duration_text(duration))
 return Message(value)
