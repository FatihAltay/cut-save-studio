"""Modern navigation wiring for the free desktop edition.

The former account, contact and web-interface panels were removed together with
the hosted service (backup: Yedek_KaldirmaOncesi_*). Local processing never
depended on them.
"""
import ui_theme as brand
from navigation_help import NavigationHelp


def install(app):
    help = NavigationHelp(app)
    app.service_selected = 'indir'

    def refresh_navigation():
        indicators = {'indir': app.ind_indicator, 'convert': app.conv_indicator, 'edit': app.edit_indicator}
        for key, indicator in indicators.items():
            wanted = brand.NAV_ACTIVE if key == app.service_selected else 'transparent'
            if indicator.cget('fg_color') != wanted:
                indicator.configure(fg_color=wanted)
    app.refresh_navigation = refresh_navigation
    original = app.sekme_degistir

    def select(key):
        help.hide(); app.service_selected = key
        original(key)
        refresh_navigation()
    app.sekme_degistir = select
    app.service_panels = {}; app.service_buttons = {}
    app.navigation_help = help; app.service_indicators = {}
    for button, label in [(app.btn_nav_indir, 'İndir'), (app.btn_nav_convert, 'Dönüştür'), (app.btn_nav_edit, 'Kurgu')]:
        help.attach(button, label)
