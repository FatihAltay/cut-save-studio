"""Opt-in UI roles and process-private OFL fonts; no system installation."""
from pathlib import Path
import ctypes
import struct
import unicodedata
import tkinter.font as tkfont
import customtkinter as native
import localized_widgets as ctk
from widget_tree import children

FONT_ROOT=Path(__file__).parent/'assets/preview-fonts'

def coverage(path):
    """Read Unicode cmap ranges from a static sfnt, without a runtime dependency."""
    data=Path(path).read_bytes()
    u16=lambda p:struct.unpack_from('>H',data,p)[0]
    u32=lambda p:struct.unpack_from('>I',data,p)[0]
    # A .ttc collection: read the first face; its table offsets are file-absolute.
    base=u32(12) if data[:4]==b'ttcf' else 0
    tables={data[p:p+4]:u32(p+8) for p in range(base+12,base+12+u16(base+4)*16,16)}
    cmap=tables[b'cmap'];found=set()
    for p in range(cmap+4,cmap+4+u16(cmap+2)*8,8):
        if u16(p) not in (0,3):continue
        sub=cmap+u32(p+4);fmt=u16(sub)
        if fmt==12:
            for q in range(sub+16,sub+16+u32(sub+12)*12,12):
                start,end,glyph=struct.unpack_from('>III',data,q)
                found.update(range(start+(glyph==0),end+1))
        elif fmt==4:
            count=u16(sub+6)//2;ends=sub+14;starts=ends+2*count+2;deltas=starts+2*count;offsets=deltas+2*count
            for i in range(count):
                for code in range(u16(starts+i*2),u16(ends+i*2)+1):
                    delta=u16(deltas+i*2);offset=u16(offsets+i*2)
                    glyph=u16(offsets+i*2+offset+2*(code-u16(starts+i*2))) if offset else code
                    if glyph and (glyph+delta)&65535 and code!=65535:found.add(code)
    return found


class WorkspaceType:
    def __init__(self,workspace):
        from weakref import WeakKeyDictionary
        self.workspace=workspace;self.app=workspace.app;self.cache={};self.roles=WeakKeyDictionary();self.passes=WeakKeyDictionary();self.diagnostics=[]
        gdi=ctypes.WinDLL('gdi32');add=gdi.AddFontResourceExW
        add.argtypes=[ctypes.c_wchar_p,ctypes.c_uint,ctypes.c_void_p];add.restype=ctypes.c_int
        for name in ('SourceSans3-Regular.ttf','SourceSans3-Bold.ttf','SourceCodePro-Regular.ttf'):
            count=add(str(FONT_ROOT/name),0x10,None)
            self.diagnostics.append({'font':name,'private_faces_loaded':count})
            if not count:raise RuntimeError('Private font loading failed: '+name)
        families=set(tkfont.families(self.app))
        for family in ('Source Sans 3','Source Code Pro'):
            if family not in families:raise RuntimeError('Font family unavailable: '+family)
        self.coverages={'Source Sans 3':coverage(FONT_ROOT/'SourceSans3-Regular.ttf')}
        # Yu Gothic UI: Windows' Japanese UI face (Modern-only Japanese interface).
        for family,file in (('Segoe UI','segoeui.ttf'),('Arial','arial.ttf'),('Tahoma','tahoma.ttf'),('Yu Gothic UI','YuGothR.ttc')):
            path=Path('C:/Windows/Fonts')/file
            if family in families and path.exists():self.coverages[family]=coverage(path)
        self.missing=set()

    def family(self,text):
        needed={ord(c) for c in text if unicodedata.category(c)[0] in 'LM'}
        for family,glyphs in self.coverages.items():
            if needed<=glyphs:return family
        self.missing.update(needed-set.union(*self.coverages.values()))
        return 'Segoe UI'

    def font(self,family,size,weight='normal'):
        key=(family,size,weight)
        if key not in self.cache:self.cache[key]=native.CTkFont(family=family,size=size,weight=weight)
        return self.cache[key]

    def apply(self):
        panel=self.app.public_url_panel
        mono={self.app.lbl_c_metrik,self.workspace.execution_footer.metric,*panel.time_entries}
        def visit(widget):
            if isinstance(widget,(ctk.CTkLabel,ctk.CTkButton,ctk.CTkEntry,ctk.CTkOptionMenu,ctk.CTkCheckBox)):
                if widget not in self.roles:
                    old=widget.cget('font')
                    size=getattr(old,'_size',14);weight=old.cget('weight') if hasattr(old,'cget') else 'normal'
                    self.roles[widget]=(24 if size>=22 else 18 if size>=17 else 13 if isinstance(widget,ctk.CTkLabel) and size<=13 and weight!='bold' else 14,weight)
                size,weight=self.roles[widget]
                if widget in panel.tab_buttons:size,weight=15,'bold'
                try:text=str(widget.cget('text'))
                except Exception:text=str(widget.get()) if hasattr(widget,'get') else ''
                family='Source Code Pro' if widget in mono else self.family(text)
                font=self.font(family,13 if widget in mono else size,weight)
                if widget.cget('font') is not font:widget.configure(font=font)
            for child in children(widget):visit(child)
        for root in (self.workspace.home,self.app.panel_convert,getattr(self.app,'convert_left',None),panel,self.app.panel_indir,self.workspace.execution_footer,self.app.sag_frame,*getattr(self.app,'workspace_extra_roots',())):
            if root is None:continue
            # Hidden pages: styled when built, and again when they open.
            if self.passes.get(root,0)>=3 and not root.winfo_ismapped():continue
            self.passes[root]=self.passes.get(root,0)+1
            visit(root)

    def ellipsis(self,text,width,font):
        if font.measure(text)<=width:return text
        keep=max(2,len(text)//2)
        while keep>1:
            result=text[:keep]+'…'+text[-keep:]
            if font.measure(result)<=width:return result
            keep-=1
        return text[:1]+'…'+text[-1:]
