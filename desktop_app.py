"""Canonical product UI construction for the executable and development launcher."""

def create_app(studio=None):
    # Before yt-dlp/curl_cffi load: curl cannot open a CA path with non-ASCII characters.
    from ca_bundle import ensure_ascii_ca
    ensure_ascii_ca()
    if studio is None:
        import StudioPro as studio
    from tk_palette_calls import install as skip_palette_calls
    skip_palette_calls()
    from desktop_design_preview import install
    # Do not monkey-patch CTk/Tk constructors or withdraw during construction:
    # native title-bar callbacks can restore a cached withdrawn window state.
    # While the window is built (transparent) repaints are only collected; the
    # reveal paints each visible widget once with its final values.
    import startup_batch
    startup_batch.begin()
    try:
        app = studio.ModernDownloaderStudio()
    except Exception:
        startup_batch.cancel()
        raise
    try:
        install(app)
        from modern_brand_header import WorkspaceBrand
        app.workspace_brand = WorkspaceBrand(app)
        from modern_repaint import install as install_repaint
        install_repaint(app)
        from modern_split_scroll import install as install_split_scroll
        install_split_scroll(app)
        from modern_pixel_studio import install as install_pixel_studio
        install_pixel_studio(app)
        from modern_supported_sites import install as install_sites
        install_sites(app)
        from modern_smooth_scroll import install as install_smooth_scroll
        install_smooth_scroll(app)
    except Exception:
        startup_batch.cancel()
        app.destroy()
        raise
    workspace = getattr(app, 'design_workspace', None)
    if workspace is not None:
        workspace.open_first_page()
    from window_reveal import reveal_when_settled
    hooks = []
    if workspace is not None:
        # Colours, fonts and button widths of the first periodic pass.
        hooks.append(workspace.refresh_once)
    polish = getattr(app, 'ui_polish', None)
    if polish is not None:
        # Run the polish layer's periodic pass once on the settled page, so its
        # first tick cannot move anything after the window is shown.
        hooks.append(polish.settle_once)
    url_panel = getattr(app, 'public_url_panel', None)
    if url_panel is not None and hasattr(url_panel, 'show_resolve'):
        # Resolve shows only with a link: hide it before the window appears, not on the first poll.
        hooks.insert(0, lambda: url_panel.show_resolve(bool(url_panel.url.get().strip())))
    reveal_when_settled(app, before_show=hooks)
    # The cat mascot is decoration: it must never stop the app from starting. It starts once
    # the window is shown (window_reveal sets alpha 1), on the settled page: started during
    # the startup layout passes, the cards under it moved and it fell into the footer.
    def start_cat(tries=[0]):
        try:
            shown = float(app.attributes('-alpha')) >= 0.99
        except Exception:
            return
        tries[0] += 1
        if not shown and tries[0] < 60:
            app.after(100, start_cat); return
        try:
            from desktop_mascot import install as install_mascot
            install_mascot(app)
        except Exception:
            import logging
            logging.getLogger(__name__).exception('mascot not started')
        from web.download_lazy import preload
        app.after(1500, preload)
    app.after(100, start_cat)
    # CTk's first mainloop() withdraws a window it has not seen through its own update(),
    # recolours the title bar, runs a nested update() until the event queue is idle and only
    # then shows the window again. With the periodic passes (and the cat) that queue is
    # rarely idle: the window stayed hidden for seconds and the reveal above ran unseen.
    # The title bar colour was already set in CTk's constructor (which left it withdrawn).
    # So: map it here (still at alpha 0 until window_reveal shows it) and tell CTk it exists.
    if getattr(app, '_window_exists', True) is False:
        app._window_exists = True
        try:
            app.deiconify()
        except Exception:
            pass
    return app
