"""Modern-only public URL tool. No cookies, automatic retries or access fallback."""
import tkinter as tk
from tkinter import filedialog
from pathlib import Path
import time
from bisect import bisect_left
import localized_widgets as ctk
import localization
from localization import RawText, tr
from desktop_url_download import DesktopJob, public_url, desktop_premium

TEXT={
'title':('Video indir','Download video','تنزيل فيديو'),
'res':('Çözünürlük','Resolution','الدقة'),'fps':('FPS','FPS','معدل الإطارات'),
'container':('Çıktı biçimi','Container','صيغة الإخراج'),
'video':('Video codec','Video codec','ترميز الفيديو'),'audio':('Ses codec','Audio codec','ترميز الصوت'),
'full_tab':('Tam video','Full video','الفيديو الكامل'),'cut_tab':('Kesitli video','Video cuts','مقاطع الفيديو'),
'auto':('Otomatik','Automatic','تلقائي'),'whole':('Tüm video','Entire video','الفيديو كاملاً'),
'cuts':('Belirli kesitler','Selected cuts','مقاطع محددة'),'add':('Kesit ekle','Add cut','إضافة مقطع'),
'separate':('Ayrı dosyalar (ZIP)','Separate files (ZIP)','ملفات منفصلة (ZIP)'),
'joined':('Tek videoda birleştir','Join into one video','دمج في فيديو واحد'),
'start':('İndirmeyi başlat','Start download','بدء التنزيل'),'cancel':('İptal','Cancel','إلغاء'),
'folder':('Çıktı klasörü','Output folder','مجلد الإخراج'),
'ready':('Public HTTP/HTTPS video bağlantısı yapıştır.','Paste a public HTTP/HTTPS video link.','ألصق رابط فيديو HTTP/HTTPS عاماً.'),
'inspect':('Bağlantı inceleniyor…','Inspecting link…','جارٍ فحص الرابط…'),
'busy':('İşleniyor…','Processing…','جارٍ المعالجة…'),
'invalid':('Bağlantıyı ve seçimleri kontrol et.','Check the link and selections.','تحقق من الرابط والخيارات.'),
'audio_only':('Bu kaynak yalnız ses içeriyor. Çıktılardan bir ses biçimi seçip indirmeyi başlat.','This source has audio only. Choose an audio output format and start the download.','هذا المصدر يحتوي على صوت فقط. اختر صيغة صوت للإخراج وابدأ التنزيل.'),
'no_media':('Bu bağlantıda indirilebilir video veya ses bulunamadı.','No downloadable video or audio was found at this link.','لم يتم العثور على فيديو أو صوت قابل للتنزيل في هذا الرابط.'),
'recover':('Hazırlanmış indirmeleri kurtar','Recover prepared downloads','استعادة التنزيلات المجهزة'),
'blocked':('Kaynak erişimi reddetti veya doğrulama istiyor. İşlem durduruldu.','The source denied access or requires verification. Processing stopped.','رفض المصدر الوصول أو طلب التحقق. تم إيقاف العملية.'),
'error':('İşlem tamamlanamadı. Kaynak şu anda kullanılamıyor olabilir.','Could not complete the operation. The source may be unavailable.','تعذّر إكمال العملية. قد يكون المصدر غير متاح حالياً.'),
'runtime':('YouTube için Deno çalışma zamanı hazır değil.','The Deno runtime required for YouTube is unavailable.','بيئة Deno المطلوبة لـ YouTube غير متاحة.'),
'locked':('8K · Premium gerekli 🔒','8K · Premium required 🔒','8K · يتطلب Premium 🔒'),
'saved':('Kaydedildi','Saved','تم الحفظ'),'cancelled':('İptal edildi','Cancelled','تم الإلغاء')}

_preview_text_lookup=None
def text(key):
    # Opt-in presentation catalog; captured tooltip callables keep this identity.
    if _preview_text_lookup is not None:return _preview_text_lookup(key)
    return RawText(TEXT[key][{'tr':0,'ar':2}.get(localization.language,1)])
def seconds(value):
    parts=value.strip().split(':')
    if not 1<=len(parts)<=3:raise ValueError('invalid_time')
    import math
    nums=[float(x) for x in parts]
    if any(not math.isfinite(x) or x<0 for x in nums) or any(x>=60 for x in nums[1:]):raise ValueError('invalid_time')
    return sum(v*60**i for i,v in enumerate(reversed(nums)))

from download_workspace_model import CutGroups
from desktop_url_session import WorkspaceSession
from download_range_timeline import DownloadTimeline
import ui_theme as brand
from ui_tooltip import Tooltip

TEXT.update({
'resolve':('Çözümle','Resolve','تحليل'),
'resolve_hint':('Bağlantıyı çözümlemek için Çözümle’ye basın.','Press Resolve to read the link.','اضغط «تحليل» لقراءة الرابط.'),
'resolving':('Çözümleniyor…','Resolving…','جارٍ التحليل…'),
'generic_prepare':('Bu kaynakta süreyi öğrenmek için dosya hazırlanıyor…','This source needs local file preparation to determine its duration…','يتطلب هذا المصدر تجهيز الملف محلياً لمعرفة مدته…'),
'bounds_help':('IN dahil, OUT hariç zaman sınırıdır. Üst satır son dahil kareyi gösterir.','IN is inclusive; OUT is exclusive. The line above shows the last included frame.','البداية مشمولة والنهاية غير مشمولة. يعرض السطر أعلاه آخر إطار مشمول.'),

'first':('Başa git · Home','Go to start · Home','البداية · Home'),
'last':('Son kare · End','Last frame · End','الإطار الأخير · End'),
'back_second':('−1 saniye · Ctrl+←','−1 second · Ctrl+←','ثانية للخلف · Ctrl+←'),
'next_second':('+1 saniye · Ctrl+→','+1 second · Ctrl+→','ثانية للأمام · Ctrl+→'),
'back_frame':('Önceki kare · ←','Previous frame · ←','الإطار السابق · ←'),
'next_frame':('Sonraki kare · →','Next frame · →','الإطار التالي · →'),
'scrub_sound':('Gezinmede ses örneği','Audio while scrubbing','صوت أثناء التنقل'),
'enlarge':('Önizlemeyi büyüt/küçült','Expand/shrink preview','تكبير/تصغير المعاينة'),
'frame_loading':('Kare hazırlanıyor…','Preparing frame…','جارٍ تجهيز الإطار…'),
'frame_error':('Kesin kare önizlemesi hazırlanamadı.','Exact frame preview unavailable.','تعذّرت معاينة الإطار الدقيق.'),
'approximate':('Hızlı yaklaşık önizleme','Fast approximate preview','معاينة سريعة تقريبية'),

'new_range':('Yeni kesit seç','Select new cut','تحديد مقطع جديد'),
'prepare':('Video hazırlanıyor…','Preparing video…','جارٍ تجهيز الفيديو…'),
'legacy':('Ses / Fotoğraf / Kuyruk','Audio / Photo / Queue','الصوت / الصور / قائمة الانتظار'),
'play':('Oynat / Duraklat · Space','Play / Pause · Space','تشغيل / إيقاف مؤقت · Space'),
'mute':('Ses / Sessiz','Sound / Mute','الصوت / كتم الصوت'),
'preview_cut':('Kesiti önizle','Preview cut','معاينة المقطع'),
'preview_output':('Çıktıyı önizle','Preview output','معاينة الإخراج'),
'outputs':('Çıktılar','Outputs','المخرجات'),'new_output':('Çıktı ekle','Add output','إضافة إخراج'),
'group':('Çıktı','Output','إخراج'),'cut':('Kesit','Cut','مقطع'),
'all_join':('Hepsini birleştir','Join all','دمج الكل'),
'all_separate':('Her kesit ayrı dosya','One file per cut','ملف لكل مقطع'),
'update':('Seçili kesiti güncelle','Update selected cut','تحديث المقطع المحدد'),
'zoom':('Ctrl + tekerlek: yakınlaştır • Shift + tekerlek: kaydır','Ctrl + wheel: zoom • Shift + wheel: pan','Ctrl + العجلة: تكبير • Shift + العجلة: تحريك'),
'player_error':('Önizleme oynatıcısı açılamadı. Yerel libVLC kurulumu gerekli.','Preview player unavailable. A local libVLC installation is required.','مشغّل المعاينة غير متاح. يلزم تثبيت libVLC محلياً.'),
'stop':('Durdur','Stop','إيقاف'),'empty':('Henüz kesit yok. Tüm video kaydedilir.','No cuts yet. The entire video will be saved.','لا توجد مقاطع بعد. سيتم حفظ الفيديو كاملاً.'),
'disk':('Geçici hazırlık için en az 2 GB boş alan gerekli.','At least 2 GB of free temporary space is required.','يلزم توفر 2 غيغابايت على الأقل من المساحة المؤقتة.'),
'prepared':('Önizleme hazır','Preview ready','المعاينة جاهزة'),
'folder':('Çıktı klasörünü seç','Choose output folder','اختيار مجلد الإخراج')})
import site_support
for _key in site_support.KEYS:TEXT[_key]=tuple(site_support.rows(_code)[_key] for _code in ('tr','en','ar'))

def time_label(value):
    ms=round(value*1000);s,ms=divmod(ms,1000);m,s=divmod(s,60);h,m=divmod(m,60)
    return f'{h:02}:{m:02}:{s:02}.{ms:03}'

from url_workspace_navigation import PreviewNavigation

def fps_label(value):
    """29.97002997 -> '29.97', 30.0 -> '30'; the panel maps labels back to exact rates."""
    return f'{float(value):.3f}'.rstrip('0').rstrip('.')

class URLPanel(PreviewNavigation,ctk.CTkFrame):
    """One embedded workspace; no Toplevel and no remote URL sent to VLC."""
    def __init__(self,app,url=''):
        super().__init__(app.orta_kapsayici,fg_color='transparent')
        self.cut_mode=False;self.media_mode="video";self.asset_job=None
        self.app=app;self.closed=False;self.session=None;self.operation=None;self.player=None
        self.metadata=None;self.inspected='';self.last='';self.changed_at=0;self.pending=None
        self.model=CutGroups(1);self.selected=None;self.preview_queue=[];self.preview_index=0;self.range_playback=False
        self.shell=ctk.CTkFrame(self,fg_color='transparent',width=960);self.shell.pack(fill='both',expand=True)
        tk.Misc.bind(self,'<Configure>',self.fit_shell,add='+')
        self.folder=Path(app.hedef_klasor);self.url=tk.StringVar(value=url);self.bound_language=localization.language
        self.text_widgets=[];self.wide=None;self.muted=False;self.busy_progress=False
        self.footer=ctk.CTkFrame(self.shell,fg_color=brand.SURFACE);self.footer.pack(side='bottom',fill='x',padx=12,pady=8)
        self.folder_label=ctk.CTkLabel(self.footer,text='',anchor='w');self.folder_label.pack(fill='x',padx=12)
        self.folder_tip=Tooltip(self.folder_label,lambda:RawText(str(self.folder)))
        self.folder_text()
        actions=ctk.CTkFrame(self.footer,fg_color='transparent');actions.pack(fill='x',padx=12,pady=8)
        actions.grid_columnconfigure((0,1,2),weight=1)
        self.btn(actions,'folder',self.pick_folder).grid(row=0,column=0,sticky='ew',padx=(0,8))
        self.start_button=self.btn(actions,'start',self.download);self.start_button.grid(row=0,column=1,sticky='ew',padx=4)
        self.btn(actions,'cancel',self.cancel).grid(row=0,column=2,sticky='ew',padx=(8,0))
        self.result_label=ctk.CTkLabel(self.footer,text='',anchor='w',wraplength=700);self.result_label.pack(fill='x',padx=12)
        self.progress=ctk.CTkProgressBar(self.footer,height=4);self.progress.pack(fill='x',padx=12,pady=(0,8));self.progress.set(0)
        self.body=ctk.CTkScrollableFrame(self.shell,fg_color='transparent');self.body.pack(fill='both',expand=True,padx=12);self.body._parent_canvas.configure(yscrollincrement=24)
        brand_area=ctk.CTkFrame(self.body,fg_color='transparent');brand_area.pack(fill='x',pady=(16,8))
        ctk.CTkLabel(brand_area,text=RawText(brand.PRODUCT_NAME),font=ctk.CTkFont(size=16,weight='bold')).pack(anchor='w')
        ctk.brand_subtitle(brand_area).pack(anchor='w')
        head=ctk.CTkFrame(self.body,fg_color='transparent');head.pack(fill='x',pady=(8,12))
        self.label(head,'title',font=ctk.CTkFont(size=22,weight='bold')).pack(side='left')

        tabs=ctk.CTkFrame(self.body,fg_color='transparent');tabs.pack(fill='x',pady=(0,12))
        self.tab_buttons=[]
        for selected,key in [(False,'full_tab'),(True,'cut_tab')]:
            b=self.btn(tabs,key,lambda v=selected:self.switch_mode(v));b.grid(row=0,column=int(selected),sticky='ew',padx=4,pady=4);self.tab_buttons.append(b)
            b.bind('<Left>',lambda e:self.switch_mode(False));b.bind('<Right>',lambda e:self.switch_mode(True))
        from unified_download_ui import install_modes
        install_modes(self,tabs)
        self.entry=ctk.CTkEntry(self.body,textvariable=self.url,height=42,placeholder_text='https://…');self.entry.pack(fill='x',pady=(0,12))
        # The link is resolved in the background as soon as it is pasted; the
        # result is shown when Resolve (or Enter) is pressed, so it often appears at once.
        self.revealed=False;self.reveal_value=None;self.quick=None;self.card=None
        self.entry.bind('<Return>',self.resolve_now,add='+')
        self.status=ctk.CTkLabel(self.body,text=text('ready'),anchor='w',justify='left',wraplength=500);self.status.pack(fill='x',pady=(0,12))
        self.main=ctk.CTkFrame(self.body,fg_color='transparent');self.main.pack(fill='x')
        self.main.grid_columnconfigure(0,weight=1)
        self.viewer=ctk.CTkFrame(self.main,fg_color='transparent');self.viewer.grid(row=0,column=0,sticky='nsew')
        self.surface=tk.Frame(self.viewer,bg='black',height=300);self.surface.pack(fill='x');self.surface.pack_propagate(False)
        self.navigation_init()
        self.clock=ctk.CTkLabel(self.viewer,text='00:00:00.000 / 00:00:00.000');self.clock.pack(fill='x')
        self.timeline=DownloadTimeline(self.viewer,self.range_changed,self.timeline_seek);self.timeline.pack(fill='x',pady=(4,8))
        self.navigation_controls(self.viewer)
        self.controls.pack(before=self.clock,pady=12)
        self.label(self.viewer,'zoom',font=ctk.CTkFont(size=11)).pack(fill='x')
        times=ctk.CTkFrame(self.viewer,fg_color='transparent');times.pack(fill='x',pady=12)
        times.grid_columnconfigure((1,3),weight=1)
        self.time_entries=[];self.in_var=tk.StringVar(value='');self.out_var=tk.StringVar(value='')
        for i,(name,var) in enumerate([('IN',self.in_var),('OUT',self.out_var)]):
            ctk.CTkLabel(times,text=name,width=28).grid(row=0,column=i*2,padx=(0,4))
            entry=ctk.CTkEntry(times,textvariable=var,width=120);self.time_entries.append(entry);entry.grid(row=0,column=i*2+1,sticky='ew',padx=(0,8))
            entry.bind('<Return>',self.apply_range);entry.bind('<FocusOut>',self.apply_range)
            Tooltip(entry,lambda:text('bounds_help'))
        row=ctk.CTkFrame(self.viewer,fg_color='transparent');row.pack(fill='x',pady=(0,12))
        for key,fn in [('new_range',self.new_range),('add',self.add_cut),('preview_cut',self.preview_cut)]:self.btn(row,key,fn).pack(side='left',padx=(0,12))
        self.options=ctk.CTkFrame(self.body,fg_color=brand.SURFACE);self.vars={};self.menus={};self.option_cells=[]
        for key in ['res','fps','container','video','audio']:
            cell=ctk.CTkFrame(self.options,fg_color='transparent');self.option_cells.append(cell)
            self.label(cell,key,anchor='w').pack(fill='x',padx=8,pady=(12,4))
            self.vars[key]=tk.StringVar(value=str(text('auto')))
            self.menus[key]=ctk.CTkOptionMenu(cell,variable=self.vars[key],values=[str(text('auto'))],font=ctk.CTkFont(size=16 if localization.language=='ar' else 14),command=lambda _,k=key:self.change(k))
            self.menus[key].configure(height=36)
            self.menus[key].pack(fill='x',padx=12,pady=(0,12))

        self.size_info=ctk.CTkLabel(self.body,text='',anchor='w',justify='left',wraplength=700,text_color=brand.TEXT_SECONDARY)
        self.size_info.pack(fill='x',pady=(0,8));self.after(600,self.size_tick)
        # Shown only while the local journal has something to recover.
        self.recover_button=ctk.CTkButton(self.body,text=text('recover'),command=self.recover_downloads);self.text_widgets.append((self.recover_button,'recover'))

        self.cut_section=ctk.CTkFrame(self.body,fg_color='transparent');self.cut_section.pack(fill='x')
        self.audio_only=False;self.fps_choice=False;self.asset_reported=True;self.refresh_recover()
        self.label(self.cut_section,'cuts',font=ctk.CTkFont(size=17,weight='bold'),anchor='w').pack(fill='x',pady=(16,8))
        self.cutlist=ctk.CTkFrame(self.cut_section,fg_color='transparent');self.cutlist.pack(fill='x')
        presets=ctk.CTkFrame(self.cut_section,fg_color='transparent');presets.pack(fill='x',pady=12)
        for key,separate in [('all_join',False),('all_separate',True)]:self.btn(presets,key,lambda s=separate:self.preset(s)).pack(side='left',padx=(0,12))
        self.label(self.cut_section,'outputs',font=ctk.CTkFont(size=17,weight='bold'),anchor='w').pack(fill='x',pady=(8,8))
        self.groups=ctk.CTkFrame(self.cut_section,fg_color='transparent');self.groups.pack(fill='x')
        self.btn(self.cut_section,'new_output',self.add_group).pack(anchor='w',pady=12)
        self.options.pack(fill='x',pady=12)
        tk.Misc.bind(self.main,'<Configure>',self.layout,add='+');self.after(80,self.layout)
        tk.Misc.bind(self.body,'<Configure>',self.layout,add='+')
        self.bind('<Destroy>',lambda e:self.close() if e.widget is self else None,add='+')
        app.bind('<Destroy>',lambda e:self.close() if e.widget is app else None,add='+')
        self.bind('<Unmap>',lambda e:self.stop() if e.widget is self else None,add='+')
        from download_extras_ui import install as install_extras
        install_extras(self)
        self.refresh_lists();self.scope_wheel();self.reset_controls();self.switch_mode(False);self.after(80,self.poll)
        # One URL worker waits with yt-dlp loaded, so the first link resolves ~2 s sooner.
        self.after(1500,self.warm_worker)
    def warm_worker(self):
        try:
            from desktop_url_download import DesktopRenderer
            DesktopRenderer.warm_worker()
            import hardware_encoding
            hardware_encoding.warm()  # GPU encoder check in the background, before the first conversion
        except Exception:
            pass
    def switch_mode(self,cut):
        if getattr(self,"asset_job",None) and not self.asset_job.done.is_set():return
        if cut and getattr(self,'audio_only',False):return # no video timeline to cut on
        self.cut_mode=bool(cut)
        for i,b in enumerate(self.tab_buttons):
            b.configure(fg_color=brand.SEPARATION if i==int(cut) else brand.SURFACE_RAISED,text_color=brand.BRAND_BLUE if i==int(cut) else brand.TEXT_PRIMARY)
        from unified_download_ui import sync_layout
        sync_layout(self)
        if cut and self.media_mode!='artwork':
            self.ensure_preview()
        else:
            self.main.pack_forget();self.cut_section.pack_forget();self.stop()
            if self.frames:self.frames.discard()
            if self.frames and not self.exact:self.release_player()
            if self.operation=='prepare':
                self.mode_cancelled_prepare=True
                self.session.cancel()
    def ensure_preview(self):
        if self.media_mode=='artwork' or self.audio_only or not self.cut_mode or not self.metadata or self.operation or self.player:return
        self.mode_cancelled_prepare=False
        self.session.start('preview');self.operation='prepare'
        self.status.configure(text=text('prepare'));self.start_button.configure(state='disabled')
    def btn(self,parent,key,fn):
        style=brand.primary_style() if key=='start' else dict(fg_color=brand.SURFACE_RAISED,hover_color=brand.SEPARATION,text_color=brand.TEXT_PRIMARY,border_width=0)
        style.update(height=36,width=130,font=ctk.CTkFont(size=16 if localization.language=='ar' else 14))
        w=ctk.CTkButton(parent,text=text(key),command=fn,**style);self.text_widgets.append((w,key));return w
    def label(self,parent,key,**kw):
        kw.setdefault('font',ctk.CTkFont(size=16 if localization.language=='ar' else 14))
        w=ctk.CTkLabel(parent,text=text(key),**kw);self.text_widgets.append((w,key));return w
    def fit_shell(self,event):
        width=self.winfo_width()/self._get_widget_scaling()
        import math
        padding=max(0,math.ceil((width-getattr(self,'max_width',820))/2))  # polish layer sets a shared page width
        key=(padding,self._get_widget_scaling())
        if getattr(self,'_shell_fit',None)!=key:
            self._shell_fit=key
            self.shell.pack(fill='both',expand=True,padx=padding)
    def layout(self,event=None):
        width=self.body.winfo_width()/self._get_widget_scaling();self.wide=False
        self.status.configure(wraplength=max(220,int(width)-24));self.result_label.configure(wraplength=max(220,int(width)-24))
        self.surface.configure(height=350 if self.large_preview else 210)
        nav_cols=8 if width>=470 else 4
        for i,button in enumerate(self.nav_buttons):button.grid(row=i//nav_cols,column=i%nav_cols,padx=4,pady=3)
        cols=2
        for i in range(5):self.options.grid_columnconfigure(i,weight=1 if i<cols else 0)
        # FPS is shown only when the source offers a real choice (e.g. 30 and 60).
        fps=getattr(self,'fps_choice',False)
        for i,cell in enumerate(self.option_cells):
            if i==0:cell.grid(row=0,column=0,columnspan=1 if fps else 2,sticky='ew',padx=4,pady=4)
            elif i==1 and fps:cell.grid(row=0,column=1,sticky='ew',padx=4,pady=4)
            else:cell.grid_remove()
        self.outputs_ui.layout()
    def scope_wheel(self):
        # A private bindtag precedes CTk handlers and is applied only to this body.
        if not hasattr(self,'wheel_tag'):
            self.wheel_tag='URLWorkspaceWheel'+str(id(self))
            self.bind_class(self.wheel_tag,'<MouseWheel>',self.wheel)
        def walk(w):
            for name in w.tk.splitlist(w.tk.call('winfo','children',w._w)):
                try:walk(w.nametowidget(name))
                except KeyError:pass
            if w is not self.timeline and self.wheel_tag not in w.bindtags():
                w.bindtags((self.wheel_tag,*w.bindtags()))
        walk(self.body)
    def wheel(self,e):
        if e.state&4:return None
        self.body._parent_canvas.yview_scroll(-int(e.delta/120) if abs(e.delta)>=120 else (-1 if e.delta>0 else 1),'units');return 'break'
    def folder_text(self):self.folder_label.configure(text=RawText('… / '+self.folder.name))
    def pick_folder(self):
        value=filedialog.askdirectory(parent=self.app,initialdir=str(self.folder))
        if value:self.folder=Path(value);self.folder_text()
    def reset_controls(self):
        for k in self.vars:self.set_values(k,[str(text('auto'))]);self.menus[k].configure(state='disabled')
        self.start_button.configure(state='disabled');self.navigation_enabled(False)
    def set_values(self,key,values):
        self.menus[key].configure(values=values or [str(text('auto'))]);self.vars[key].set((values or [str(text('auto'))])[0])
    def change(self,key):
        if not self.metadata or self.audio_only:return
        q=self.metadata['quality'];auto=str(text('auto'))
        r=next((x for x in q['resolutions'] if self.labels[x['value']]==self.vars['res'].get()),None)
        if r is None:return
        if r['locked']:self.status.configure(text=text('locked'));self.start_button.configure(state='disabled');return
        if key=='res':
            self.fps_map={fps_label(x):x for x in r['fps']};fps=list(self.fps_map)
            self.set_values('fps',[auto,*fps])
            # One or zero source rates: "Automatic" already means that rate.
            choice=len(fps)>1
            if choice!=self.fps_choice:self.fps_choice=choice;self.layout()
        if key=='container':
            caps=q['containers'].get(self.vars['container'].get(),{})
            for k in ('video','audio'):self.set_values(k,[auto,*caps.get(k,[])])
        self.start_button.configure(state='normal' if not self.operation else 'disabled')
    def values(self):
        auto=str(text('auto'));r=next(x for x in self.metadata['quality']['resolutions'] if self.labels[x['value']]==self.vars['res'].get())
        return dict(resolution=r['value'],fps=None if self.vars['fps'].get()==auto else getattr(self,'fps_map',{}).get(self.vars['fps'].get()) or float(self.vars['fps'].get()),container='Auto' if self.vars['container'].get()==auto else self.vars['container'].get(),video_codec='Auto' if self.vars['video'].get()==auto else self.vars['video'].get(),audio_codec='Auto' if self.vars['audio'].get()==auto else self.vars['audio'].get())
    def size_tick(self):
        if self.closed:return
        self.size_refresh();self.after(600,self.size_tick)
    def size_refresh(self):
        outputs=self.outputs_ui.snapshot()
        if len(outputs)!=1 or outputs[0]['format'] in ('MP3','WAV','FLAC','AAC','PNG'):
            self.size_info.configure(text='');return
        try:
            if self.metadata:
                from size_estimate import estimate,describe
                from web.download_quality import choose
                from edit_engine import VIDEO,AUDIO
                values={**self.values(),'container':outputs[0]['format'],'video_codec':outputs[0]['video_codec'],'audio_codec':outputs[0]['audio_codec']};selected=choose(self.metadata,values['resolution'],values['fps'],container=values['container'],premium=desktop_premium())
                duration=float(self.metadata.get('duration') or 0)
                cuts=[r for g in self.model.snapshot() for r in g['time_cuts']] if self.cut_mode else []
                encode=bool(cuts) or values['video_codec']!='Auto' or values['audio_codec']!='Auto'
                output_duration=sum(r['end_seconds']-r['start_seconds'] for r in cuts) if cuts else duration
                vc=values['video_codec'];ac=values['audio_codec']
                if vc=='Auto':vc=next((k for k,v in VIDEO.items() if v[1]==selected.get('vcodec')),selected.get('vcodec') or 'Auto')
                if ac=='Auto':ac=next((k for k,v in AUDIO.items() if v[1]==selected.get('acodec')),selected.get('acodec') or 'Auto')
                size=selected.get('bytes') or selected.get('estimated_bytes')
                rate=8000 if encode else size*8/duration/1000/1.02 if size and duration and not selected.get('separate_audio') else None
                audio=192 if encode and self.metadata['quality'].get('has_audio') is not False else 0
                if encode and ac.startswith('PCM'):audio=48000*2*(32 if '32' in ac else 16)/1000
                value=estimate(output_duration,rate,audio,video_codec=vc,audio_codec=ac,container=values['container'],width=selected.get('width'),height=selected.get('height'),fps=selected.get('fps'))
                self.size_info.configure(text=RawText(describe(value)))
            else:self.size_info.configure(text='')
        except (ValueError,KeyError,StopIteration,TypeError):self.size_info.configure(text=RawText('Boyut belirsiz / Size unknown'))
    def range_changed(self,a,b):
        if not self.exact:return
        a=max(0,min(int(a),len(self.exact.pts)-1));b=max(a+1,min(int(b),len(self.exact.pts)))
        self.timeline.in_point=a;self.timeline.out_point=b
        self.in_var.set(time_label(self.relative(a)));self.out_var.set(time_label(self.relative(b)))
        from frame_presentation import frame_label
        self.clock.configure(text=RawText('IN '+tr(frame_label(self.exact.pts,a))+' → OUT '+tr(frame_label(self.exact.pts,b-1))))
        if self.selected:
            self.model.update(self.selected,self.relative(a),self.relative(b))
            if getattr(self,'list_timer',None):self.after_cancel(self.list_timer)
            def refresh():
                self.list_timer=None
                if not self.closed:self.refresh_lists()
            self.list_timer=self.after(100,refresh)
        if self.timeline.drag_handle:self.navigate(b-1 if self.timeline.drag_handle=='out' else a,record=False,fast=True)
    def apply_range(self,event=None):
        if not self.exact:return
        try:
            a,b=seconds(self.in_var.get()),seconds(self.out_var.get());self.model.bounds(a,b)
            start=self.frame_at(a);end=len(self.exact.pts) if b>=self.relative(len(self.exact.pts))-.00051 else self.frame_at(b)
            self.range_changed(start,max(start+1,end));self.timeline.ciz()
            if self.selected:self.refresh_lists()
        except ValueError:self.status.configure(text=text('invalid'))
    def new_range(self):
        self.selected=None;self.refresh_lists()
    def add_cut(self):
        if not self.exact or self.operation:return
        try:
            self.selected=None;self.apply_range();a,b=seconds(self.in_var.get()),seconds(self.out_var.get())

            if not self.model.outputs:self.model.group(str(text('group'))+' 1')
            a,b=self.relative(self.timeline.in_point),self.relative(self.timeline.out_point)
            self.selected=self.model.add(a,b);self.refresh_lists()
        except ValueError:self.status.configure(text=text('invalid'))
    def select_cut(self,cid):
        self.selected=cid;r=self.model.cuts[cid]
        self.in_var.set(time_label(r['start_seconds']));self.out_var.set(time_label(r['end_seconds']));self.apply_range();self.navigate(self.timeline.in_point);self.timeline.ciz()
    def delete_cut(self,cid):
        self.stop();self.model.delete(cid)
        if self.selected==cid:self.selected=None
        self.refresh_lists()
    def move_cut(self,cid,delta):self.stop();self.model.move(cid,delta);self.refresh_lists()
    def assign(self,cid,label):
        self.stop();self.model.assign(cid,self.group_labels[label]);self.refresh_lists()
    def preset(self,separate):
        self.stop();self.model.preset(separate)
        for i,g in enumerate(self.model.outputs.values()):g['name']=str(text('group'))+' '+str(i+1)
        self.refresh_lists()
    def add_group(self):
        self.model.group(str(text('group'))+' '+str(len(self.model.outputs)+1));self.refresh_lists()
    def remove_group(self,oid):self.model.remove_group(oid);self.refresh_lists()
    def refresh_lists(self):
        for box in (self.cutlist,self.groups):
            for w in box.winfo_children():w.destroy()
        self.group_labels={f'{i+1}. {g["name"]}':oid for i,(oid,g) in enumerate(self.model.outputs.items())}
        if not self.model.cuts:ctk.CTkLabel(self.cutlist,text=text('empty')).pack(anchor='w')
        font=ctk.CTkFont(size=16 if localization.language=='ar' else 14)
        for i,(cid,r) in enumerate(self.model.cuts.items()):
            row=ctk.CTkFrame(self.cutlist,fg_color=brand.SURFACE);row.pack(fill='x',pady=6)
            a=time_label(r['start_seconds']);b=time_label(r['end_seconds'])
            if self.exact:
                from frame_presentation import frame_label
                a=tr(frame_label(self.exact.pts,self.frame_at(r['start_seconds'])))
                last=max(0,bisect_left(self.exact.pts,r['end_seconds']+self.exact.pts[0])-1);b=tr(frame_label(self.exact.pts,last))
            title=f'{text("cut")} {i+1}  {a} → {b}'
            ctk.CTkButton(row,text=RawText(title),font=font,height=36,anchor='w',fg_color=brand.BRAND_ORANGE if cid==self.selected else 'transparent',command=lambda c=cid:self.select_cut(c)).pack(fill='x',padx=8,pady=6)
            actions=ctk.CTkFrame(row,fg_color='transparent');actions.pack(fill='x',padx=8,pady=(0,8))
            label=next((label for label,oid in self.group_labels.items() if cid in self.model.outputs[oid]['cut_ids']),'')
            menu=ctk.CTkOptionMenu(actions,font=font,values=list(self.group_labels),command=lambda label,c=cid:self.assign(c,label));menu.set(label);menu.configure(height=36);menu.pack(side='left',fill='x',expand=True,padx=(0,12))
            for txt,fn in [('↑',lambda c=cid:self.move_cut(c,-1)),('↓',lambda c=cid:self.move_cut(c,1)),('×',lambda c=cid:self.delete_cut(c))]:ctk.CTkButton(actions,text=txt,width=34,command=fn).pack(side='left',padx=4)
        for oid,g in self.model.outputs.items():
            row=ctk.CTkFrame(self.groups,fg_color=brand.SURFACE);row.pack(fill='x',pady=6)
            name=tk.StringVar(value=g['name']);entry=ctk.CTkEntry(row,textvariable=name,font=font,height=36);entry.pack(fill='x',padx=12,pady=(12,8))
            name.trace_add('write',lambda *_,o=oid,v=name:self.model.outputs[o].update(name=v.get()))
            ids=list(self.model.cuts);names=' → '.join(str(ids.index(c)+1) for c in g['cut_ids']) or '—'
            ctk.CTkLabel(row,text=RawText(f'{names}  •  {self.model.total(oid):.3f} s'),font=font,anchor='w').pack(fill='x',padx=12)
            if g['cut_ids']:ctk.CTkButton(row,text=text('preview_output'),font=font,height=36,fg_color=brand.SURFACE_RAISED,hover_color=brand.SEPARATION,text_color=brand.TEXT_PRIMARY,border_width=0,command=lambda o=oid:self.preview_ranges(self.model.ranges(o))).pack(anchor='w',padx=12,pady=12)
            else:ctk.CTkButton(row,text='×',width=34,command=lambda o=oid:self.remove_group(o)).pack(anchor='w',padx=12,pady=12)
        self.scope_wheel()
    def open_player(self,path):
        self.release_player()
        self.user_playing=False
        try:
            from sequence_playback import SequencePlayer
            self.surface.update_idletasks();self.player=SequencePlayer(self.surface);self.player.open(path)
            self.player.player.audio_set_mute(self.muted);self.autopause=True
            self.status.configure(text=RawText(str(self.metadata.get('title',''))+' • '+str(text('prepared'))))
            self.start_frames(path)
        except Exception:self.status.configure(text=text('player_error'));self.release_player()
    def release_player(self):
        self.release_frames()
        if self.player:self.player.close();self.player=None
        self.preview_queue=[];self.range_playback=False
    def play(self):
        self.stop_audio()
        if self.frames:self.frames.discard()
        if self.detail_timer:self.after_cancel(self.detail_timer);self.detail_timer=None
        if self.player:
            self.user_playing=bool(self.still.winfo_ismapped() or self.range_playback or not self.player.player.is_playing())
            self.autopause=False;self.preview_queue=[]
            if self.still.winfo_ismapped() and self.exact:
                self.still.place_forget();self.range_playback=False;self.player.open(self.player.path,self.relative(self.current_frame));return
            if self.range_playback:
                self.range_playback=False;self.player.open(self.player.path,self.player.tick())
            else:self.player.pause()
    def mute(self):
        self.muted=not self.muted
        if self.player:self.player.player.audio_set_mute(self.muted)
        if self.audio_preview:self.audio_preview.audio_set_mute(self.muted)
    def stop(self):
        self.user_playing=False;self.stop_audio();self.preview_queue=[]
        if self.player:self.player.player.set_pause(1)
    def seek(self,t):
        if self.exact:self.navigate(self.frame_at(t))
    def preview_cut(self):
        try:
            if not self.exact:return
            self.apply_range();self.preview_ranges([{'start_seconds':self.relative(self.timeline.in_point),'end_seconds':self.relative(self.timeline.out_point)}])
        except ValueError:self.status.configure(text=text('invalid'))
    def preview_ranges(self,ranges):
        if not self.player or not ranges:return
        self.user_playing=True
        if self.frames:self.frames.discard()
        if self.detail_timer:self.after_cancel(self.detail_timer);self.detail_timer=None
        self.stop_audio();self.still.place_forget()
        self.body._parent_canvas.yview_moveto(0)
        self.range_playback=True;self.autopause=False;self.preview_queue=[dict(r) for r in ranges];self.preview_index=0
        self.player.open(self.player.path,ranges[0]['start_seconds'],ranges[0]['end_seconds']);self.seek_wait_until=time.monotonic()+.2
    def download(self):
        if not self.metadata or self.operation or self.asset_job and not self.asset_job.done.is_set():return
        if self.audio_only:return self.download_audio()
        try:
            values=self.values();groups=(self.model.snapshot() if self.cut_mode else []) or [{'name':self.metadata.get('title') or 'Video','time_cuts':[]}]
            if self.cut_mode and not self.model.snapshot():raise ValueError('select_cuts')
            values['outputs']=self.outputs_ui.snapshot()
            from download_output_plan import build_plan
            build_plan(self.metadata,{k:v for k,v in values.items() if k!='outputs'},groups,values['outputs'])
            self.release_player();self.session.start('export',values,groups,self.folder);self.operation='export'
            self.entry.configure(state='disabled')
            self.start_button.configure(state='disabled');self.status.configure(text=text('busy'));self.result_label.configure(text=text('busy'))
        except Exception:self.status.configure(text=text('invalid'))
    def download_audio(self):
        """Whole-file audio export for audio-only sources, via the isolated AssetJob worker."""
        from desktop_media_download import AssetJob, AUDIO
        chosen=[o['format'] for o in self.outputs_ui.snapshot() if o['format'] in AUDIO]
        if not chosen:self.status.configure(text=text('audio_only'));return
        try:self.asset_job=AssetJob(self.inspected,'audio',chosen[0],self.folder).start()
        except Exception:self.status.configure(text=text('invalid'));return
        self.asset_reported=False;self.entry.configure(state='disabled');self.start_button.configure(state='disabled')
        self.progress.configure(mode='indeterminate');self.progress.start();self.busy_progress=True
        self.status.configure(text=text('busy'));self.result_label.configure(text=text('busy'))
    def finish_audio(self):
        job=self.asset_job;self.asset_reported=True
        self.progress.stop();self.busy_progress=False;self.progress.configure(mode='determinate');self.progress.set(1 if job.state=='completed' else 0)
        self.entry.configure(state='normal');self.start_button.configure(state='normal')
        if job.state=='completed':
            results=job.result if isinstance(job.result,list) else [job.result]
            names=', '.join(Path(x['path'] if isinstance(x,dict) else x).name for x in results if x)
            self.status.configure(text=RawText(str(text('saved'))+': '+names))
        else:
            err=job.error or ''
            self.status.configure(text=text('cancelled' if job.state=='cancelled' else 'blocked' if 'blocked' in err or 'denied' in err else 'error'))
        self.result_label.configure(text=self.status.cget('text'))
    def refresh_recover(self):
        try:
            from native_download_queue import DownloadQueue
            pending=bool(DownloadQueue().pending())
        except Exception:pending=False
        if pending and not self.recover_button.winfo_manager():
            self.recover_button.pack(fill='x',**getattr(self,'recover_pack',{'before':self.cut_section,'pady':6}))
        elif not pending and self.recover_button.winfo_manager():self.recover_button.pack_forget()
    def recover_downloads(self):
        if self.operation or self.asset_job and not self.asset_job.done.is_set():return
        from native_download_queue import DownloadQueue
        window=ctk.CTkToplevel(self);window.title('İndirme kuyruğu');window.geometry('540x340')
        body=ctk.CTkScrollableFrame(window);body.pack(fill='both',expand=True)
        ctk.CTkLabel(body,text='Yalnız hazırlanmış yerel kaynaklar kurtarılır. Ağ bağlantısı tekrar açılmaz.',wraplength=470).pack(pady=8)
        def resume(jid):
            if self.operation or self.asset_job and not self.asset_job.done.is_set():return
            self.switch_mode(False)
            self.release_player()
            if self.session:self.session.close()
            # A syntactically valid placeholder is never fetched: recover uses only the local journal.
            self.session=WorkspaceSession('https://recovery.invalid')
            self.session.start('recover',{'queue_id':jid});self.operation='recover';self.start_button.configure(state='disabled');window.destroy()
        rows=DownloadQueue().pending()
        if not rows:ctk.CTkLabel(body,text='Bekleyen hazırlanmış indirme yok.').pack()
        for row in rows:ctk.CTkButton(body,text=RawText(row['id'][:8]+' · '+row['state']),command=lambda j=row['id']:resume(j)).pack(fill='x',pady=4)

    def cancel(self):
        if self.asset_job:self.asset_job.cancel()
        self.pending=None;self.stop()
        if self.session:self.session.cancel()
        self.status.configure(text=text('cancelled'))
    def close(self):
        if self.closed:return
        self.closed=True;self.release_player()
        if self.asset_job:self.asset_job.cancel()
        if self.session:self.session.close()
    def offer_photos(self,value):
        """Photo posts have no video: offer the photo downloader instead (Modern only)."""
        from modern_photo_download import is_photo_link
        if hasattr(self,'photo_box') and is_photo_link(value):self.photo_box.offer(value)
    # ---- Resolve button, instant title and cover ---------------------------
    def resolve_now(self,event=None):
        value=self.url.get().strip()
        if not value:return
        self.reveal_value=value
        if value==self.last and not self.revealed:
            self.revealed=True
            if self.pending is not None:self.changed_at=0  # skip the paste delay
            if self.operation=='inspect' or self.pending is not None:
                self.status.configure(text=text('resolving'))
                if self.session is None or not self.session.done.is_set():
                    self.progress.configure(mode='indeterminate');self.progress.start();self.busy_progress=True
        self.show_card()
    def source_card(self):
        if self.card is None:
            card=self.card=ctk.CTkFrame(self.body,corner_radius=12,fg_color=brand.SURFACE);card._workspace_surface='panel'
            self.card_image=tk.Label(card,bd=0,highlightthickness=0)
            self.card_image.pack(side='left',padx=12,pady=12)
            right=ctk.CTkFrame(card,fg_color='transparent');right.pack(side='left',fill='both',expand=True,padx=(0,12),pady=12)
            self.card_title=ctk.CTkLabel(right,text='',anchor='w',justify='left',font=ctk.CTkFont(size=15,weight='bold'),wraplength=560)
            self.card_title.pack(fill='x',anchor='w')
            self.card_note=ctk.CTkLabel(right,text='',anchor='w',justify='left',text_color=brand.TEXT_SECONDARY)
            self.card_note.pack(fill='x',anchor='w',pady=(4,0))
            self.card_key=None;self.card_photo=None
        return self.card
    def card_cover(self,data=None,path=None):
        """16:9 cover, centre-cropped (YouTube covers carry black bars)."""
        from PIL import Image,ImageTk
        import io
        try:
            with (Image.open(io.BytesIO(data)) if data else Image.open(path)) as im:
                im=im.convert('RGB');w,h=im.size;target=w*9//16
                if h>target:im=im.crop((0,(h-target)//2,w,(h-target)//2+target))
                scale=self._get_widget_scaling();size=(round(160*scale),round(90*scale))
                self.card_photo=ImageTk.PhotoImage(im.resize(size,Image.LANCZOS),master=self)
            self.card_image.configure(image=self.card_photo)
        except Exception:
            self.card_photo=None;self.card_image.configure(image='')
    def show_card(self):
        """Title and cover now: from the finished resolution, else from the quick lookup."""
        value=self.url.get().strip()
        if not self.revealed or not value:return self.hide_card()
        done=self.metadata is not None and self.inspected==value
        quick=self.quick.result if self.quick and self.quick.link==value and self.quick.done.is_set() else None
        title=(self.metadata or {}).get('title') if done else (quick or {}).get('title')
        if not title:return self.hide_card() if done else None
        card=self.source_card()
        from modern_pixel_studio import palette
        background=palette(self.app)['panel']
        if str(self.card_image.cget('background'))!=background:self.card_image.configure(background=background)
        if done:
            seconds=int(float(self.metadata.get('duration') or 0))
            note=RawText(f'{seconds//3600}:{seconds%3600//60:02d}:{seconds%60:02d}' if seconds>=3600 else f'{seconds//60}:{seconds%60:02d}') if seconds else RawText('')
        else:note=text('resolving')
        key=(value,title,str(note),done)
        if key!=self.card_key:
            self.card_key=key
            self.card_title.configure(text=RawText(title));self.card_note.configure(text=note)
            if quick and quick.get('image'):self.card_cover(data=quick['image'])
            elif done and self.metadata.get('_thumbnail'):self.card_cover(path=self.metadata['_thumbnail'])
            else:self.card_image.configure(image='')
        if not card.winfo_manager():card.pack(fill='x',pady=(0,12),before=self.status)
        # Title and "Çözümleniyor…" are on the card; do not repeat them below it.
        if str(self.status.cget('text')) in ((str(title),) if done else (str(title),str(text('resolving')))):self.status.configure(text=RawText(''))
    def hide_card(self):
        if self.card is not None and self.card.winfo_manager():self.card.pack_forget()
        if self.card is not None:self.card_key=None
    def show_resolve(self,show):
        """The Resolve button only appears once there is a link to resolve (owner, 19 Dec 2026)."""
        polish=getattr(self.app,'ui_polish',None)
        button=getattr(polish,'resolve_button',None)
        if button is None or getattr(self,'_resolve_shown',None)==show:return
        try:
            if show:
                after=getattr(polish,'paste_button',None)
                button.pack(side='left',padx=(8,0),**({'after':after} if after is not None and after.winfo_manager()=='pack' else {}))
            else:button.pack_forget()
        except Exception:return
        self._resolve_shown=show
    def poll(self):
        if self.closed:return
        if getattr(self,'_asset_language',None)!=localization.language:
            from unified_download_ui import refresh as refresh_asset_copy
            refresh_asset_copy(self)
        value=self.url.get().strip()
        self.show_resolve(bool(value))
        if value!=self.last:
            self.revealed=bool(value) and self.reveal_value==value
            self.quick=None;self.hide_card()
            self.last=value;self.changed_at=0 if self.revealed else time.monotonic();self.pending=value
            self.release_player()
            if self.session:self.session.close()
            self.session=None;self.operation=None;self.metadata=None;self.inspected='';self.model=CutGroups(1);self.selected=None
            self.audio_only=False
            self.reset_controls();self.refresh_lists();self.timeline.set_duration(0);self.clock.configure(text='—');self.in_var.set('');self.out_var.set('')
            if hasattr(self,'extras'):self.extras.refresh(None)
            if hasattr(self,'photo_box'):self.photo_box.hide()
            self.site_update=None
            self.status.configure(text=text('ready') if not value else text('resolving') if self.revealed else text('resolve_hint'));self.result_label.configure(text='')
        update=getattr(self,'site_update',None)
        if update and update.done.is_set():
            # Unrecognised link: retry once with the refreshed site list, else explain.
            self.site_update=None
            if update.value==value:
                if update.result=='updated':self.pending=value;self.changed_at=0;self.status.configure(text=text('resolving'))
                else:self.status.configure(text=text('unsupported'));self.offer_photos(value)
        if self.pending is not None and time.monotonic()-self.changed_at>.65:
            self.pending=None
            if value:
                try:self.session=WorkspaceSession(value).start('inspect');self.operation='inspect'
                except Exception:self.status.configure(text=text('invalid'))
                else:
                    from quick_preview import Lookup
                    if self.quick is None or self.quick.link!=value:self.quick=Lookup(value)
        if self.asset_job and not self.asset_reported and self.asset_job.done.is_set():self.finish_audio()
        if self.revealed:self.show_card()
        # Until Resolve is pressed the background resolution stays out of sight
        # (no busy bar, no title); its finished result waits here.
        if self.session and self.operation and (self.revealed or self.operation!='inspect'):
            if not self.session.done.is_set():
                if self.session.progress.get('stage')=='source-preparation':self.status.configure(text=text('generic_prepare'))
                if self.operation=='inspect' and self.session.metadata:self.status.configure(text=RawText(str(self.session.metadata.get('title',''))+' • '+str(text('prepare'))))
                p=self.session.progress.get('progress')
                count=self.session.progress.get('output_count')
                # "AV1 indiriliyor… (%59) · ~12 sn kaldı" / "Dönüştürme yapılıyor… (%41) · ~30 sn kaldı"
                import download_status
                stage=self.session.progress.get('stage')
                clock=self.__dict__.get('stage_clock') or self.__dict__.setdefault('stage_clock',download_status.StageClock())
                stage_text=download_status.line(stage,p,self.session.progress.get('codec'),clock.update((stage,self.session.progress.get('output_index')),p))
                wanted=None
                if count:
                    index=self.session.progress['output_index']
                    wanted=f"{index+1}/{count} · {self.session.progress['output_name']}"+(' · '+stage_text if stage_text else '')
                    if p is not None:p=(index+p)/count
                elif stage_text:wanted=stage_text
                if wanted is not None and str(self.status.cget('text'))!=wanted:self.status.configure(text=RawText(wanted))
                # The fixed footer shows the same stage line instead of a bare "İşleniyor…".
                if stage_text and str(self.result_label.cget('text'))!=stage_text:self.result_label.configure(text=RawText(stage_text))
                if p is None:
                    if not self.busy_progress:self.progress.configure(mode='indeterminate');self.progress.start();self.busy_progress=True
                else:self.progress.stop();self.busy_progress=False;self.progress.configure(mode='determinate');self.progress.set(p)
            else:
                op=self.operation;self.operation=None;self.progress.stop();self.busy_progress=False;self.progress.configure(mode='determinate');self.progress.set(1 if self.session.state=='completed' else 0)
                self.entry.configure(state='normal')
                if self.session.state=='completed':
                    if op=='inspect':
                        self.metadata=self.session.metadata;self.inspected=value;self.model=CutGroups(float(self.metadata.get('duration') or 1))
                        q=self.metadata['quality'];self.labels={r['value']:r['label']+(' · Premium 🔒' if r['locked'] else '') for r in q['resolutions']}
                        usable=[r for r in q['resolutions'] if not r['locked']]
                        if not q['resolutions']:
                            # Audio-only sources (SoundCloud, podcasts): no video controls to offer.
                            self.audio_only=self.metadata.get('has_audio') is not False
                            self.status.configure(text=text('audio_only' if self.audio_only else 'no_media'))
                            if not self.audio_only:self.offer_photos(value)
                            if self.cut_mode:self.switch_mode(False)
                            if self.audio_only and not any(v.get() for f,v in self.outputs_ui.selected.items() if f in ('MP3','WAV','FLAC','AAC')):
                                for f,v in self.outputs_ui.selected.items():v.set(f=='MP3')
                                self.auto_audio_output=True;self.outputs_ui.layout()
                        elif not usable:
                            self.set_values('res',list(self.labels.values()));self.status.configure(text=text('locked'))
                        else:
                            if getattr(self,'auto_audio_output',False):
                                # Undo only our own audio-only preselection; user choices stay.
                                self.auto_audio_output=False
                                if [f for f,v in self.outputs_ui.selected.items() if v.get()]==['MP3']:
                                    for f,v in self.outputs_ui.selected.items():v.set(f=='MP4')
                                    self.outputs_ui.layout()
                            self.set_values('res',list(self.labels.values()));self.vars['res'].set(self.labels[usable[0]['value']]);self.set_values('container',[str(text('auto')),*q['containers']]);self.change('res');self.change('container')
                            for m in self.menus.values():m.configure(state='normal')
                            self.status.configure(text=RawText(str(self.metadata.get('title',''))))
                            self.ensure_preview()
                        self.extras.refresh(self.metadata)
                    elif op=='prepare':
                        if self.cut_mode:self.open_player(self.session.result)
                    else:
                        preview=getattr(self.session,'preview_cached',None)
                        if self.cut_mode and preview and Path(preview).is_file():self.open_player(preview)
                        self.status.configure(text=RawText(str(text('saved'))+': '+', '.join(Path(x['path']).name for x in self.session.result)))
                else:
                    key=site_support.message_key(self.session.error,self.session.state)
                    tried=self.__dict__.setdefault('site_update_tried',set())
                    if op=='inspect' and key=='unsupported' and value not in tried:
                        tried.add(value);self.site_update=site_support.Refresh(value);key='site_update'
                    self.status.configure(text=text(key))
                    if op=='inspect' and key in ('error','unsupported','no_media'):self.offer_photos(value)
                if op=='export':self.result_label.configure(text=self.status.cget('text'))
                if op in ('export','recover'):self.refresh_recover()
                if self.metadata:self.change('fps')
                from unified_download_ui import sync_layout
                sync_layout(self)
                if op=='prepare' and self.session.state=='cancelled' and getattr(self,'mode_cancelled_prepare',False):
                    self.ensure_preview() # A rapid return to Cuts waits for the old worker first.
        if self.player:
            t=self.player.tick()
            if getattr(self,'autopause',False) and self.player.player.is_playing():self.player.player.set_pause(1);self.autopause=False
            if self.preview_queue and time.monotonic()>=getattr(self,'seek_wait_until',0):
                r=self.preview_queue[self.preview_index]
                if t>=r['end_seconds'] or str(self.player.player.get_state()).endswith('Ended'):
                    self.preview_index+=1
                    if self.preview_index>=len(self.preview_queue):
                        self.stop();self.range_playback=False
                        if self.exact:
                            last=max(0,bisect_left(self.exact.pts,r['end_seconds']+self.exact.pts[0])-1)
                            self.navigate(last,record=False,audition=False)
                        else:self.player.open(self.player.path,r['end_seconds']);self.autopause=True
                    else:
                        nxt=self.preview_queue[self.preview_index];self.player.open(self.player.path,nxt['start_seconds'],nxt['end_seconds']);self.seek_wait_until=time.monotonic()+.2
            if self.exact and not self.still.winfo_ismapped():
                self.current_frame=self.frame_at(t);self.timeline.playhead=self.current_frame;self.timeline.ciz()
                from frame_presentation import frame_label
                self.preview_caption.configure(text=frame_label(self.exact.pts,self.current_frame))
        self.poll_frames() if self.cut_mode else None
        if localization.language!=self.bound_language:
            old_auto=TEXT['auto'][{'tr':0,'ar':2}.get(self.bound_language,1)]
            self.bound_language=localization.language
            for k,var in self.vars.items():
                if var.get()==old_auto:var.set(str(text('auto')))
                choices=[str(text('auto')) if x==old_auto else x for x in self.menus[k].cget('values')]
                self.menus[k].configure(values=choices,font=ctk.CTkFont(size=16 if localization.language=='ar' else 14))
            for w,k in self.text_widgets:
                if w.winfo_exists():
                    w.configure(text=text(k))
                    font=w.cget('font')
                    if hasattr(font,'cget') and font.cget('size')<=16:font.configure(size=16 if localization.language=='ar' else 14)
                    if isinstance(w,ctk.CTkLabel):w.configure(anchor='e' if localization.language=='ar' else 'w')
            self.refresh_lists()
            if self.exact:self.range_changed(self.timeline.in_point,self.timeline.out_point)
            if self.metadata and not self.operation:self.status.configure(text=RawText(str(self.metadata.get('title',''))+(' • '+str(text('prepared')) if self.player and self.cut_mode else '')))
            elif not self.operation:self.status.configure(text=text('invalid') if self.url.get().strip() else text('ready'))
        self.after(40,self.poll)

def open_panel(app,url=''):
    panel=app.public_url_panel
    app._url_legacy=False;app.sekme_degistir('indir')
    if url:panel.url.set(url)
    return panel

def install(app):
    import sys
    app.public_url_panel=URLPanel(app);app._url_legacy=False
    from modern_photo_download import install as install_photo_box
    install_photo_box(app.public_url_panel)
    original=app.sekme_degistir
    def switch(tab):
        app.public_url_panel.pack_forget();original(tab)
        if tab=='indir' and not app._url_legacy:
            app.panel_indir.pack_forget();app.public_url_panel.pack(fill='both',expand=True)
    app.sekme_degistir=switch
    try:
        from clipboard_link import install as install_clipboard
        install_clipboard(app,app.public_url_panel)
    except Exception:pass
    def component_update():
        # Keep the download component current without blocking the UI.
        import threading
        def work():
            try:
                import ytdlp_component
                ytdlp_component.update_if_due()
            except Exception:pass
        threading.Thread(target=work,daemon=True).start()
    app.after(15000,component_update)
    def legacy():open_panel(app)
    app.show_legacy_download=legacy

    original_close=app.protocol('WM_DELETE_WINDOW')
    def close_app():
        panel=app.public_url_panel
        panel.release_player()
        if panel.asset_job and not panel.asset_job.done.is_set():
            panel.asset_job.cancel();app.after(80,close_app);return
        if panel.session and not panel.session.done.is_set():
            panel.cancel();app.after(80,close_app);return
        panel.close();app.tk.call(original_close)
    app.protocol('WM_DELETE_WINDOW',close_app)
    app.after_idle(lambda:switch('indir'))
    if len(sys.argv)>1:
        from desktop_url_download import deep_link
        try:
            if len(sys.argv)!=3 or sys.argv[1]!='--download-uri':raise ValueError()
            url=deep_link(sys.argv[2]);app.after(250,lambda:open_panel(app,url))
        except ValueError:app.after(250,lambda:open_panel(app).status.configure(text=text('invalid')))
