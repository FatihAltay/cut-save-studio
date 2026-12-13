"""Human presentation only; identities always remain global indices and exact PTS."""
import bisect,math,re
from localization import Message,tr

def clock_seconds(second):
    hour,rest=divmod(int(second),3600);minute,sec=divmod(rest,60)
    return f'{hour:02}:{minute:02}:{sec:02}' if hour else f'{minute:02}:{sec:02}'

def local_frame(pts,index):
    if not 0<=index<len(pts):raise ValueError('Kare sınır dışında.')
    second=math.floor(pts[index])
    return second,index-bisect.bisect_left(pts,second)+1

def frame_label(pts,index):
    second,ordinal=local_frame(pts,index)
    return Message('{0} • {1}. kare',clock_seconds(second),ordinal)

def frame_input(pts,index):
    second,ordinal=local_frame(pts,index)
    return f'{clock_seconds(second)} • {ordinal}'

def parse_frame_input(text,pts):
    # An explicit second plus its 1-based frame ordinal, never FPS multiplication.
    parts=re.fullmatch(r'\s*(\d+:\d{2}(?::\d{2})?)\s*[•/]\s*(\d+)\s*',text)
    if not parts:raise ValueError('Zaman ve o saniyedeki kareyi girin: 00:09 • 12')
    units=list(map(int,parts[1].split(':')))
    if any(v>=60 for v in units[1:]):raise ValueError('Geçersiz zaman.')
    second=sum(v*60**i for i,v in enumerate(reversed(units)))
    ordinal=int(parts[2]);first=bisect.bisect_left(pts,second);end=bisect.bisect_left(pts,second+1)
    index=first+ordinal-1
    if ordinal<1 or not first<=index<end:raise ValueError('Bu saniyede seçilen kare yok.')
    return index

def duration_label(seconds):
    # Display precision does not alter interval endpoints.
    return tr(duration_message(seconds))

def duration_message(seconds):
    return Message('{0} sn',f'{seconds:.3f}'.rstrip('0').rstrip('.').replace('.',','))
