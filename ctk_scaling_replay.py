"""Keep the Modern layout intact when the window changes DPI scale.

On every scale change CustomTkinter replays each widget's last recorded
pack/grid/place call. Two things went wrong on a 300 % monitor:

* The replay repeated positional options. `entry.pack(in_=row, ...)` was
  replayed with in_, and Tk appends a widget packed with -in to the END of
  the packing order: the link field jumped behind the Paste button.
* Later `grid_configure`/`pack_configure` changes were not recorded, so the
  replay restored the first call: the folder button stretched again
  (sticky='ew' instead of 'w').

This keeps placements as they are: the replay only rescales size options of a
widget that is still managed by the same geometry manager (a hidden widget is
not shown again), and *_configure calls update the recorded call. Installed by
the Modern window only; Classic never loads it.
"""
POSITION = ('in', 'in_', 'before', 'after')
PADDING = ('padx', 'pady')


def unscaled(widget, options):
    """Raw-pixel padding expressed in CTk's unscaled units.

    A replay multiplies padding by the widget scale; dividing by the current
    scale here makes the replay at the same scale give the same pixels, and
    proportionally more/less on another monitor.
    """
    try:
        scale = float(widget._get_widget_scaling()) or 1.0
    except Exception:
        scale = 1.0
    out = dict(options)
    for key in PADDING:
        value = out.get(key)
        if isinstance(value, (int, float)):
            out[key] = value / scale
        elif isinstance(value, tuple) and all(isinstance(v, (int, float)) for v in value):
            out[key] = tuple(v / scale for v in value)
    return out


def _kind(call):
    name = getattr(call['function'], '__name__', '')
    return name.split('_')[0]  # pack_configure -> pack


def replay(widget):
    call = getattr(widget, '_last_geometry_manager_call', None)
    if call is None:
        return
    kind = _kind(call)
    try:
        if widget.winfo_manager() != kind:
            return
    except Exception:
        return
    kwargs = {k: v for k, v in call['kwargs'].items() if k not in POSITION}
    call['function'](**widget._apply_argument_scaling(kwargs))


def install():
    from customtkinter.windows.widgets.core_widget_classes.ctk_base_class import CTkBaseClass
    if getattr(CTkBaseClass, '_scs_replay_fix', False):
        return
    CTkBaseClass._scs_replay_fix = True
    original_set_scaling = CTkBaseClass._set_scaling

    def _set_scaling(self, new_widget_scaling, new_window_scaling):
        call = self._last_geometry_manager_call
        self._last_geometry_manager_call = None  # suppress CTk's own replay
        try:
            original_set_scaling(self, new_widget_scaling, new_window_scaling)
        finally:
            if self._last_geometry_manager_call is None:
                self._last_geometry_manager_call = call
        replay(self)
    CTkBaseClass._set_scaling = _set_scaling

    import tkinter as tk
    raw = {'pack': tk.Pack.pack_configure, 'grid': tk.Grid.grid_configure}

    def recording(kind):
        def configure(self, cnf=None, **kw):
            options = dict(cnf or {}, **kw)
            # Applied exactly as before (raw pixels): the first look at any
            # scale stays what it was. Only the record changes.
            result = raw[kind](self, **options)
            call = self._last_geometry_manager_call
            kept = {}
            if call is not None and _kind(call) == kind:
                kept = {k: v for k, v in call['kwargs'].items() if k not in POSITION}
            self._last_geometry_manager_call = {
                'function': raw[kind].__get__(self),
                'kwargs': dict(kept, **unscaled(self, options))}
            return result
        configure.__name__ = kind + '_configure'
        return configure

    # Not place: CTk's place() rejects width/height, which place_configure allows.
    for kind in ('pack', 'grid'):
        setattr(CTkBaseClass, kind + '_configure', recording(kind))
