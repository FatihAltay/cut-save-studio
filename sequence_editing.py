"""Exact clip edits over the existing EditClip model; no second media identity."""
from dataclasses import replace
from bisect import bisect_right
from math import fsum

class SequenceEdits:
    def __init__(self, sources, clips=(), history_limit=100):
        self.sources = sources
        self.clips = tuple(clips)
        self.past = []
        self.future = []
        self.history_limit = history_limit
        self.read_extra=None;self.write_extra=None;self.extra_past=[];self.extra_future=[]

    def commit(self, clips, force=False):
        clips = tuple(clips)
        for clip in clips:
            source = self.sources[clip.source_id]
            if type(clip.start_frame) is not int or type(clip.end_frame) is not int or not 0 <= clip.start_frame < clip.end_frame <= len(source.pts):
                raise ValueError('Invalid exact frame interval')
        if clips == self.clips and not force:return False
        if self.read_extra:self.extra_past.append(self.read_extra());self.extra_past=self.extra_past[-self.history_limit:];self.extra_future.clear()
        self.past.append(self.clips)
        self.past = self.past[-self.history_limit:]
        self.clips = clips
        self.future.clear()
        return True

    def undo(self):
        if not self.past:return False
        if self.read_extra:self.extra_future.append(self.read_extra());self.write_extra(self.extra_past.pop())
        self.future.append(self.clips);self.clips = self.past.pop();return True

    def redo(self):
        if not self.future:return False
        if self.read_extra:self.extra_past.append(self.read_extra());self.write_extra(self.extra_future.pop())
        self.past.append(self.clips);self.clips = self.future.pop();return True

    def split(self, index, frame):
        clip = self.clips[index]
        if not clip.start_frame < frame < clip.end_frame:
            raise ValueError('Split must be inside the clip')
        return self.commit(self.clips[:index] + (replace(clip, end_frame=frame), replace(clip, start_frame=frame)) + self.clips[index+1:])

    def trim(self, index, start, end):
        return self.commit(self.clips[:index] + (replace(self.clips[index], start_frame=start, end_frame=end),) + self.clips[index+1:])

    def move(self, index, destination):
        if not 0 <= destination < len(self.clips):raise IndexError(destination)
        clips = list(self.clips);clips.insert(destination, clips.pop(index));return self.commit(clips)

    def delete(self, index):
        clips = list(self.clips);clips.pop(index);return self.commit(clips)

    def spans(self):
        position = 0.0
        durations = []
        for index, clip in enumerate(self.clips):
            source = self.sources[clip.source_id]
            durations.append(source.boundary(clip.end_frame) - source.boundary(clip.start_frame))
            end = fsum(durations)
            yield index, position, end
            position = end

    def locate(self, seconds):
        """Final-sequence position -> source frame via exact timestamps, including VFR."""
        spans = list(self.spans())
        if not spans:raise ValueError('Sequence is empty')
        if not 0 <= seconds <= spans[-1][2]:raise ValueError('Position outside sequence')
        index = min(bisect_right([s[2] for s in spans], seconds), len(spans)-1)
        clip = self.clips[index];source = self.sources[clip.source_id]
        pts = source.boundary(clip.start_frame) + seconds - spans[index][1]
        frame = max(clip.start_frame, min(clip.end_frame-1, bisect_right(source.pts, pts)-1))
        return index, frame
