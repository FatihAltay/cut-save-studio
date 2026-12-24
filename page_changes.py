"""Has a page changed since its picture was taken?

A tab shows its stored picture at once (desktop_ui_polish.frozen). While the
page is closed a download may finish or a queue row may change: the picture
would show the old state for up to half a second. Everything drawn on a page
goes through a handful of tkinter methods; they note the widget they touch.
"""
import time
import tkinter as tk

_tracker = None

_DRAWING = ((tk.Misc, '_configure'), (tk.Canvas, '_create'), (tk.Canvas, 'coords'), (tk.Canvas, 'move'),
            (tk.Canvas, 'delete'), (tk.Entry, 'insert'), (tk.Entry, 'delete'), (tk.Text, 'insert'),
            (tk.Text, 'delete'), (tk.Listbox, 'insert'), (tk.Listbox, 'delete'))
# Something appears, moves or leaves: its parent looks different too.
_PLACING = ((tk.Pack, ('pack', 'pack_configure')), (tk.Pack, ('pack_forget', 'forget')),
            (tk.Grid, ('grid', 'grid_configure')), (tk.Grid, ('grid_forget', 'forget')), (tk.Grid, ('grid_remove',)),
            (tk.Place, ('place', 'place_configure')), (tk.Place, ('place_forget', 'forget')),
            (tk.BaseWidget, ('destroy',)))


def _hook_drawing(cls, name):
    original = cls.__dict__[name]
    reads = name == '_configure'

    def noted(widget, *args, **kwargs):
        # _configure(cmd, cnf, kw) without options, or with only a name, reads.
        if _tracker is not None and (not reads or any(a and not isinstance(a, str) for a in args[1:3])):
            _tracker.touch(widget._w)
        return original(widget, *args, **kwargs)
    noted._scs_changes = True
    setattr(cls, name, noted)


def _hook_placing(cls, names):
    original = cls.__dict__[names[0]]

    def noted(widget, *args, **kwargs):
        if _tracker is not None:
            _tracker.touch(widget._w.rpartition('.')[0])
        return original(widget, *args, **kwargs)
    noted._scs_changes = True
    for name in names:
        setattr(cls, name, noted)


def _hook_variables():
    original = tk.Variable.__dict__['set']

    def noted(variable, value):
        if _tracker is not None:
            _tracker.variable(variable._name)
        return original(variable, value)
    noted._scs_changes = True
    tk.Variable.set = tk.Variable.initialize = noted


class Tracker:
    """When each widget of a page was last touched.

    A picture is taken at some stamp(); changed(page, since) lists what looks
    different after it.
    """

    def __init__(self, roots):
        """roots: page -> widgets that hold everything the page shows."""
        self.roots = {}
        for page, widgets in roots.items():
            paths = [str(getattr(w, '_parent_frame', w)) for w in widgets if w is not None]
            self.roots[page] = tuple(path + '.' for path in paths)
        self.tk = next(w for widgets in roots.values() for w in widgets if w is not None).tk
        self.count = 0
        self.touched = {page: {} for page in roots}     # path -> count
        self.variables = {}                             # name -> count
        self.at = dict.fromkeys(roots, 0.0)

    def watch(self, name, widget):
        """One more area, or its widget was built anew."""
        self.roots[name] = (str(widget) + '.',)
        self.touched.setdefault(name, {})
        self.at.setdefault(name, 0.0)

    def stamp(self):
        return self.count

    def touch(self, path):
        for page, prefixes in self.roots.items():
            for prefix in prefixes:
                if path.startswith(prefix) or path == prefix[:-1]:
                    self.count += 1
                    self.touched[page][path] = self.count
                    self.at[page] = time.monotonic()
                    return

    def variable(self, name):
        self.count += 1
        self.variables[name] = self.count

    def shown(self, page):
        """path -> text of the page's fields and labels bound to a variable."""
        call, found = self.tk.call, {}
        stack = [prefix[:-1] for prefix in self.roots[page]]
        while stack:
            path = stack.pop()
            try:
                stack.extend(self.tk.splitlist(call('winfo', 'children', path)))
                if call('winfo', 'class', path) in ('Entry', 'Label'):
                    name = str(call(path, 'cget', '-textvariable'))
                    if name:
                        found[path] = name
            except tk.TclError:
                continue
        return found

    def visible(self, path, page):
        """On the page once it is open: every ancestor is managed."""
        root = next((p[:-1] for p in self.roots[page] if (path + '.').startswith(p)), None)
        try:
            if root is None or not self.tk.call('winfo', 'exists', path):
                return False
            while path != root:
                if not self.tk.call('winfo', 'manager', path):
                    return False
                path = path.rpartition('.')[0]
        except tk.TclError:
            return False
        return True

    def changed(self, page, since):
        """The widgets that look different now (the first few), or []."""
        out = []
        for path, count in list(self.touched.get(page, {}).items()):
            if count <= since:
                continue
            if self.visible(path, page):
                out.append(path)
                if len(out) >= 5:
                    return out
            else:
                del self.touched[page][path]    # opening it would touch its parent
        names = {name for name, count in self.variables.items() if count > since}
        if names and page in self.roots:
            out += [path for path, name in self.shown(page).items() if name in names and self.visible(path, page)]
        return out


def install(roots):
    global _tracker
    _tracker = Tracker(roots)
    if not getattr(tk.Misc.__dict__['_configure'], '_scs_changes', False):
        for cls, name in _DRAWING:
            _hook_drawing(cls, name)
        for cls, names in _PLACING:
            _hook_placing(cls, names)
        _hook_variables()
    return _tracker
