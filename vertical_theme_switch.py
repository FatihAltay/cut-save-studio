"""Vector sun/moon switch. Top=light, bottom=dark; no emoji font dependency."""
import math,tkinter as tk
import ui_theme as brand
from localization import tr
class VerticalThemeSwitch(tk.Canvas):
 def __init__(self,parent,command):
  super().__init__(parent,width=30,height=58,bg=brand.BACKGROUND,highlightthickness=0,takefocus=True)
  self.command=command;self.value=0;self.position=1.;self.start_position=1.;self.focused=False
  self.bind('<Button-1>',self.press);self.bind('<B1-Motion>',self.motion);self.bind('<ButtonRelease-1>',self.release)
  self.bind('<space>',lambda e:self.toggle());self.bind('<Return>',lambda e:self.toggle())
  self.bind('<Up>',lambda e:self.choose(1));self.bind('<Down>',lambda e:self.choose(0))
  self.bind('<FocusIn>',lambda e:self.focus(True));self.bind('<FocusOut>',lambda e:self.focus(False))
  self.bind('<Configure>',lambda e:self.draw());self.draw()
 def focus(self,value):self.focused=value;self.draw()
 def get(self):return self.value
 def select(self):self.value=1;self.position=0.;self.draw()
 def deselect(self):self.value=0;self.position=1.;self.draw()
 def choose(self,value):
  self.start_position=self.position;self.value=value;self.command();return 'break'
 def toggle(self):return self.choose(1-self.value)
 def press(self,e):self.focus_set();self.origin=e.y;self.moved=False
 def motion(self,e):self.moved=self.moved or abs(e.y-self.origin)>4
 def release(self,e):self.choose(int(e.y<self.winfo_height()/2) if self.moved else 1-self.value)
 def transition(self,t,value):self.position=self.start_position+(int(value!='light')-self.start_position)*t;self.draw()
 def draw(self):
  self.delete('all');self.configure(bg=brand.BACKGROUND)
  w=self.winfo_width() if self.winfo_width()>1 else 30;h=self.winfo_height() if self.winfo_height()>1 else 58;x=w/2;r=min(11,w/2-3)
  self.create_rectangle(x-r,14,x+r,h-14,fill=brand.SEPARATION,outline='')
  for y in (14,h-14):self.create_oval(x-r,y-r,x+r,y+r,fill=brand.SEPARATION,outline='')
  y=14+(h-28)*self.position
  self.create_oval(x-r,y-r,x+r,y+r,fill=brand.SURFACE,outline=brand.BRAND_BLUE if self.focused else '',width=1)
  if self.position<.5:
   self.create_oval(x-3,y-3,x+3,y+3,outline=brand.TEXT_PRIMARY)
   for n in range(8):
    a=n*math.pi/4;self.create_line(x+5*math.cos(a),y+5*math.sin(a),x+7*math.cos(a),y+7*math.sin(a),fill=brand.TEXT_PRIMARY)
  else:
   self.create_oval(x-5,y-6,x+5,y+6,fill=brand.TEXT_PRIMARY,outline='');self.create_oval(x-1,y-7,x+7,y+3,fill=brand.SURFACE,outline='')
