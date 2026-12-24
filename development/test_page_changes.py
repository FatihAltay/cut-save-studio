"""page_changes: a closed page's picture is only used while the page looks the same."""
import sys
import tkinter as tk
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import page_changes

root = tk.Tk()
page, other = tk.Frame(root), tk.Frame(root)
other.pack()
box = tk.Frame(page); box.pack()
label = tk.Label(box, text='a'); label.pack()
section = tk.Frame(page)                    # a closed section: not packed
inner = tk.Label(section, text='x'); inner.pack()
value = tk.StringVar(root, 'one')
field = tk.Entry(box, textvariable=value); field.pack()
unused = tk.StringVar(root, 'one')
tracker = page_changes.install({'page': (page,), 'other': (other,)})


def changed(action):
    since = tracker.stamp()
    action()
    return bool(tracker.changed('page', since))


assert not changed(lambda: None)
assert not changed(lambda: (label.cget('text'), label.configure('text'))), 'reading is no change'
assert changed(lambda: label.configure(text='b'))
assert changed(lambda: label.config(text='c'))
assert not changed(lambda: inner.configure(text='y')), 'inside a closed section'
assert changed(lambda: section.pack()), 'the section opens'
assert changed(lambda: inner.configure(text='z'))
assert changed(section.pack_forget)
assert changed(lambda: field.insert(0, 'q'))
assert changed(lambda: value.set('two'))
assert not changed(lambda: unused.set('two')), 'nothing on the page shows it'
extra = tk.Label(box); extra.pack()
assert changed(extra.destroy)
assert not changed(page.pack), 'opening the page itself'
assert not changed(lambda: tk.Label(other, text='n').pack()), 'another page'
since = tracker.stamp()
label.configure(text='d')
assert tracker.changed('page', since) and not tracker.changed('page', tracker.stamp())
root.destroy()
print('PAGE_CHANGES_PASS')
