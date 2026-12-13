"""Explicit output cadence, independent of source-frame cut identity."""
from fractions import Fraction
import math
FPS_CHOICES=('Kaynağı koru','23.976','24','25','29.97','30','50','59.94','60','100','119.88','120','144','200','239.76','240')
RATES={'23.976':'24000/1001','29.97':'30000/1001','59.94':'60000/1001','119.88':'120000/1001','239.76':'240000/1001'}
def rate(value):
 if value in (None,'','Kaynağı koru'):return None
 try:r=Fraction(RATES.get(str(value),str(value)))
 except (ValueError,ZeroDivisionError):raise ValueError('Geçerli bir proje FPS değeri seçin.') from None
 if not 1<=r<=240:raise ValueError('Proje FPS değeri 1–240 arasında olmalı.')
 return r

def expected_frames(plan):
 r=rate(plan.output.frame_rate)
 return math.ceil(Fraction(str(round(plan.duration(),9)))*r) if r else sum(c.end_frame-c.start_frame for c in plan.clips)
