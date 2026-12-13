"""Bounded publication retry for our own empty reservation; never changes permissions."""
import os

def publish_reserved(partial,target,cancelled,report):
    original=target.stat()
    attempts=[];report['publication_attempts']=attempts
    for number,delay in enumerate((0,.1,.2,.4)):
        if cancelled.is_set() or (delay and cancelled.wait(delay)):
            from edit_engine import RenderCancelled
            raise RenderCancelled()
        current=target.stat()
        if current.st_size or (current.st_dev,current.st_ino)!=(original.st_dev,original.st_ino):
            raise RuntimeError('Output reservation changed; refusing to overwrite')
        try:
            os.replace(partial,target)
            attempts.append({'attempt':number+1,'status':'published'})
            return
        except PermissionError as exc:
            attempts.append({'attempt':number+1,'winerror':getattr(exc,'winerror',None),'status':'denied'})
            if getattr(exc,'winerror',None) not in (5,32,33) or number==3:raise
