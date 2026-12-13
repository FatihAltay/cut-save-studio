"""In-window preferences drawer; no independent Windows settings dialog."""
import ui_theme as brand
import os,sys,shutil
import localized_widgets as ctk
from localized_dialogs import filedialog, messagebox
from localization import tr, LocalizedError, Message, RawText
from settings_store import FORMAT_CHOICES
from text_action import TextActionButton


class SettingsPanel(ctk.CTkFrame):
    def __init__(self, app):
        super().__init__(app, width=390, corner_radius=0, fg_color=brand.SURFACE)
        self.app = app
        self.pack_propagate(False)
        header = ctk.CTkFrame(self, fg_color='transparent')
        header.pack(fill='x', padx=18, pady=16)
        ctk.CTkLabel(header, text='Ayarlar', font=ctk.CTkFont(size=18, weight='bold')).pack(side='left')
        ctk.CTkButton(header, text='×', width=32, fg_color='transparent', hover_color=brand.SEPARATION, command=app.toggle_settings).pack(side='right')
        body = ctk.CTkScrollableFrame(self, fg_color='transparent')
        body.pack(fill='both', expand=True, padx=10)
        from app_version import VERSION, CHANNEL
        from localization import RawText
        ctk.CTkLabel(body,text=RawText('Cut Save Studio '+VERSION+' · '+CHANNEL)).pack(pady=8)
        from settings_components import install as install_components
        install_components(self,body)
        self.heading(body, 'Genel')
        self.reduce_motion=ctk.CTkCheckBox(body,text='Animasyonları azalt',command=self.save_motion)
        self.reduce_motion.pack(anchor='w',padx=8,pady=6)
        if app.ayarlari_oku().get('reduce_animations',False):self.reduce_motion.select()
        from edit_shortcuts import ShortcutPreferences
        ShortcutPreferences(body,app).pack(fill='x',padx=8,pady=6)
        self.help(body, 'Mevcut dosyalar korunur; yeni çıktılar otomatik numaralandırılır.')
        self.folder(body, 'Varsayılan indirme klasörü', app.hedef_klasor, 'indir_klasor')
        self.folder(body, 'Varsayılan Convert klasörü', app.c_hedef_klasor, 'conv_klasor')
        self.heading(body, 'İndirme')
        self.formats = {}
        preferences = app.ayarlari_oku()
        self.format_option(body, 'Varsayılan video formatı', 'download_video', preferences.get('download_video', 'MP4'))
        self.format_option(body, 'Varsayılan ses formatı', 'download_audio', preferences.get('download_audio', 'MP3 (320k)'))
        self.cookie = ctk.CTkCheckBox(body, text='Çerez kullan')
        if app.cookie_enabled: self.cookie.select()
        self.cookie.pack(anchor='w', padx=8, pady=6)
        self.cookie_path = ctk.CTkEntry(body)
        self.cookie_path.insert(0, app.cookie_dosyasi)
        self.cookie_path.pack(fill='x', padx=8, pady=4)
        TextActionButton(body, text='Çerez dosyası seç', command=self.choose_cookie).pack(fill='x', padx=8, pady=4)
        self.help(body, 'Bazı giriş gerektiren veya kısıtlı içeriklerde kullanılabilir.')
        self.cookie_help_open=False
        self.cookie_help_button=TextActionButton(body,text='▸ Çerez dosyası nasıl oluşturulur?',command=self.toggle_cookie_help)
        self.cookie_help_button.pack(fill='x',padx=8,pady=4)
        self.cookie_help=ctk.CTkFrame(body,fg_color='transparent')
        self.cookie_help_labels=[]
        for text in COOKIE_HELP:
            label=ctk.CTkLabel(self.cookie_help,text=text,wraplength=285,justify='left',anchor='w',text_color=brand.TEXT_SECONDARY)
            label.pack(fill='x',padx=8,pady=4);self.cookie_help_labels.append(label)
        self.cookie_help.bind('<Configure>',lambda e:[label.configure(wraplength=max(150,e.width-20)) for label in self.cookie_help_labels])
        self.heading(body, 'Convert / Compress')
        for key, label in [('convert_video','Varsayılan video formatı'), ('convert_audio','Varsayılan ses formatı'), ('convert_image','Varsayılan fotoğraf formatı')]:
            self.format_option(body, label, key, preferences.get(key, FORMAT_CHOICES[key][0]))
        ctk.CTkLabel(body, text='Varsayılan JPEG kalitesi (1–100)').pack(anchor='w', padx=8)
        self.quality = ctk.CTkEntry(body)
        self.quality.insert(0, preferences.get('jpeg_quality', preferences.get('image_quality', 95)))
        self.quality.pack(fill='x', padx=8, pady=4)
        ctk.CTkLabel(body, text='Varsayılan kayıplı WebP kalitesi (1–100)', wraplength=325, justify='left').pack(anchor='w', padx=8)
        self.webp_quality = ctk.CTkEntry(body)
        self.webp_quality.insert(0, preferences.get('webp_quality', preferences.get('image_quality', 95)))
        self.webp_quality.pack(fill='x', padx=8, pady=4)
        self.metadata = ctk.CTkCheckBox(body, text='EXIF / ICC koru (desteklenen formatlarda)')
        if app.image_metadata.get(): self.metadata.select()
        self.metadata.pack(anchor='w', padx=8, pady=6)
        self.lossless = ctk.CTkCheckBox(body, text='WebP kayıpsız')
        if app.image_lossless.get(): self.lossless.select()
        self.lossless.pack(anchor='w', padx=8, pady=6)
        self.history_backup(body)
        self.status = ctk.CTkLabel(self, text='', wraplength=345)
        self.status.pack(fill='x', padx=18, pady=4)
        ctk.CTkButton(self, text='Kaydet', command=self.save, height=34).pack(fill='x', padx=18, pady=(4, 6))
        try:
            from settings_components import contact_footer
            contact_footer(self).pack(fill='x', padx=18, pady=(0, 12))
        except Exception:
            pass

    def heading(self, body, text):
        ctk.CTkLabel(body, text=text, font=ctk.CTkFont(size=13, weight='bold')).pack(anchor='w', padx=8, pady=(14, 6))

    def save_motion(self):
        from settings_store import save_settings
        try:save_settings(self.app.settings_path,{'reduce_animations':bool(self.reduce_motion.get())})
        except (OSError,ValueError) as exc:
            if self.reduce_motion.get():self.reduce_motion.deselect()
            else:self.reduce_motion.select()
            messagebox.showerror('Ayarlar kaydedilemedi',str(exc),parent=self)

    def format_option(self, body, label, key, value):
        ctk.CTkLabel(body, text=label).pack(anchor='w', padx=8)
        menu = ctk.CTkOptionMenu(body, values=FORMAT_CHOICES[key])
        menu.set(value if value in FORMAT_CHOICES[key] else FORMAT_CHOICES[key][0])
        menu.pack(fill='x', padx=8, pady=(2, 8))
        self.formats[key] = menu

    def help(self, body, text):
        ctk.CTkLabel(body, text=text, wraplength=325, justify='left', text_color=brand.TEXT_SECONDARY).pack(anchor='w', padx=8, pady=4)

    def folder(self, body, label, value, key):
        ctk.CTkLabel(body, text=label).pack(anchor='w', padx=8)
        entry = ctk.CTkEntry(body)
        entry.insert(0, value)
        entry.pack(fill='x', padx=8, pady=4)
        setattr(self, key, entry)
        def choose():
            path = filedialog.askdirectory(parent=self, title=tr(label))
            if path:
                entry.delete(0, 'end'); entry.insert(0, path)
        TextActionButton(body, text='Klasör seç', height=28, command=choose).pack(fill='x', padx=8, pady=(0, 8))

    # ---------- history backup (Arşiv -> one text file in Documents)
    def history_backup(self, body):
        from localization import RawText
        self.heading(body, 'Geçmiş yedeği')
        self.help(body, 'Arşivdeki her kayıt (başlık, link, tarih, saat, dosya, ayarlar) ayrıca bu metin dosyasına yazılır. Dosya hiç kısaltılmaz; uygulamayı kaldırıp yeni sürüm kurduğunuzda da yerinde kalır.')
        path = self.app.gecmis_yedek_yolu()
        self.backup_path_label = ctk.CTkLabel(body, text=RawText(str(path)), wraplength=325, justify='left', anchor='w', text_color=brand.TEXT_PRIMARY)
        self.backup_path_label.pack(fill='x', padx=8, pady=(0, 4))
        TextActionButton(body, text='Yedek klasörünü aç', command=self.open_backup_folder).pack(fill='x', padx=8, pady=4)
        self.restore_zone = ctk.CTkFrame(body, fg_color='transparent', border_width=1, border_color=brand.SEPARATION, corner_radius=10)
        self.restore_zone.pack(fill='x', padx=8, pady=6)
        ctk.CTkLabel(self.restore_zone, text='Eski yedek dosyasını buraya sürükleyin', wraplength=290, justify='center').pack(fill='x', padx=10, pady=(12, 4))
        TextActionButton(self.restore_zone, text='Yedek dosyası seç', command=self.choose_backup).pack(fill='x', padx=10, pady=(0, 12))
        self.restore_status = ctk.CTkLabel(body, text='', wraplength=325, justify='left', anchor='w', text_color=brand.TEXT_SECONDARY)
        self.restore_status.pack(fill='x', padx=8)
        if getattr(self.app, 'gecmis_yedek_hatasi', None):
            self.restore_status.configure(text=Message('Yedek yazılamadı: {0}', self.app.gecmis_yedek_hatasi))
        from native_drop import attach
        self.restore_drop = attach(self.restore_zone, self.restore_dropped, self.restore_status)
        self.restore_help_open = False
        self.restore_help_button = TextActionButton(body, text='▸ Eski geçmişi nasıl geri getiririm?', command=self.toggle_restore_help)
        self.restore_help_button.pack(fill='x', padx=8, pady=4)
        self.restore_help = ctk.CTkFrame(body, fg_color='transparent')
        labels = []
        for text in RESTORE_HELP:
            label = ctk.CTkLabel(self.restore_help, text=text, wraplength=285, justify='left', anchor='w', text_color=brand.TEXT_SECONDARY)
            label.pack(fill='x', padx=8, pady=4); labels.append(label)
        self.restore_help.bind('<Configure>', lambda e: [label.configure(wraplength=max(150, e.width - 20)) for label in labels])

    def toggle_restore_help(self):
        self.restore_help_open = not self.restore_help_open
        if self.restore_help_open: self.restore_help.pack(fill='x', padx=8, after=self.restore_help_button)
        else: self.restore_help.pack_forget()
        self.restore_help_button.configure(text='▾ Eski geçmişi nasıl geri getiririm?' if self.restore_help_open else '▸ Eski geçmişi nasıl geri getiririm?')

    def open_backup_folder(self):
        folder = self.app.gecmis_yedek_yolu().parent
        try:
            self.app.gecmisi_yedekle()
            folder.mkdir(parents=True, exist_ok=True)
            if sys.platform == 'win32': os.startfile(str(folder))
            else:
                import subprocess
                subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', str(folder)])
        except OSError as exc:
            self.restore_status.configure(text=RawText(str(exc)))

    def choose_backup(self):
        path = filedialog.askopenfilename(parent=self, title=tr('Yedek dosyası seç'), filetypes=[('Cut Save Studio', '*.txt *.json'), ('*', '*.*')])
        if path: self.restore_from(path)

    def restore_dropped(self, paths):
        if len(paths) != 1:
            self.restore_status.configure(text='Bu alana bir defada tek dosya ekleyin. / Add one file at a time.'); return
        self.restore_from(paths[0])

    def restore_from(self, path):
        try:
            if os.path.splitext(path)[1].lower() not in ('.txt', '.json'):
                raise LocalizedError('Yedek dosyası .txt (veya eski history.json) olmalı.')
            added, found = self.app.gecmisi_geri_yukle(path)
        except (OSError, ValueError) as exc:
            self.restore_status.configure(text=Message('Yedek okunamadı: {0}', tr(getattr(exc, 'message', str(exc))))); return
        if not found:
            self.restore_status.configure(text='Bu dosyada geri yüklenecek kayıt bulunamadı.'); return
        self.restore_status.configure(text=Message("{0} kayıt Arşiv'e geri yüklendi.", added))

    def toggle_cookie_help(self):
        self.cookie_help_open=not self.cookie_help_open
        if self.cookie_help_open:self.cookie_help.pack(fill='x',padx=8,after=self.cookie_help_button)
        else:self.cookie_help.pack_forget()
        self.cookie_help_button.configure(text='▾ Çerez dosyası nasıl oluşturulur?' if self.cookie_help_open else '▸ Çerez dosyası nasıl oluşturulur?')

    def choose_cookie(self):
        path = filedialog.askopenfilename(parent=self, title=tr('Çerez dosyası seç'), filetypes=[('cookies.txt', '*.txt')])
        if path:
            self.cookie_path.delete(0, 'end'); self.cookie_path.insert(0, path)

    def save(self):
        from settings_store import save_settings
        try:
            try:
                quality = int(self.quality.get())
                webp_quality = int(self.webp_quality.get())
            except ValueError:
                raise LocalizedError('JPEG/WebP kalite değeri 1–100 arasında olmalı.') from None
            if not 1 <= webp_quality <= 100: raise LocalizedError('JPEG/WebP kalite değeri 1–100 arasında olmalı.')
            if not 1 <= quality <= 100: raise LocalizedError('JPEG/WebP kalite değeri 1–100 arasında olmalı.')
            folders = {key: getattr(self, key).get().strip() for key in ('indir_klasor', 'conv_klasor')}
            if any(not os.path.isdir(path) for path in folders.values()):
                raise LocalizedError('Mevcut bir çıktı klasörü seçin.')
            cookie_path = self.cookie_path.get().strip()
            from download_preferences import cookie_options
            cookie_options(bool(self.cookie.get()), cookie_path, required=True)
            changes = dict(folders, cookie_dosyasi=cookie_path, cookie_enabled=bool(self.cookie.get()),
                           image_quality=quality, jpeg_quality=quality, webp_quality=webp_quality, image_metadata=bool(self.metadata.get()), image_lossless=bool(self.lossless.get()))
            changes.update({key: menu.get() for key, menu in self.formats.items()})
            save_settings(self.app.settings_path, changes)
            self.app.hedef_klasor = folders['indir_klasor']; self.app.c_hedef_klasor = folders['conv_klasor']
            self.app.cookie_dosyasi = cookie_path; self.app.cookie_enabled = changes['cookie_enabled']
            self.app.label_c_klasor.configure(text=self.app.kisalt(self.app.c_hedef_klasor, 32))
            self.app.label_klasor.configure(text=self.app.kisalt(self.app.hedef_klasor, 32))
            self.app.image_quality.delete(0, 'end'); self.app.image_quality.insert(0, str(webp_quality if self.app.combo_c_hedef_fmt.get() == 'WEBP' else quality))
            for name in ('image_metadata', 'image_lossless'):
                getattr(self.app, name).select() if changes[name] else getattr(self.app, name).deselect()
            self.status.configure(text='Ayarlar kaydedildi.')
        except (OSError, ValueError) as exc:
            self.status.configure(text=getattr(exc, 'message', str(exc)))

COOKIE_HELP=(
    '1. Güvendiğiniz bir cookies.txt dışa aktarma eklentisi seçin. Örnek: Get cookies.txt LOCALLY.',
    '2. İndirmek istediğiniz sitede hesabınıza kendiniz giriş yapın.',
    '3. Yalnız aktif sitenin çerezlerini Netscape cookies.txt biçiminde dışa aktarın.',
    '4. Çerez dosyası seç ile oluşturduğunuz .txt dosyasını seçin; ardından Çerez kullan seçeneğini açın.',
    'Uygulama tarayıcı profilinizi otomatik okumaz.',
    'Çerez dosyaları oturum bilgisi içerebilir. Dosyanızı üçüncü kişilerle paylaşmayın.',
)

RESTORE_HELP=(
    '1. Yeni sürümü kurduktan sonra Arşiv boşsa Ayarlar\'ı açın.',
    '2. Belgeler\\Cut Save Studio klasöründeki "Cut Save Studio - Geçmiş Yedeği.txt" dosyasını bulun. Yedek klasörünü aç düğmesi bu klasörü açar.',
    '3. Dosyayı yukarıdaki alana sürükleyin ya da Yedek dosyası seç ile seçin. Eski sürümün history.json dosyası da kabul edilir.',
    '4. Kayıtlar Arşiv\'e eklenir; aynı kayıt iki kez eklenmez. Arşivde son 60 kayıt görünür, yedek dosyası hepsini saklar.',
)
