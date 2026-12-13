"""Stable cut identities and ordered outputs, independent of presentation."""
from dataclasses import dataclass, field
import math
import uuid

@dataclass
class CutGroups:
    duration: float
    cuts: dict = field(default_factory=dict)
    outputs: dict = field(default_factory=dict)

    def bounds(self, start, end):
        if not all(math.isfinite(v) for v in (start,end)) or not 0 <= start < end <= self.duration:
            raise ValueError('invalid_time')
        return {'start_seconds':start,'end_seconds':end}

    def add(self,start,end):
        if len(self.cuts)>=20:raise ValueError('too_many_cuts')
        value=self.bounds(start,end);cid=uuid.uuid4().hex
        self.cuts[cid]=value
        if not self.outputs:self.group('Output 1')
        next(iter(self.outputs.values()))['cut_ids'].append(cid)
        return cid

    def update(self,cid,start,end):self.cuts[cid]=self.bounds(start,end)
    def group(self,name):
        oid=uuid.uuid4().hex;self.outputs[oid]={'name':name,'cut_ids':[]};return oid
    def delete(self,cid):
        del self.cuts[cid]
        for g in self.outputs.values():g['cut_ids'][:]=[x for x in g['cut_ids'] if x!=cid]
    def assign(self,cid,oid):
        if cid not in self.cuts or oid not in self.outputs:raise ValueError('invalid_group')
        for g in self.outputs.values():g['cut_ids'][:]=[x for x in g['cut_ids'] if x!=cid]
        self.outputs[oid]['cut_ids'].append(cid)
    def move(self,cid,delta):
        for g in self.outputs.values():
            ids=g['cut_ids']
            if cid in ids:
                i=ids.index(cid);j=max(0,min(len(ids)-1,i+delta));ids.insert(j,ids.pop(i));return
    def remove_group(self,oid):
        if self.outputs[oid]['cut_ids']:raise ValueError('group_not_empty')
        del self.outputs[oid]
    def preset(self,separate):
        ids=[c for g in self.outputs.values() for c in g['cut_ids']]
        self.outputs={}
        if separate:
            for i,c in enumerate(ids):self.outputs[self.group(f'Output {i+1}')]['cut_ids']=[c]
        elif ids:self.outputs[self.group('Output 1')]['cut_ids']=ids
    def ranges(self,oid):return [dict(self.cuts[c]) for c in self.outputs[oid]['cut_ids']]
    def total(self,oid):return sum(c['end_seconds']-c['start_seconds'] for c in self.ranges(oid))
    def snapshot(self):
        if not self.cuts:return []
        result=[];seen=[]
        for oid,g in self.outputs.items():
            if not g['cut_ids']:continue
            ranges=self.ranges(oid)
            for r in ranges:self.bounds(r['start_seconds'],r['end_seconds'])
            seen.extend(g['cut_ids']);result.append({'name':g['name'],'time_cuts':ranges})
        if sorted(seen)!=sorted(self.cuts):raise ValueError('invalid_group')
        return result
