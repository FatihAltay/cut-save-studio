"""One Tk animation clock; no per-widget appearance callbacks or nested updates."""
import time,tkinter as tk
from weakref import WeakKeyDictionary
import ui_theme as brand
import customtkinter as ctk
from live_theme import DARK,LIGHT

def mix(a,b,t):
 return '#'+''.join(f'{round(int(a[i:i+2],16)*(1-t)+int(b[i:i+2],16)*t):02x}' for i in (1,3,5))
def rgb_luma(color):
 values=[int(color[i:i+2],16)/255 for i in (1,3,5)]
 values=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in values]
 return sum(v*w for v,w in zip(values,(.2126,.7152,.0722)))

class ThemeTransition:
 def __init__(self,root):
  self.root=root;self.timer=None;self.samples=[];self.running=False;self.roles={};self.scroll_callbacks={}
  self.widget_cache=WeakKeyDictionary();self.item_cache=WeakKeyDictionary()
  # One Tcl dispatch per paint, instead of crossing Python/Tcl for every shape.
  # Each command remains a Tcl list; text or widget paths are never evaluated
  # as interpolated script. Destroyed popup items are harmless during a fade.
  root.tk.call('namespace','eval','::scsTheme','')
  root.tk.call('proc','::scsTheme::paint','commands',
               'foreach command $commands {catch {uplevel #0 $command}}')
  self.map_binding=root.bind('<Map>',self.widget_mapped,add='+')
 def widget_mapped(self,event):
  if not hasattr(self,'capture'):return
  widget=event.widget
  if widget in self.mapped:self.mapped[widget]=True
  elif hasattr(widget,'tk'):self.capture(widget)
 def start(self,value,reduced=False):
  requested=time.perf_counter()
  if self.timer:self.root.after_cancel(self.timer);self.timer=None
  import startup_batch
  # The startup call sees widgets whose native parts were never painted yet:
  # what it found out about their colours must not be reused.
  if getattr(self,'unpainted',False):self.widget_cache.clear();self.item_cache.clear()
  self.unpainted=startup_batch.building()
  if not self.unpainted:startup_batch.paint_all()
  self.start_palette={k:getattr(brand,k) for k in DARK};self.target=LIGHT if value=='light' else DARK
  self.value=value;self.updates=[];self.items=[];self.native=[];self.last_colors={};self.mapped={};self.geometry={};self.painters=[]
  roles={v.lower():k for k,v in self.start_palette.items()}
  # Capture first; parent propagation must not change child classification.
  def visit(w,clip=None):
   if w in self.mapped or getattr(w,'_scs_stale',False):return
   roles.update({getattr(brand,key).lower():key for key in DARK})
   mapped=bool(w.winfo_ismapped())
   # Tk reports off-viewport scroll children as mapped. Painting hundreds of
   # invisible Settings rows consumed the same budget as the visible window.
   if mapped:
    x,y=w.winfo_rootx(),w.winfo_rooty();rect=(x,y,x+w.winfo_width(),y+w.winfo_height())
    if clip is None or w.winfo_class() in ('Tk','Toplevel'):clip=rect
    else:clip=(max(clip[0],rect[0]),max(clip[1],rect[1]),min(clip[2],rect[2]),min(clip[3],rect[3]))
    mapped=clip[2]>clip[0] and clip[3]>clip[1]
   self.mapped[w]=mapped
   if callable(getattr(w,'theme_commands',None)):self.painters.append(w)
   # A hidden overflow scrollbar has a 1px allocation before its first map.
   # Preserve its requested thickness; freezing that allocation makes it unusable.
   if w.winfo_class()=='Frame' and not isinstance(w,ctk.CTkScrollbar):
    width,height=w.winfo_width(),w.winfo_height()
    # Newly constructed embedded menus may still have a 1px allocation during
    # the initial theme paint. Never freeze that provisional allocation.
    if isinstance(w,ctk.CTkOptionMenu):
     if width<=1:width=w._apply_widget_scaling(w._desired_width)
     height=w._apply_widget_scaling(w._desired_height)
    self.geometry[w]=('-width',width,'-height',height)
   options={}
   cached=self.widget_cache.get(w)
   for key in (() if cached is not None else ('fg_color','bg_color','text_color','text_color_disabled','checkmark_color','border_color','hover_color','button_color','button_hover_color','dropdown_fg_color','dropdown_hover_color','dropdown_text_color','placeholder_text_color','background','foreground','selectbackground','selectforeground','highlightbackground')):
    if key in getattr(w,'_theme_fixed_colors',{}):continue
    try:
     # CTk exposes scalar colors internally. Querying every unsupported option
     # through cget incurred thousands of Tcl exceptions during each switch.
     v=getattr(w,'_'+key,None)
     identity=(str(w),key)
     role=self.roles.get(identity) or (roles.get(v.lower()) if isinstance(v,str) else None)
     if role:options[key]=role;self.roles[identity]=role
    except (ValueError,tk.TclError,AttributeError):pass
   if cached is not None:options=cached[0]
   if options:self.updates.append((w,options))
   try:
    rows=() if cached is not None else (w.tk.splitlist(row) for row in w.tk.splitlist(w.tk.call(w._w,'configure')))
    configuration={str(row[0])[1:]:row[-1] for row in rows if len(row)>=5}
   except tk.TclError:configuration={}
   native={}
   for key in ('background','foreground','readonlybackground','disabledbackground','disabledforeground','selectbackground','selectforeground','highlightbackground','activebackground','activeforeground','insertbackground'):
    if key in getattr(w,'_theme_fixed_colors',{}):continue
    if key in configuration:
     v=str(configuration[key]);identity=(str(w),'native',key)
     role=self.roles.get(identity) or roles.get(v.lower())
     if role:native[key]=role;self.roles[identity]=role
   if cached is not None:native=cached[1]
   else:self.widget_cache[w]=(options,native)
   if native:self.native.append((w,native))
   if isinstance(w,tk.Canvas):
    for option in ('xscrollcommand','yscrollcommand'):
     callback=w.cget(option)
     if callback and (self.running or getattr(self,'preparing',False)):
      self.scroll_callbacks[(w,option)]=callback;w.configure(**{option:''})
    item_cache=self.item_cache.setdefault(w,{})
    current_items=w.find_all()
    # Checkbox fill changes semantic role when selection changes. Its canvas
    # items can keep their IDs, so a prior unselected color cache is invalid.
    if isinstance(getattr(w,'master',None),ctk.CTkCheckBox):
     item_cache.clear()
     for item in current_items:
      for key in ('fill','outline'):self.roles.pop((str(w),item,key),None)
    for old in set(item_cache)-set(current_items):item_cache.pop(old,None)
    for item in current_items:
     if item in item_cache:
      self.items.extend((w,item,key,role) for key,role in item_cache[item].items());continue
     item_cache[item]={}
     for key in ('fill','outline'):
      try:
       v=w.itemcget(item,key)
       identity=(str(w),item,key);role=self.roles.get(identity) or roles.get(v.lower())
       if role:self.items.append((w,item,key,role));self.roles[identity]=role;item_cache[item][key]=role
      except tk.TclError:pass
   # CTkFrame.winfo_children deliberately hides its drawing canvas. Walking
   # that public list leaves dark islands underneath otherwise light labels.
   for name in w.tk.splitlist(w.tk.call('winfo','children',w._w)):
    try:visit(self.root.nametowidget(name),clip)
    except KeyError:pass
  self.preparing=True;self.capture=visit;visit(self.root);self.preparing=False
  self.preparation_ms=(time.perf_counter()-requested)*1000
  # Product contract: one coordinated target paint, no intermediate fade callbacks.
  self.started=requested;self.duration=0;self.samples=[];self.running=True
  self.tick()
 def tick(self):
  self.timer=None;begin=time.perf_counter()
  # Schedule against completion, not just the start of a costly paint. Otherwise
  # a frame starting at 219 ms paints an almost-final palette, then requires an
  # extra full event-loop turn to finish a 220 ms transition.
  paint_budget=self.samples[-1]['paint_ms']/1000 if self.samples else 0
  elapsed=begin-self.started
  idle_budget=max(.016,elapsed-(self.samples[-1]['elapsed_ms']+self.samples[-1]['paint_ms'])/1000) if self.samples else .016
  p=min(1,(elapsed+paint_budget)/self.duration) if self.duration else 1
  # If one more native repaint/event-loop interval would miss the deadline,
  # publish the exact target in this frame (within the 180–250 ms contract).
  final_budget=getattr(self,'final_paint_ms',paint_budget*1000)/1000
  completion=elapsed+max(paint_budget,final_budget)+idle_budget
  if self.duration and elapsed+paint_budget>=.18 and completion+idle_budget>=self.duration:p=1
  # The first paint includes one-time invisible surfaces, so its cost cannot
  # predict subsequent visible paints. Never finalize before the minimum time.
  if self.duration and elapsed<.18:p=min(p,elapsed/self.duration)
  t=p*p*(3-2*p)
  palette={k:mix(self.start_palette[k],self.target[k],t) for k in DARK}
  if p<1:
   # A text/ground inversion cannot remain contrasting through the same gray.
   # Choose the contrasting text family for the shared surface luminance.
   light=rgb_luma(palette['SURFACE'])>.179
   palette['TEXT_PRIMARY']=LIGHT['TEXT_PRIMARY'] if light else DARK['TEXT_PRIMARY']
   palette['TEXT_SECONDARY']=palette['TEXT_PRIMARY']
  for k,v in palette.items():setattr(brand,k,v)
  brand.MEDIA_DRAG=brand.NEUTRAL_BUTTON=brand.SURFACE;brand.NEUTRAL_HOVER=brand.SEPARATION;brand.TIMELINE_TRACK=brand.BACKGROUND
  brand.install_ctk_palette(ctk)
  for w,options in self.updates:
   # Update CTk's scalar state without its recursive redraw/propagation chain.
   # Already existing native surfaces are painted below in this same callback.
   for key,role in options.items():
    if hasattr(w,'_'+key):setattr(w,'_'+key,palette[role])
  commands=[]
  for w,options in self.native:
   try:
    # Invisible surfaces need only the target palette. Preparing them once at
    # the beginning avoids a large hidden-widget repaint on the final frame.
    colors=palette if self.mapped[w] else self.target
    changed={key:colors[role] for key,role in options.items() if self.last_colors.get((w,key))!=colors[role]}
    if changed:
     # Tk Frame color configure reissues a geometry request. Use the actual
     # allocation captured for this color transaction, not a stale requested
     # size that makes nested containers alternately shrink and expand.
     arguments=[v for key,color in changed.items() for v in ('-'+key,color)]
     commands.append((w._w,'configure',*arguments,*self.geometry.get(w,())))
     for key,color in changed.items():self.last_colors[(w,key)]=color
   except tk.TclError:pass
  for w,item,key,role in self.items:
   try:
    identity=(w,item,key);color=(palette if self.mapped[w] else self.target)[role]
    if self.last_colors.get(identity)!=color:
     commands.append((w._w,'itemconfigure',item,'-'+key,color));self.last_colors[identity]=color
   except tk.TclError:pass
  for painter in self.painters:
   try:commands.extend(painter.theme_commands(palette))
   except tk.TclError:pass
  if commands:self.root.tk.call('::scsTheme::paint',tuple(commands))
  import timeline
  timeline.TIMELINE_TRACK=brand.TIMELINE_TRACK
  timeline.TIMELINE_ACCENT=brand.TIMELINE_ACCENT
  # Rebuilding the timeline would call xscrollcommand -> CTkScrollbar._draw,
  # which flushes update_idletasks internally. Existing canvas items above
  # already receive this clock's palette; no geometry redraw is needed.
  switch=getattr(self.root,'theme_switch',None)
  if switch and hasattr(switch,'transition'):switch.transition(t,self.value)
  self.samples.append({'elapsed_ms':(begin-self.started)*1000,'paint_ms':(time.perf_counter()-begin)*1000,'progress':p})
  if p<1:
   spent=time.perf_counter()-begin
   remaining=self.duration-(time.perf_counter()-self.started)-paint_budget
   self.timer=self.root.after(max(1,round(min(.016-spent,remaining)*1000)),self.tick)
  else:
   self.final_paint_ms=self.samples[-1]['paint_ms']
   import live_theme
   live_theme.mode=self.value;self.running=False;self.restore_scroll()
   # Native parts were painted past the widgets: their next configure() must
   # repaint also when the value itself did not change (localized_widgets).
   for w,options in self.native:w._scs_repaint=True
   for w,options in self.updates:w._scs_repaint=True
   for w,*rest in self.items:
    if getattr(w,'master',None) is not None:w.master._scs_repaint=True
   if hasattr(self.root,'refresh_navigation'):self.root.refresh_navigation()
   import os,json
   if os.environ.get('SCS_GUI_AUDIT'):print(json.dumps({'event':'theme','target':self.value,'preparation_ms':self.preparation_ms,'total_ms':(time.perf_counter()-self.started)*1000,'frames':self.samples}),flush=True)
 def restore_scroll(self):
  for (w,option),callback in self.scroll_callbacks.items():
   try:w.configure(**{option:callback})
   except tk.TclError:pass
  self.scroll_callbacks.clear()
 def close(self):
  if self.timer:self.root.after_cancel(self.timer)
  self.timer=None;self.running=False;self.restore_scroll()
