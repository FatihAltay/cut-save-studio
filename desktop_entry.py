"""Modern executable entry, with a closed set of internal worker commands."""
import os,sys,json,subprocess
from pathlib import Path

def configure():
    from runtime_paths import resource_root
    root=resource_root();suffix='.exe' if os.name=='nt' else ''
    if getattr(sys,'frozen',False):
        os.environ['SCS_DENO_PATH']=str(root/'bin'/('deno'+suffix))
        lib=root/'vlc'
        os.environ['VLC_PLUGIN_PATH']=str(lib/'plugins')
        if os.name=='nt':
            os.environ['PYTHON_VLC_LIB_PATH']=str(lib/'libvlc.dll')
            os.environ['PYTHON_VLC_MODULE_PATH']=str(lib)
            if hasattr(os,'add_dll_directory'):
                global dll_directory
                dll_directory=os.add_dll_directory(str(lib))
        elif sys.platform=='darwin':os.environ['PYTHON_VLC_LIB_PATH']=str(lib/'lib/libvlc.dylib')
        else:os.environ['PYTHON_VLC_LIB_PATH']=str(lib/'libvlc.so.5')

def main():
    configure()
    if len(sys.argv)>1 and sys.argv[1]=='--scs-download-check':
        if len(sys.argv)!=3:raise SystemExit(2)
        from package_download_diagnostics import run
        run(sys.argv[2]);return
    if len(sys.argv)>1 and sys.argv[1]=='--scs-drop-check':
        if len(sys.argv)!=3:raise SystemExit(2)
        from package_drop_diagnostics import run
        run(sys.argv[2]);return
    if len(sys.argv)>1 and sys.argv[1]=='--scs-scroll-check':
        if len(sys.argv)!=3:raise SystemExit(2)
        from package_scroll_diagnostics import run
        run(sys.argv[2]);return
    if len(sys.argv)>1 and sys.argv[1]=='--scs-source-check':
        if len(sys.argv)!=3:raise SystemExit(2)
        from package_source_diagnostics import run
        run(sys.argv[2]);return
    if len(sys.argv)>1 and sys.argv[1]=='--scs-resize-check':
        if len(sys.argv)!=3:raise SystemExit(2)
        from package_resize_diagnostics import run
        run(sys.argv[2]);return
    if len(sys.argv)>1 and sys.argv[1]=='--scs-layer-check':
        if len(sys.argv)!=3:raise SystemExit(2)
        from package_layer_diagnostics import run
        run(sys.argv[2]);return
    if len(sys.argv)>1 and sys.argv[1]=='--scs-media-check':
        if len(sys.argv)!=3:raise SystemExit(2)
        from package_diagnostics import run
        run(sys.argv[2]);return
    if len(sys.argv)>1 and sys.argv[1]=='--scs-ytdlp-check':
        # Import a downloaded yt-dlp update in isolation before it is activated.
        if len(sys.argv) not in (3,4):raise SystemExit(2)
        # json is module-level: a local import here made json unbound in the
        # --scs-runtime-check branch below (UnboundLocalError in packages).
        import ytdlp_component
        try:result=ytdlp_component.self_check(sys.argv[2],sys.argv[3] if len(sys.argv)==4 else None)
        except Exception as error:
            # A rejected candidate is an expected outcome. Uncaught, the windowed
            # bootloader shows a traceback dialog and the check waits on it.
            print(json.dumps({'error':type(error).__name__,'detail':str(error)}));raise SystemExit(1)
        print(json.dumps(result));return
    if len(sys.argv)>1 and sys.argv[1]=='--scs-url-worker':
        if len(sys.argv)!=3 or (sys.argv[2]!='--spare' and Path(sys.argv[2]).name!='url-request.json'):raise SystemExit(2)
        sys.argv=[sys.argv[0],sys.argv[2]]
        from web.url_worker import run
        run();return
    if len(sys.argv)>1 and sys.argv[1]=='--scs-runtime-check':
        if len(sys.argv)!=3:raise SystemExit(2)
        from app_version import VERSION
        from runtime_paths import media_engine
        import vlc,tkinter
        data={'version':VERSION,'frozen':bool(getattr(sys,'frozen',False)),'tk':tkinter.TkVersion,'vlc':vlc.libvlc_get_version().decode()}
        for name in ('ffmpeg','ffprobe'):
            p=subprocess.run([media_engine(name),'-version'],capture_output=True,timeout=15)
            if p.returncode:raise SystemExit(3)
            data[name]=p.stdout.decode(errors='replace').splitlines()[0]
        from web.js_runtime import ready,runtime_path
        data['deno_ejs_ready']=ready(runtime_path())
        import importlib.metadata
        data['ejs']=importlib.metadata.version('yt-dlp-ejs')
        if os.name == 'nt':
            import win32crypt
            probe = b'Cut Save Studio synthetic DPAPI check'
            protected = win32crypt.CryptProtectData(probe, 'Synthetic package check', None, None, None, 0)
            data['dpapi_roundtrip'] = win32crypt.CryptUnprotectData(protected, None, None, None, 0)[1] == probe
            if not data['dpapi_roundtrip']:
                raise RuntimeError('Packaged current-user DPAPI roundtrip failed')
        Path(sys.argv[2]).write_text(json.dumps(data,indent=2),encoding='utf-8');return
    if any(a.startswith('--scs-') or a in ('-I','-m','-c') for a in sys.argv[1:]):raise SystemExit(2)
    # --design-preview remains a compatibility alias, never a different UI.
    try:
        # Before every heavy import: the user sees the logo while the window is built.
        import startup_splash
        startup_splash.show()
    except Exception:
        startup_splash=None
    try:
        import crash_log
        crash_log.install('modern')
    except Exception:
        crash_log=None  # Crash records are optional; never block startup.
    try:
        from desktop_app import create_app
        app=create_app()
    except BaseException:
        if startup_splash:startup_splash.close()  # not over the error dialog
        raise
    if crash_log:crash_log.attach_tk(app)
    app.mainloop()

def launch():
    diagnostic_flags = {
        '--scs-download-check', '--scs-scroll-check',
        '--scs-runtime-check', '--scs-media-check', '--scs-source-check',
        '--scs-resize-check', '--scs-layer-check', '--scs-drop-check',
    }
    diagnostic = len(sys.argv) == 3 and sys.argv[1] in diagnostic_flags
    target = Path(sys.argv[2]) if diagnostic else None
    # A failed diagnostic must never modify a destination that was already there.
    existed = target is not None and (target.exists() or target.is_symlink())
    try:
        main()
    except Exception as error:
        if not diagnostic:
            raise
        # A windowed bootloader otherwise opens an interactive exception dialog.
        # Do not overwrite caller-owned evidence or a concurrent destination.
        if not existed and not isinstance(error, FileExistsError):
            import traceback
            failure = (target.with_suffix('.error.json') if sys.argv[1] == '--scs-runtime-check'
                       else target / 'failure.json')
            try:
                failure.parent.mkdir(parents=True, exist_ok=True)
                with failure.open('x', encoding='utf-8') as stream:
                    json.dump({
                        'status': 'FAIL', 'diagnostic': sys.argv[1],
                        'error_type': type(error).__name__, 'error': str(error),
                        'traceback': traceback.format_exc(),
                    }, stream, indent=2)
            except OSError:
                pass
        raise SystemExit(1) from None

if __name__=='__main__':
    launch()
