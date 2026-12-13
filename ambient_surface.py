"""Bounded, rasterised ambient surfaces; controls remain ordinary Tk widgets."""
from functools import lru_cache
import tkinter as tk
from PIL import Image, ImageDraw, ImageFilter, ImageTk, ImageChops


@lru_cache(maxsize=24)
def masks(width, height):
    """Blur geometry once, never per pointer movement or animation tick."""
    size=(width,height); result=[]
    for box in ((18,18,width*.7,height*.6),(width*.45,height*.4,width-18,height-18)):
        layer=Image.new('L',size); ImageDraw.Draw(layer).ellipse(box,fill=210)
        result.append(layer.filter(ImageFilter.GaussianBlur(18)))
    body=Image.new('L',(width*2,height*2))
    ImageDraw.Draw(body).rounded_rectangle((28,28,width*2-28,height*2-28),radius=36,fill=255)
    result.append(body.resize(size,Image.Resampling.LANCZOS))
    return tuple(result)


def render_surface(width,height,palette,active=False):
    blue,orange,body=masks(width,height)
    result=Image.new('RGB',(width,height),palette['SURFACE'])
    strength=.65 if active else .35
    for mask,color in ((blue,palette['AMBIENT_BLUE']),(orange,palette['BRAND_ORANGE'])):
        result.paste(color,(0,0,width,height),mask.point(lambda x:round(x*strength)))
    result.paste(palette['CARD_SURFACE'],(0,0,width,height),body)
    return result


@lru_cache(maxsize=24)
def archive_masks(width,height):
    """Fade to zero before the canvas edge; do not clip a bright blurred ellipse."""
    blue,orange,body=masks(width,height)
    edge=Image.new('L',(width,height))
    ImageDraw.Draw(edge).rounded_rectangle((8,8,width-9,height-9),radius=24,fill=255)
    edge=edge.filter(ImageFilter.GaussianBlur(5))
    # Explicit outer fade removes the rectangular alpha discontinuity.
    fade=Image.new('L',(width,height))
    ImageDraw.Draw(fade).rounded_rectangle((2,2,width-3,height-3),radius=22,fill=255)
    edge=ImageChops.multiply(edge,fade)
    return ImageChops.multiply(blue,edge),ImageChops.multiply(orange,edge),body


def render_archive(width,height,palette,active=False):
    blue,orange,body=archive_masks(width,height)
    result=Image.new('RGB',(width,height),palette['SURFACE'])
    # Only the narrow halo outside the opaque inner card remains visible.
    strength=.60 if active else .40
    for mask,key in ((blue,'BRAND_BLUE'),(orange,'BRAND_ORANGE')):
        result.paste(palette[key],(0,0,width,height),mask.point(lambda x:round(x*strength)))
    result.paste(palette['CARD_SURFACE'],(0,0,width,height),body)
    return result


class AmbientSurface(tk.Canvas):
    def __init__(self,master,palette):
        super().__init__(master,highlightthickness=0,bd=0,background=palette['SURFACE'])
        self.active=False;self.palette=palette;self.signature=None
        self.item=self.create_image(0,0,anchor='nw');self.photo=None
        # Repaint once the size settles instead of rasterising every step.
        self.paint_job=None
        self.bind('<Configure>',lambda e:self.schedule_paint())
    def schedule_paint(self):
        if self.paint_job is None:self.paint_job=self.after(40,self.settled_paint)
    def settled_paint(self):
        self.paint_job=None
        if self.winfo_exists():self.paint(self.palette)
    def destroy(self):
        if self.paint_job is not None:
            try:self.after_cancel(self.paint_job)
            except Exception:pass
        super().destroy()
    def paint(self,palette):
        self.palette=palette
        size=(max(64,self.winfo_width()),max(64,self.winfo_height()))
        signature=(size,self.active,palette['SURFACE'],palette['CARD_SURFACE'])
        if signature==self.signature:return
        self.signature=signature
        self.photo=ImageTk.PhotoImage(render_surface(*size,palette,self.active),master=self)
        self.itemconfigure(self.item,image=self.photo)
    def set_active(self,value):
        self.active=bool(value);self.paint(self.palette)
    def theme_commands(self,palette):
        self.paint(palette)
        return [(self._w,'configure','-background',palette['SURFACE'])]
