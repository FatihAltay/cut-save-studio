"""Persist prepared local download outputs without saving remote URLs or cookies."""
import json,os,shutil,time,uuid
from pathlib import Path
from local_edit_queue import LocalEditQueue
from platform_compat import modern_preference_file
from edit_engine import RenderCancelled

class DownloadQueue(LocalEditQueue):
    def __init__(self,root=None):super().__init__(root or modern_preference_file('download-queue.json').parent/'download-queue')
    @staticmethod
    def digest(path):
        # The queued source is a hard link of the file the session just hashed;
        # an unchanged file is not read again in this process.
        from file_hash_cache import sha256
        return sha256(path)
    def add(self,source,specs,destination,thumbnail=None):
        if len(self.pending())>=64:raise ValueError('native_queue_limit_64')
        size=source.stat().st_size
        # Free desktop edition: no size cap; the source is hard-linked when possible.
        jid=uuid.uuid4().hex;folder=self.root/jid;folder.mkdir();saved=folder/('source'+source.suffix)
        from file_hash_cache import link
        try:link(source,saved)
        except OSError:
            if shutil.disk_usage(folder).free<size+512*1024**2:raise ValueError('insufficient_disk_space')
            shutil.copy2(source,saved)
        row=dict(id=jid,state='queued',source=str(saved),sha256=self.digest(saved),specs=specs,destination=str(destination),completed=[],updated=time.time())
        if thumbnail:
            cover=folder/('thumbnail'+Path(thumbnail).suffix);shutil.copy2(thumbnail,cover)
            row.update(thumbnail=str(cover),thumbnail_sha256=self.digest(cover))
        self.save(row);return jid
    def _run_locked(self,jid,owner,progress):
        from web.download_api import DownloadSpec
        from web.download_finish import finish
        from desktop_url_session import publish
        from output_naming import output_name
        row=json.loads((self.root/(jid+'.json')).read_text(encoding='utf-8'))
        if row['state']=='completed':raise ValueError('queue_job_completed')
        try:
            source=Path(row['source'])
            if not source.resolve().is_relative_to((self.root/jid).resolve()) or self.digest(source)!=row['sha256']:raise ValueError('queue_source_changed')
            if not Path(row['destination']).is_dir():raise ValueError('queue_output_folder_missing')
            for done in row['completed']:
                if self.digest(done['path'])!=done['sha256']:raise ValueError('queue_completed_output_changed')
            row.update(state='running',updated=time.time());self.save(row)
            for index,item in enumerate(row['specs'][len(row['completed']):],start=len(row['completed'])):
                if owner.cancelled.is_set():raise RenderCancelled()
                folder=self.root/jid/uuid.uuid4().hex;folder.mkdir();job={'folder':folder,'stage':'render','progress':None,'output_index':index,'output_count':len(row['specs']),'output_name':item['name']}
                progress(job)
                if item.get('kind')=='audio':
                    from desktop_media_download import export_audio_groups
                    target=export_audio_groups(source,folder,item['format'],[item['group']],owner,item.get('options'))[0]
                    from edit_engine import probe
                    meta=probe(target,owner)
                    result={'items':[{'duration':float(meta['format']['duration']),'audio_codec':meta['streams'][0]['codec_name']}],'decode_exit':0,'kind':'audio'}
                    job.update(result_path=target,result=result);name=item['name']
                elif item.get('kind')=='thumbnail':
                    from desktop_media_download import export_asset
                    cover=Path(row['thumbnail'])
                    if not cover.resolve().is_relative_to((self.root/jid).resolve()) or self.digest(cover)!=row['thumbnail_sha256']:raise ValueError('queue_thumbnail_changed')
                    target=export_asset(cover,folder,'artwork','PNG',owner)
                    if item.get('pixel_art'):
                        from pixel_art_files import save_pixel_copy
                        target=save_pixel_copy(target,item['pixel_art'],folder)
                    result={'items':[],'kind':'thumbnail'};job.update(result_path=target,result=result);name=item['name']
                elif item.get('kind')=='animated':
                    from output_effects import animated
                    spec=DownloadSpec.model_validate(item['spec']);finish(job,owner,source,spec)
                    target=animated(job['result_path'],folder,item['format'],owner,vertical_crop=item.get('vertical'))
                    result={'items':[],'kind':'animated','format':item['format']};job.update(result_path=target,result=result);name=item['name']
                else:
                    spec=DownloadSpec.model_validate(item['spec']);finish(job,owner,source,spec)
                    if item.get('vertical') and Path(job['result_path']).suffix.lower()!='.zip':
                        from output_effects import vertical
                        job['result_path']=vertical(job['result_path'],folder,owner)
                    result=job['result'];details=result['items'][0]
                    ranges='-'.join(f"{c.start_seconds:g}-{c.end_seconds:g}s" for c in spec.time_cuts)
                    name=output_name(item['name']+('_'+ranges if ranges else ''),width=details.get('width'),height=details.get('height'),duration=sum(x['duration'] for x in result['items']),codec=details.get('video_codec'))
                target=publish(job['result_path'],row['destination'],name,owner)
                row['completed'].append({'path':str(target),'sha256':self.digest(target),**result});row['updated']=time.time();self.save(row)
                # Only this queue's disposable render scratch, never user output.
                shutil.rmtree(folder)
            row.update(state='completed',updated=time.time());self.save(row)
            source.unlink() # release our owned retained link after every group was validated/published
            return row['completed']
        except Exception:
            row.update(state='interrupted' if owner.cancelled.is_set() else 'failed',updated=time.time());self.save(row);raise
