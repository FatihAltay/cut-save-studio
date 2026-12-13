"""Render literal clip captions, never interpolate user text into FFmpeg syntax."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

def caption_image(text,width,height,path):
    image=Image.new('RGBA',(width,height),(0,0,0,0));draw=ImageDraw.Draw(image)
    fonts=[Path('C:/Windows/Fonts/arial.ttf'),Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')]
    fontpath=next((str(p) for p in fonts if p.is_file()),None)
    if fontpath is None:raise ValueError('caption_font_unavailable')
    # Ten percent safe margins; wrap literal Unicode, including long single words.
    size=max(8,int(height*.06));limit=int(width*.8)
    while True:
        font=ImageFont.truetype(fontpath,size);lines=[]
        for paragraph in text.split('\n'):
            line=''
            for char in paragraph:
                if line and draw.textlength(line+char,font=font)>limit:lines.append(line);line=''
                line+=char
            lines.append(line)
        joined='\n'.join(lines);box=draw.multiline_textbbox((0,0),joined,font=font,spacing=2,align='center')
        if box[3]-box[1]<=height*.65 and box[2]-box[0]<=limit:break
        size-=1
        if size<6:raise ValueError('caption_too_long_for_canvas')
    x=(width-(box[2]-box[0]))/2-box[0];y=height*.9-(box[3]-box[1])-box[1]
    draw.rectangle((x+box[0]-3,y+box[1]-3,x+box[2]+3,y+box[3]+3),fill=(0,0,0,170))
    draw.multiline_text((x,y),joined,font=font,fill='white',spacing=2,align='center')
    image.save(path,'PNG')
