"""Output grouping and safe display names, independent of owned storage paths."""
from web.channel_media import filename

def groups(spec,count):
    custom=getattr(spec,'output_groups',[])
    if custom:return [(g.name,list(g.cut_indices)) for g in custom]
    if spec.cut_output=='joined' or count==1:return [('cut-01',list(range(count)))]
    return [(f'cut-{i+1:02d}',[i]) for i in range(count)]

def archive_name(index,name,suffix):
    # Index prefix disambiguates duplicate names and prevents reserved path names.
    return f'{index+1:02d}-'+filename(name)[:80]+suffix
