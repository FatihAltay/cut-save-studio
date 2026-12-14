from localization import LocalizedError,Message
"""Explicit image fidelity options, independent from Download."""
from PIL import Image,ImageOps

def convert_image(source,dest,fmt,compressed=False,options=None):
    options=options or {};quality=int(options.get('quality',75 if compressed else 95))
    if not 1<=quality<=100:raise ValueError('Görsel kalite 1–100 olmalı.')
    formats={'PNG':'PNG','JPG / JPEG':'JPEG','WEBP':'WEBP','BMP':'BMP','TIFF':'TIFF','ICO':'ICO'}
    if fmt not in formats:raise ValueError('Desteklenmeyen görsel formatı.')
    target=formats[fmt];warnings=[]
    with Image.open(source) as original:
        im=ImageOps.exif_transpose(original) if options.get('orientation',True) else original.copy()
        max_edge=options.get('max_edge')
        if max_edge is not None:
            if type(max_edge) is not int or not 16<=max_edge<=4096:raise ValueError('image_max_edge_invalid')
            im.thumbnail((max_edge,max_edge),Image.Resampling.LANCZOS)
        if options.get('strip_personal_metadata',False):
            # Start from pixels, removing EXIF/GPS/XMP/text without changing orientation.
            # The explicit ICC copy below retains color interpretation.
            clean=Image.frombytes(im.mode,im.size,im.tobytes())
            if im.mode=='P':
                clean.putpalette(im.getpalette())
                if 'transparency' in im.info:clean.info['transparency']=im.info['transparency']
            im=clean
        resize=options.get('resize')
        if resize is not None:
            from media_resize import resolve_resize
            if options.get('size') or max_edge is not None:raise ValueError('resize_conflicting_options')
            size=resolve_resize(*im.size,resize)
            if im.mode in ('P','1'):im=im.convert('RGBA' if 'transparency' in im.info else 'RGB')
            mode=resize.get('mode','fit')
            if mode=='crop':im=ImageOps.fit(im,size,Image.Resampling.LANCZOS)
            elif mode=='pad':im=ImageOps.pad(im,size,Image.Resampling.LANCZOS,color='black')
            else:im=im.resize(size,Image.Resampling.LANCZOS)
        size=options.get('size')
        if size:
            if len(size)!=2 or min(size)<1:raise ValueError('Görsel boyutu pozitif genişlik × yükseklik olmalı.')
            im=im.resize(tuple(size),Image.Resampling.LANCZOS)
        pixel=options.get('pixel_art')
        if pixel is not None:
            # After resize/size, before alpha flattening; lazy so Classic never loads it.
            import pixel_art
            if not isinstance(pixel,dict) or set(pixel)-set(pixel_art.OPTION_KEYS):raise LocalizedError('Pixel art ayarları geçersiz.')
            if getattr(original,'is_animated',False):warnings.append('Animasyonlu görselin yalnız ilk karesi işlendi.')
            exif=im.getexif()
            im=pixel_art.apply(im,**pixel)
            if exif:im.info['exif']=exif.tobytes()
            if target=='JPEG':warnings.append('Pixel art için PNG önerilir; JPEG pikselleri bulanıklaştırır.')
        jigsaw=options.get('puzzle')
        if jigsaw is not None:
            # Cut lines go on top of the final picture (after resize and pixel art), before alpha flattening.
            import puzzle
            if not isinstance(jigsaw,dict) or set(jigsaw)-set(puzzle.OPTION_KEYS):raise LocalizedError('Puzzle ayarları geçersiz.')
            if pixel is None and getattr(original,'is_animated',False):warnings.append('Animasyonlu görselin yalnız ilk karesi işlendi.')
            exif=im.getexif()
            im=puzzle.apply(im,**jigsaw)
            if exif:im.info['exif']=exif.tobytes()
        if target in ('JPEG','BMP') and ('A' in im.getbands() or 'transparency' in im.info):
            background=options.get('alpha','Seçim gerekli')
            if background not in ('Beyaz','Siyah'):raise ValueError('Bu format şeffaflığı korumaz. Beyaz veya siyah arka planı açıkça seçin.')
            rgba=im.convert('RGBA');base=Image.new('RGB',im.size,'white' if background=='Beyaz' else 'black');base.paste(rgba,mask=rgba.getchannel('A'));im=base
        if target=='JPEG' and im.mode not in ('RGB','L','CMYK'):im=im.convert('RGB')
        kwargs={}
        if target=='JPEG':kwargs.update(quality=quality,optimize=compressed)
        if target=='WEBP':kwargs.update(quality=quality,lossless=options.get('lossless',not compressed))
        if target=='TIFF':kwargs['compression']='tiff_deflate'
        if options.get('metadata',True):
            if target in ('PNG','JPEG','WEBP','TIFF'):
                if original.info.get('icc_profile'):kwargs['icc_profile']=original.info['icc_profile']
                exif=im.getexif()
                if exif and target!='TIFF':kwargs['exif']=exif.tobytes()
                elif exif:warnings.append('TIFF: kamera EXIF alanları bu motorla güvenle aktarılamadı; piksel yönü ve ICC tercihi korunur.')
            elif original.getexif() or original.info.get('icc_profile'):warnings.append(Message('{0} çıktısında EXIF/ICC metadata korunamıyor; yön tercihi uygulandı.', target))
        if target=='ICO':warnings.append('ICO bir simge formatıdır; boyut en fazla 256×256 olur.')
        with open(dest,'xb') as output:im.save(output,format=target,**kwargs)
        with Image.open(dest) as check:check.load()
    return warnings
