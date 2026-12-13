"""Small image adapters reusing installed yt-dlp transport and public metadata."""
import html
from yt_dlp.extractor.twitter import TwitterIE
from yt_dlp.extractor.reddit import RedditIE

def twitter_images(status, post_id):
    media=(status.get('extended_entities') or {}).get('media') or status.get('mediaDetails') or []
    entries=[]
    for index,item in enumerate(media,1):
        if item.get('type')!='photo':continue
        url=item.get('media_url_https') or item.get('media_url')
        if not url:continue
        entries.append({'id':str(item.get('id_str',index)), 'source_index':index,
                        'photo_media_type':1,'thumbnail':url,'title':status.get('full_text','')})
    return {'id':post_id,'entries':entries}

class PhotoTwitterIE(TwitterIE):
    def _real_extract(self,url):
        post_id=self._match_id(url)
        return twitter_images(self._extract_status(post_id),post_id)

def reddit_images(data):
    metadata=data.get('media_metadata') or {};entries=[]
    for index,item in enumerate((data.get('gallery_data') or {}).get('items') or [],1):
        media=metadata.get(item.get('media_id')) or {}
        if media.get('e')!='Image' or not media.get('m','').startswith('image/'):continue
        src=media.get('s') or {};url=src.get('u')
        if url:entries.append({'id':item['media_id'],'source_index':index,'photo_media_type':1,
                               'thumbnail':html.unescape(url),'width':src.get('x'),'height':src.get('y')})
    if not entries and data.get('post_hint')=='image' and data.get('url'):
        entries=[{'id':data['id'],'photo_media_type':1,'thumbnail':data['url']}]
    return {'id':data.get('id'),'entries':entries}

class PhotoRedditIE(RedditIE):
    def _download_json(self,*args,**kwargs):
        result=super()._download_json(*args,**kwargs)
        if isinstance(result,list) and result:
            children=(result[0].get('data') or {}).get('children') or []
            if children:self._photo_post=children[0].get('data') or {}
        return result
    def _real_extract(self,url):
        self._photo_post=None
        info=super()._real_extract(url)
        return reddit_images(self._photo_post) if self._photo_post else info
