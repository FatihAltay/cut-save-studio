"""A click that acts on release, like a button: not on press, not after a drag.

Labels used as links opened their target on <Button-1> (the press): pressing
the output-folder label and dragging away opened Explorer anyway. Now the
action runs on <ButtonRelease-1>, only if the pointer is still over the
target and moved at most DRAG_PX since the press.
"""
import tkinter as tk

DRAG_PX = 6


def bind_click(widget, action, area=None):
    """Bind widget so that a real click runs action(). area: the whole target
    (a card whose children are bound one by one); defaults to widget."""
    area = area or widget
    state = {}

    def point(event):
        # Screen position from the receiving widget and the event's own x/y
        # (the release goes to the widget that got the press).
        return event.widget.winfo_rootx() + event.x, event.widget.winfo_rooty() + event.y

    def press(event):
        try:
            state['at'] = point(event)
        except tk.TclError:
            state.pop('at', None)

    def release(event):
        start = state.pop('at', None)
        if start is None:
            return None
        try:
            x, y = point(event)
            if abs(x - start[0]) > DRAG_PX or abs(y - start[1]) > DRAG_PX:
                return None
            left, top = area.winfo_rootx(), area.winfo_rooty()
            inside = left <= x < left + area.winfo_width() and top <= y < top + area.winfo_height()
        except tk.TclError:
            return None
        if inside:
            action()
        return None

    widget.bind('<ButtonPress-1>', press, add='+')
    widget.bind('<ButtonRelease-1>', release, add='+')
