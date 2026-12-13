"""Original CinematicSaberTimeline drawing, with exact-index viewport adaptation."""
import tkinter as tk
import ui_theme as brand
from timeline import CinematicSaberTimeline

class DownloadTimeline(CinematicSaberTimeline):
    def __init__(self,parent,on_change,on_seek):
        self.left=0.;self.span=1.;self.playhead=0;self.on_seek=on_seek;self.enabled=False
        self.on_gesture=lambda:None;self.on_settle=lambda:None
        super().__init__(parent,1,on_change)
        self.configure(height=36,takefocus=True)
        self.bind('<Control-MouseWheel>',self.zoom)
        self.bind('<Shift-MouseWheel>',self.pan)
    def set_duration(self,count):
        self.enabled=count>0;self.total_duration=max(1,int(count));self.left=0.;self.span=self.total_duration
        self.in_point=0;self.out_point=self.total_duration;self.playhead=0;self.ciz()
    def x(self,n):return 16+(n-self.left)/self.span*max(1,self.winfo_width()-32)
    def t(self,x):return max(0,min(self.total_duration,round(self.left+(x-16)/max(1,self.winfo_width()-32)*self.span)))
    def get_coords(self):return self.x(self.in_point),self.x(self.out_point)
    def ciz(self):
        if not self.enabled:
            self.delete('all');return
        super().ciz() # original track, glow, circular handles; no parallel imitation
        x=self.x(self.playhead)
        # Playhead: a short vertical mark across the track in the workspace muted tone,
        # with the same opposite-tone shadow as the handle rings.
        c=getattr(self,'palette_override',None) or {}
        if 16<=x<=self.winfo_width()-16:
            cy=self.winfo_height()//2
            if c.get('shadow'):self.create_line(x+1,cy-9,x+1,cy+11,fill=c['shadow'],width=3)
            self.create_line(x,cy-10,x,cy+10,fill=c.get('playhead',brand.TEXT_SECONDARY),width=2)
        if self.focus_get() is self:
            self.create_line(16,self.winfo_height()-1,self.winfo_width()-16,self.winfo_height()-1,fill=c.get('focus',brand.SEPARATION),width=1)
    def on_press(self,e):
        if not self.enabled:return
        self.focus_set();self.on_gesture();a,b=self.get_coords()
        self.drag_handle='in' if abs(e.x-a)<=14 else 'out' if abs(e.x-b)<=14 else 'play'
        self.trigger_animation();self.on_drag(e)
    def on_drag(self,e):
        if not self.enabled:return
        n=self.t(e.x)
        if self.drag_handle=='in':self.in_point=max(0,min(n,self.out_point-1))
        elif self.drag_handle=='out':self.out_point=min(self.total_duration,max(n,self.in_point+1))
        elif self.drag_handle=='play':self.playhead=min(self.total_duration-1,n);self.on_seek(self.playhead)
        if self.drag_handle in ('in','out'):self.on_change(self.in_point,self.out_point)
        self.ciz()
    def on_release(self,e):
        super().on_release(e);self.on_settle()
    def zoom(self,e):
        if not self.enabled:return 'break'
        center=self.t(e.x);ratio=(center-self.left)/self.span
        self.span=max(min(4,self.total_duration),min(self.total_duration,self.span*(.75 if e.delta>0 else 4/3)))
        self.left=max(0,min(self.total_duration-self.span,center-ratio*self.span));self.ciz();return 'break'
    def pan(self,e):
        if self.enabled:self.left=max(0,min(self.total_duration-self.span,self.left+(-1 if e.delta>0 else 1)*self.span*.15));self.ciz()
        return 'break'
