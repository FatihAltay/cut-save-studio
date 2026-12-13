"""Small reusable controls backed by the same audio snapshot/filter contract."""
import ui_theme as brand
import math
import localized_widgets as ctk
from audio_processing import AudioSettings
from ui_theme import BRAND_ORANGE

class NormalizationControls(ctk.CTkFrame):
    def __init__(self,parent,fader_type,toggle_type):
        super().__init__(parent,fg_color=brand.SURFACE,corner_radius=6)
        row=ctk.CTkFrame(self,fg_color='transparent');row.pack(fill='x',padx=12,pady=8)
        self.toggle=toggle_type(row,width=40,height=22,on_toggle=lambda _:self.refresh())
        self.toggle.pack(side='left',padx=(0,8))
        ctk.CTkLabel(row,text='Ses Normalizasyonu',font=ctk.CTkFont(size=11,weight='bold')).pack(side='left')
        self.mode=ctk.CTkOptionMenu(self,values=['Gain dB','LUFS'],width=110,height=24,command=lambda _:self.refresh())
        self.mode.pack(anchor='w',padx=12)
        adjustment=ctk.CTkFrame(self,fg_color='transparent');self.adjustment=adjustment
        self.fader=fader_type(adjustment,min_val=-30,max_val=12,current_val=0,on_change=self.slide)
        self.fader.pack(side='left',padx=(0,12),pady=6)
        self.value=ctk.CTkLabel(adjustment,text='0 dB',font=ctk.CTkFont(size=16,weight='bold'),text_color=BRAND_ORANGE)
        self.value.pack(side='left')
        self.limiter=ctk.CTkCheckBox(self,text='Clipping koruması')
        self.limiter.pack(anchor='w',padx=12,pady=4)
        ctk.CTkLabel(self,text='AAC koruması kodlama payı bırakabilir; gain seçimi değişmez, son peak ölçülür.',
            font=ctk.CTkFont(size=12),text_color=brand.TEXT_SECONDARY,wraplength=420,justify='left').pack(anchor='w',padx=12,pady=(0,4))
        self.advanced_check=ctk.CTkCheckBox(self,text='Gelişmiş',command=self.advanced_changed)
        self.advanced_check.pack(anchor='w',padx=12,pady=(4,8))
        self.advanced=ctk.CTkFrame(self,fg_color='transparent')
        self.fields={}
        for key,label,default in [('gain','Manuel gain dB','0'),('lufs','LUFS:','-14'),('true_peak','LUFS True Peak dBTP:','-1.5')]:
            row=ctk.CTkFrame(self.advanced,fg_color='transparent');row.pack(fill='x',pady=2)
            ctk.CTkLabel(row,text=label,width=170,anchor='w').pack(side='left')
            entry=ctk.CTkEntry(row,width=70,height=26);entry.insert(0,default);entry.pack(side='left')
            entry.bind('<KeyRelease>',lambda e:self.sync_value());self.fields[key]=entry
        ctk.CTkLabel(self.advanced,text='Gain: −30 … +12 dB; 0 dB = değişiklik yok',wraplength=400,justify='left').pack(anchor='w')
        ctk.CTkLabel(self.advanced,text='Limiter: kodlama öncesi −1 dBFS. Kayıplı kodlama sonrası peak değişebilir.',wraplength=400,justify='left').pack(anchor='w')
        self.refresh()

    def advanced_changed(self):
        if self.advanced_check.get():self.advanced.pack(fill='x',padx=12,pady=(0,8))
        else:self.advanced.pack_forget()

    def active(self):return self.fields['lufs' if self.mode.get()=='LUFS' else 'gain']

    def sync_value(self):
        value=self.active().get()
        self.value.configure(text=value+(' LUFS' if self.mode.get()=='LUFS' else ' dB'))
        try:
            number=float(value.replace(',','.'))
            if math.isfinite(number) and self.fader.min_val<=number<=self.fader.max_val:self.fader.set_val(number)
        except ValueError:pass

    def slide(self,value):
        if not self.toggle.is_on:return
        entry=self.active();entry.delete(0,'end');entry.insert(0,str(value));self.sync_value()

    def refresh(self):
        enabled=self.toggle.is_on;lufs=self.mode.get()=='LUFS'
        self.configure(fg_color=brand.SURFACE if enabled else brand.SURFACE)
        if enabled:self.adjustment.pack(fill='x',padx=12,after=self.mode)
        else:self.adjustment.pack_forget()
        self.mode.configure(state='normal' if enabled else 'disabled')
        self.limiter.configure(state='normal' if enabled else 'disabled')
        self.fader.enabled=enabled;self.fader.dragging=False
        self.fader.configure(state='normal' if enabled else 'disabled')
        self.fader.min_val,self.fader.max_val=(-70,-5) if lufs else (-30,12)
        for key,entry in self.fields.items():entry.configure(state='normal' if enabled and ((key!='gain')==lufs) else 'disabled')
        self.value.configure(text_color=BRAND_ORANGE if enabled else brand.TEXT_SECONDARY);self.sync_value()

    def settings(self):
        result=AudioSettings(self.toggle.is_on,self.mode.get(),self.fields['gain'].get(),self.fields['lufs'].get(),self.fields['true_peak'].get(),bool(self.limiter.get()))
        result.snapshot() # Validate before starting any worker.
        return result
