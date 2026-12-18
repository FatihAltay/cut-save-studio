"""Canonical product UI construction for the executable and development launcher."""

def create_app(studio=None):
    # Before yt-dlp/curl_cffi load: curl cannot open a CA path with non-ASCII characters.
    from ca_bundle import ensure_ascii_ca
    ensure_ascii_ca()
    if studio is None:
        import StudioPro as studio
    from desktop_design_preview import install
    # Do not monkey-patch CTk/Tk constructors or withdraw during construction:
    # native title-bar callbacks can restore a cached withdrawn window state.
    app = studio.ModernDownloaderStudio()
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
        app.destroy()
        raise
    from window_reveal import reveal_when_settled
    hooks = []
    workspace = getattr(app, 'design_workspace', None)
    if workspace is not None:
        from desktop_download_copy import fit_controls
        hooks.append(lambda: fit_controls(workspace))
    polish = getattr(app, 'ui_polish', None)
    if polish is not None:
        # Run the polish layer's periodic pass once on the settled page, so its
        # first tick cannot move anything after the window is shown.
        hooks.append(polish.settle_once)
    reveal_when_settled(app, before_show=hooks)
    # The cat mascot is decoration: it must never stop the app from starting.
    try:
        from desktop_mascot import install as install_mascot
        install_mascot(app)
    except Exception:
        import logging
        logging.getLogger(__name__).exception('mascot not started')
    return app
