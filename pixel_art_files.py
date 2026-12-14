"""Write a pixel art PNG copy next to a downloaded image (no Tk; worker-safe)."""
from pathlib import Path


def save_pixel_copy(source,options,folder=None,stem=None):
    """Create '<stem>_pixel.png' in folder (default: next to source); never overwrites."""
    import pixel_art
    from PIL import Image
    source=Path(source);folder=Path(folder) if folder else source.parent
    stem=(stem or source.stem)+'_pixel'
    target=folder/(stem+'.png');n=1
    while target.exists():
        n+=1;target=folder/f'{stem}_{n}.png'
    with Image.open(source) as image:
        result=pixel_art.pixelate(image,**options)
    with open(target,'xb') as output:result.save(output,format='PNG')
    with Image.open(target) as check:check.load()
    return target


def thumbnail_transform(options):
    """For the gallery dialog: show each candidate as pixel art."""
    def transform(im):
        import pixel_art
        from PIL import Image
        small=pixel_art.pixelate(im,**dict(options,native=True))
        return small.resize(im.size,Image.Resampling.NEAREST)
    return transform
