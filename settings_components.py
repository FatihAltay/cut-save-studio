"""Settings drawer sections: yt-dlp component, GPU encoding, app updates, feedback, support links."""
import threading
import webbrowser

import localized_widgets as ctk
from localization import RawText, Message
import ui_theme as brand


def _status(body):
    label = ctk.CTkLabel(body, text='', wraplength=300, justify='left', anchor='w', text_color=brand.TEXT_SECONDARY)
    label.pack(fill='x', padx=8, pady=(0, 6))
    return label


def _later(widget, fn):
    try:
        widget.after(0, fn)
    except RuntimeError:
        pass


def component_section(panel, body):
    import ytdlp_component as yc
    panel.heading(body, 'İndirme bileşeni (yt-dlp)')
    version = ctk.CTkLabel(body, text='', anchor='w'); version.pack(fill='x', padx=8)
    status = _status(body)

    def show():
        # Reading the version imports yt-dlp and hashes the update (~0.5 s):
        # never on the UI thread, the drawer is built while the window opens.
        def work():
            selected = yc.usable() and yc.active()
            text = Message('Kullanılan: {0} (güncellenmiş)', selected[1]) if selected else Message('Kullanılan: {0} (uygulamayla gelen)', yc.bundled_version())
            _later(version, lambda: version.configure(text=text))
        threading.Thread(target=work, daemon=True).start()
    version.configure(text='Kullanılan: …')
    body.after(1500, show)

    def update():
        status.configure(text='Denetleniyor…')
        def work():
            try:
                result, value = yc.update_if_due(force=True)
                text = {'updated': Message('{0} kuruldu ve doğrulandı. Sonraki indirmede kullanılır.', value),
                        'current': Message('Güncel ({0}).', value)}.get(result, 'Denetlendi.')
            except Exception as exc:
                text = Message('Güncelleme alınamadı: {0}', type(exc).__name__ + (f' ({exc})' if str(exc).startswith('component_') else ''))
            _later(status, lambda: (status.configure(text=text), show()))
        threading.Thread(target=work, daemon=True).start()

    def bundled():
        yc.use_bundled(); show(); status.configure(text='Uygulamayla gelen sürüme dönüldü.')

    ctk.CTkButton(body, text='Güncellemeleri denetle ve kur', command=update).pack(fill='x', padx=8, pady=3)
    ctk.CTkButton(body, text='Uygulamayla gelen sürüme dön', command=bundled, fg_color=brand.SURFACE_RAISED,
                  text_color=brand.TEXT_PRIMARY).pack(fill='x', padx=8, pady=3)
    panel.help(body, 'Siteler değiştikçe indirme bileşeni ayrıca güncellenir; resmî sürüm SHA-256 ile doğrulanır ve denenmeden etkinleşmez. Uygulama 6 saatte bir kendisi denetler.')


def hardware_section(panel, body):
    import hardware_encoding as hw
    panel.heading(body, 'Ekran kartıyla kodlama')
    check = ctk.CTkCheckBox(body, text='H.264 / H.265 çıktılarında ekran kartını kullan')
    if hw.enabled():
        check.select()
    check.pack(anchor='w', padx=8, pady=4)
    status = _status(body)

    def detect(then_enable=False):
        status.configure(text='Ekran kartı kodlayıcıları deneniyor…')
        def work():
            found = hw.available(refresh=True)
            text = Message('Bulunan: {0}', ', '.join(f'{k} → {v}' for k, v in found.items())) if found else 'Bu bilgisayarda çalışan bir ekran kartı kodlayıcısı bulunamadı; işlemci kullanılır.'
            _later(status, lambda: status.configure(text=text))
        threading.Thread(target=work, daemon=True).start()

    def toggle():
        hw.set_enabled(bool(check.get()))
        if check.get():
            detect()
        else:
            status.configure(text='Kapalı: işlemci kullanılır.')
    check.configure(command=toggle)
    ctk.CTkButton(body, text='Ekran kartını algıla', command=detect, fg_color=brand.SURFACE_RAISED,
                  text_color=brand.TEXT_PRIMARY).pack(fill='x', padx=8, pady=3)
    panel.help(body, 'NVIDIA, Intel veya AMD kartla dışa aktarma çok hızlanır. Kesim sınırları ve doğrulama değişmez; dosya boyutu biraz büyüyebilir.')


def mascot_section(panel, body):
    import tkinter
    import desktop_mascot as dm
    import mascot_sprites
    from localization import tr
    if not dm.SUPPORTED:
        return
    panel.heading(body, 'Kedi')
    prefs = dm.settings()
    show = ctk.CTkCheckBox(body, text='Kediyi göster')
    roam = ctk.CTkCheckBox(body, text='Kendi kendine gezinsin')
    sound = ctk.CTkCheckBox(body, text='Kedi sesleri')
    if prefs['enabled']:
        show.select()
    if prefs['roam']:
        roam.select()
    if prefs.get('sound', True):
        sound.select()
    labels = mascot_sprites.labels()
    names = [tr(v) for v in labels.values()]
    keys = list(labels)
    level_label = ctk.CTkLabel(body, text='', anchor='w')
    volume = ctk.CTkSlider(body, from_=0, to=100, number_of_steps=10)
    volume.set(prefs.get('volume', 70))

    def show_level(value=None):
        v = int(round(float(volume.get())))
        level_label.configure(text=RawText(tr(Message('Kedi ses düzeyi')) + f': %{v}' if __import__('localization').language == 'tr' else tr(Message('Kedi ses düzeyi')) + f': {v}%'))
    show_level()
    pick = ctk.CTkOptionMenu(body, values=names)
    pick.set(names[keys.index(prefs['cat'])] if prefs['cat'] in keys else names[0])

    def apply(*_):
        cat = keys[names.index(pick.get())] if pick.get() in names else prefs['cat']
        dm.save_settings(enabled=bool(show.get()), roam=bool(roam.get()), sound=bool(sound.get()), cat=cat,
                         volume=int(round(float(volume.get()))))
        show_level()
        mascot = getattr(tkinter._default_root, 'mascot', None)
        if mascot is not None:
            mascot.prefs = dm.settings(); mascot.last_drawn = None
    show.configure(command=apply); roam.configure(command=apply); sound.configure(command=apply); pick.configure(command=apply)
    show.pack(anchor='w', padx=8, pady=4)
    roam.pack(anchor='w', padx=8, pady=4)
    sound.pack(anchor='w', padx=8, pady=4)
    level_label.pack(fill='x', padx=8, pady=(6, 0))
    volume.configure(command=apply)
    volume.pack(fill='x', padx=8, pady=(0, 6))
    pick.pack(fill='x', padx=8, pady=4)
    panel.help(body, 'Kedi çizimleri: Pet Cats Pack, LuizMelo (CC0). Kediye tıklayınca işler, sağ tıklayınca seçenekler açılır.')
    panel.help(body, 'Miyav ve mırlama: Cat Purr & Meow, Kerzoven (CC0).')
    panel.help(body, RawText('Cat Pur Purring Snoring Sleeping Beautiful Real Sounds Of My Kitty by DudeAwesome -- https://freesound.org/s/790281/ -- License: Attribution 4.0'))


def update_section(panel, body):
    import app_update
    from app_version import RELEASE_REPOSITORY
    panel.heading(body, 'Uygulama güncellemesi')
    status = _status(body)
    link = {'url': None}
    open_button = ctk.CTkButton(body, text='İndirme sayfasını aç', command=lambda: link['url'] and webbrowser.open(link['url']))

    def check():
        status.configure(text='Denetleniyor…')
        def work():
            try:
                release = app_update.latest()
                if release and app_update.newer(release['version']):
                    link['url'] = release['url']; text = Message('Yeni sürüm var: {0}', release['version'])
                elif release:
                    text = 'Güncel sürümü kullanıyorsunuz.'
                else:
                    text = 'Yayımlanmış sürüm bulunamadı.'
            except Exception:
                text = Message('Sürüm bilgisi alınamadı ({0}). Depo henüz herkese açık değilse bu normaldir.', RELEASE_REPOSITORY)
            def done():
                status.configure(text=text)
                if link['url'] and not open_button.winfo_manager():
                    open_button.pack(fill='x', padx=8, pady=3)
            _later(status, done)
        threading.Thread(target=work, daemon=True).start()
    ctk.CTkButton(body, text='Yeni sürümü denetle', command=check).pack(fill='x', padx=8, pady=3)


def support_section(panel, body):
    from app_version import SUPPORT_LINKS
    links = [(name, url) for name, url in SUPPORT_LINKS if url.startswith('https://')]
    if not links:
        return
    panel.heading(body, 'Destek ol')
    panel.help(body, 'Uygulama ücretsizdir ve reklam içermez. İsterseniz geliştirmeye bağışla destek olabilirsiniz.')
    for name, url in links:
        ctk.CTkButton(body, text=RawText(name), command=lambda u=url: webbrowser.open(u)).pack(fill='x', padx=8, pady=3)


def feedback_section(panel, body):
    import feedback_links
    panel.heading(body, 'Geri bildirim')
    status = _status(body)

    def report():
        url = feedback_links.issue_url()
        if not feedback_links.open_url(url):
            status.configure(text=Message('Tarayıcı açılamadı. Adres: {0}', RawText(url.split('?')[0])))
    ctk.CTkButton(body, text='GitHub\'da hata bildir', command=report).pack(fill='x', padx=8, pady=3)
    panel.help(body, 'Herkese açık bir GitHub hata kaydı sayfası açılır. Sürüm, Windows sürümü ve dil kendiliğinden yazılır; dosya adı veya klasör bilgisi gönderilmez.')


def contact_footer(parent):
    """One-line contact note pinned under the drawer; the address opens the mail program."""
    import feedback_links
    from app_version import CONTACT_EMAIL
    label = ctk.CTkLabel(parent, text=Message('İletişim için {0} adresine e-posta gönderebilirsiniz.', RawText(CONTACT_EMAIL)),
                         wraplength=345, justify='center', cursor='hand2', text_color=brand.TEXT_SECONDARY,
                         font=ctk.CTkFont(size=11))
    from click_release import bind_click
    bind_click(label, lambda: feedback_links.open_url(feedback_links.mail_url()))
    return label


def seek_section(panel, body):
    import seek_preferences as sp
    panel.heading(body, 'Önizlemede atlama')
    row = ctk.CTkFrame(body, fg_color='transparent'); row.pack(fill='x', padx=8, pady=4)
    values = [sp.label(v) + ' sn' for v in sp.PRESETS]
    box = ctk.CTkComboBox(row, values=values, width=140)
    box.set(sp.label(sp.get()) + ' sn'); box.pack(side='left')
    status = _status(body)

    def apply(value=None):
        try:
            seconds = sp.set(value if value is not None else box.get())
        except ValueError:
            status.configure(text='Geçerli bir süre yazın: 0,04 – 3600 saniye (ör. 5, 2,5 veya 1:30).'); return
        box.set(sp.label(seconds) + ' sn')
        panel_url = getattr(panel.app, 'public_url_panel', None)
        if panel_url is not None and hasattr(panel_url, 'apply_seek_step'):
            panel_url.apply_seek_step(seconds)
        status.configure(text=Message('← / → tuşları ve düğmeler {0} saniye atlar; Shift + ← / → bir kare ilerler.', sp.label(seconds)))
    box.configure(command=apply)
    box.bind('<Return>', lambda e: apply())
    ctk.CTkButton(row, text='Uygula', width=90, command=apply).pack(side='left', padx=8)
    panel.help(body, 'Hazır değerlerden seçin ya da kutuya istediğiniz süreyi yazın (ör. 7, 2,5 veya 1:30).')


def install(panel, body):
    for section in (seek_section, component_section, hardware_section, mascot_section, update_section, feedback_section, support_section):
        try:
            section(panel, body)
        except Exception:
            # A broken optional section must never prevent the settings drawer from opening.
            pass
