"""One monochrome vector-style icon family for the Modern editor (24-unit grid)."""
from functools import lru_cache
from PIL import Image,ImageDraw
import customtkinter as ctk

def raster(name,color):
 s=4;im=Image.new('RGBA',(24*s,24*s));d=ImageDraw.Draw(im)
 def line(points):d.line([(int(x*s),int(y*s)) for x,y in points],fill=color,width=2*s,joint='curve')
 def box(rect):d.rectangle(tuple(int(v*s) for v in rect),outline=color,width=2*s)
 def circle(rect):d.ellipse(tuple(int(v*s) for v in rect),outline=color,width=2*s)
 if name=='play':line([(8,5),(19,12),(8,19),(8,5)])
 elif name=='pause':line([(8,5),(8,19)]);line([(16,5),(16,19)])
 elif name in ('zoom_in','zoom_out'):
  circle((3,3,16,16));line([(15,15),(21,21)]);line([(6,9.5),(13,9.5)])
  if name=='zoom_in':line([(9.5,6),(9.5,13)])
 elif name=='fit':
  for pts in [[(9,4),(4,4),(4,9)],[(15,4),(20,4),(20,9)],[(4,15),(4,20),(9,20)],[(15,20),(20,20),(20,15)]]:line(pts)
 elif name=='cut':circle((3,14,9,20));circle((15,14,21,20));line([(7,15),(18,4)]);line([(17,15),(6,4)])
 elif name=='delete':box((6,7,18,21));line([(3,7),(21,7)]);line([(9,7),(9,3),(15,3),(15,7)]);line([(10,10),(10,18)]);line([(14,10),(14,18)])
 elif name in ('undo','redo'):
  line([(8,6),(3,11),(8,16)]);line([(3,11),(14,11),(18,13),(20,18)])
  if name=='redo':im=im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
 elif name=='select':line([(5,3),(5,20),(10,15),(14,22),(17,20),(13,13),(20,12),(5,3)])
 elif name=='snap':line([(5,3),(5,14),(8,19),(12,21),(16,19),(19,14),(19,3),(14,3),(14,14),(12,16),(10,14),(10,3),(5,3)])
 elif name=='video':box((3,5,16,19));line([(16,10),(22,6),(22,18),(16,14)])
 elif name=='photo':box((3,4,21,20));circle((6,7,10,11));line([(4,18),(10,12),(14,16),(17,12),(21,17)])
 elif name=='layers':line([(12,3),(22,9),(12,15),(2,9),(12,3)]);line([(2,14),(12,20),(22,14)])
 elif name=='chevron_right':line([(9,6),(15,12),(9,18)])
 elif name=='chevron_down':line([(6,9),(12,15),(18,9)])
 elif name=='settings':
  for x,y in [(5,8),(12,16),(19,10)]:line([(x,3),(x,y-2)]);line([(x,y+2),(x,21)]);circle((x-2,y-2,x+2,y+2))
 elif name in ('previous','next'):
  line([(6,4),(6,20)]);line([(18,5),(8,12),(18,19),(18,5)])
  if name=='next':im=im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
 else:raise ValueError('Unknown editor icon')
 return im

_icons={}
_palette=None

def refresh():
 """Follow the existing animated semantic theme, not CTk's fixed dark mode."""
 import ui_theme as brand
 global _palette
 colors=(brand.TEXT_PRIMARY,brand.TEXT_SECONDARY,brand.BRAND_ORANGE)
 if colors==_palette:return
 _palette=colors
 for (name,disabled,active),image in _icons.items():
  pixels=raster(name,colors[1 if disabled else 2 if active else 0])
  image.configure(light_image=pixels,dark_image=pixels)

def icon(name,disabled=False,active=False):
 import ui_theme as brand
 refresh()
 key=(name,disabled,active)
 if key not in _icons:
  pixels=raster(name,brand.TEXT_SECONDARY if disabled else brand.BRAND_ORANGE if active else brand.TEXT_PRIMARY)
  _icons[key]=ctk.CTkImage(light_image=pixels,dark_image=pixels,size=(20,20))
 return _icons[key]
