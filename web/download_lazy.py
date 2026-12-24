"""web.download_api on first use: its request models load FastAPI and pydantic
(about 0.25 s), which the desktop window does not need in order to open."""


def action(*args, **values):
    from web.download_api import action as run
    return run(*args, **values)


def selection(*args, **values):
    from web.download_api import selection as run
    return run(*args, **values)


def preload():
    """Load it in the background, so the first link does not wait for it either."""
    import threading

    def work():
        try:
            import web.download_api  # noqa: F401
        except Exception:
            pass
    threading.Thread(target=work, name='download-api-preload', daemon=True).start()
