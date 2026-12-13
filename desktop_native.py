"""Native video-surface binding. Does not change system settings or install codecs."""
import ctypes
import os
import sys
from pathlib import Path


def bind_video(player, widget):
    widget.update_idletasks()
    if sys.platform == 'win32':
        player.set_hwnd(widget.winfo_id())
    elif sys.platform == 'darwin':
        # Tk's drawable ID is NOT an NSView. Use the bridge exported by the
        # same bundled Tk library (python-vlc's tkvlc example uses this bridge).
        from runtime_paths import resource_root
        roots = [resource_root()]
        if not getattr(sys, 'frozen', False):
            roots += [Path(sys.base_prefix)]
        candidates = []
        for root in roots:
            candidates.extend(root.rglob('libtk*.dylib'))
            candidates.extend(root.rglob('Tk.framework/Versions/*/Tk'))
        for path in candidates:
            try:
                library = ctypes.CDLL(str(path))
                bridge = library.TkMacOSXGetRootControl
            except (OSError, AttributeError):
                continue
            bridge.argtypes = [ctypes.c_void_p]
            bridge.restype = ctypes.c_void_p
            view = bridge(widget.winfo_id())
            if view:
                player.set_nsobject(view)
                # Keep the library loaded for the lifetime of the widget.
                widget._scs_tk_video_library = library
                return
        raise RuntimeError('Embedded video needs the matching bundled macOS Tk NSView bridge.')
    else:
        if not os.environ.get('DISPLAY'):
            raise RuntimeError('Embedded video requires X11 or an available XWayland display.')
        player.set_xwindow(widget.winfo_id())
