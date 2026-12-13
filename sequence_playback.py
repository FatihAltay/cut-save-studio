"""Private embedded libVLC player; never controls an existing VLC process."""
import sys
class SequencePlayer:
    def __init__(self,widget):
        import vlc
        self.instance=vlc.Instance('--no-video-title-show','--no-osd','--quiet')
        if self.instance is None:raise RuntimeError('Local libVLC runtime unavailable')
        self.player=self.instance.media_player_new()
        from desktop_native import bind_video
        try:bind_video(self.player,widget)
        except Exception:
            self.player.release();self.instance.release()
            raise
        self.player.video_set_mouse_input(False);self.player.video_set_key_input(False)
        self.path=None
    def open(self,path,seconds=0,end=None):
        self.player.stop();media=self.instance.media_new(str(path));self.player.set_media(media);media.release()
        if end is not None:
            # Local range playback only; rendering still uses exact source PTS.
            media=self.player.get_media()
            media.add_option(f':start-time={float(seconds):.6f}')
            media.add_option(f':stop-time={float(end):.6f}')
            media.release()
        self.path=str(path);self.player.play()
        self.pending_seek=seconds if end is None else 0
    def tick(self):
        if getattr(self,'pending_seek',0) and self.player.is_seekable():
            self.player.set_time(int(self.pending_seek*1000));self.pending_seek=0
        return max(0,self.player.get_time()/1000)
    def play_from(self,seconds):
        """Resume the visible timeline selection, including after end-of-media."""
        import vlc
        if self.player.get_state() in (vlc.State.Ended,vlc.State.Stopped):
            self.open(self.path,seconds)
        else:
            self.seek(seconds)
            self.player.set_pause(0)
    def seek(self,seconds):self.player.set_time(int(seconds*1000))
    def pause(self):
        import vlc
        if self.player.get_state() in (vlc.State.Ended,vlc.State.Stopped):
            self.open(self.path)
        else:self.player.pause()
    def close(self):self.player.stop();self.player.release();self.instance.release()
