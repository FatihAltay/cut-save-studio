"""Shared original Download timeline; single cursor uses the same drawing/events."""
import ui_theme as brand
import tkinter as tk
from ui_theme import TIMELINE_TRACK, TIMELINE_ACCENT, TIMELINE_LINE_WIDTH

class CinematicSaberTimeline(tk.Canvas):
    def __init__(self, parent, total_duration=600, on_change=None, single=False, **kwargs):
        super().__init__(parent, bg=brand.SURFACE, highlightthickness=0, height=36, **kwargs)
        self.single = single
        self._animation_id = None
        self.total_duration = max(1, total_duration)
        self.in_point = 0
        self.out_point = total_duration
        self.on_change = on_change
        self.hover_handle = None
        self.drag_handle = None
        self.anim_in = 0.0
        self.anim_out = 0.0
        self.anim_running = False

        self.bind("<Configure>", lambda e: self.ciz())
        self.bind("<Motion>", self.on_motion)
        self.bind("<Leave>", self.on_leave)
        self.bind("<Button-1>", self.on_press)
        self.bind("<B1-Motion>", self.on_drag)
        self.bind("<ButtonRelease-1>", self.on_release)

    def set_duration(self, duration):
        self.total_duration = max(1, duration)
        self.in_point = 0
        self.out_point = self.total_duration
        self.ciz()

    def get_coords(self):
        w = self.winfo_width() - 32
        x1 = 16 + int((self.in_point / self.total_duration) * w)
        x2 = 16 + int((self.out_point / self.total_duration) * w)
        return x1, x2

    def trigger_animation(self):
        if not self.anim_running:
            self.anim_running = True
            self.animate_step()

    def animate_step(self):
        target_in = 1.0 if (self.hover_handle == "in" or self.drag_handle == "in") else 0.0
        target_out = 1.0 if (self.hover_handle == "out" or self.drag_handle == "out") else 0.0
        adim = 0.15
        
        degisti = False
        if abs(target_in - self.anim_in) > adim:
            self.anim_in += adim if target_in > self.anim_in else -adim
            degisti = True
        else:
            self.anim_in = target_in

        if abs(target_out - self.anim_out) > adim:
            self.anim_out += adim if target_out > self.anim_out else -adim
            degisti = True
        else:
            self.anim_out = target_out

        self.ciz()
        if degisti:
            self._animation_id = self.after(16, self.animate_step)
        else:
            self.anim_running = False

    def ciz(self):
        self.delete("all")
        w = self.winfo_width()
        h = self.winfo_height()
        if w <= 40: return
        cy = h // 2
        x_in, x_out = self.get_coords()
        track_start = 16 if self.single else x_in

        # Modern workspace palettes override these per widget; default is the original look.
        c = dict(track=TIMELINE_TRACK, gap=brand.SURFACE, line=TIMELINE_ACCENT, core=brand.ORANGE_HOVER,
                 halo=brand.SURFACE, ring=brand.SEPARATION, knob=brand.BRAND_ORANGE,
                 dot=brand.TEXT_PRIMARY, dot_outline=brand.ORANGE_HOVER)
        c.update(getattr(self, 'palette_override', None) or {})
        self.create_line(16, cy, w - 16, cy, fill=c['track'], width=4, capstyle=tk.ROUND)
        self.create_line(track_start, cy, x_in if self.single else x_out, cy, fill=c['gap'], width=5, capstyle=tk.ROUND)
        self.create_line(track_start, cy, x_in if self.single else x_out, cy, fill=c['line'], width=TIMELINE_LINE_WIDTH, capstyle=tk.ROUND)
        self.create_line(track_start, cy, x_in if self.single else x_out, cy, fill=c['core'], width=1, capstyle=tk.ROUND)

        handles = [("in", x_in, self.anim_in)]
        if not self.single: handles.append(("out", x_out, self.anim_out))
        for kind, x, anim_val in handles:
            if anim_val > 0.01:
                r3 = 18 * anim_val
                r2 = 12 * anim_val
                r1 = 7 * anim_val
                
                self.create_oval(x - r3, cy - r3, x + r3, cy + r3, fill=c['halo'], outline="")
                self.create_oval(x - r2, cy - r2, x + r2, cy + r2, fill=c['ring'], outline="")
                self.create_oval(x - r1, cy - r1, x + r1, cy + r1, fill=c['knob'], outline="")

            if c.get('shadow'):  # resting handles keep an opposite-tone ring
                self.create_oval(x - 8, cy - 8, x + 8, cy + 8, fill=c['shadow'], outline="")
            self.create_oval(x - 4, cy - 4, x + 4, cy + 4, fill=c['dot'], outline=c['dot_outline'], width=1)

    def on_motion(self, e):
        x_in, x_out = self.get_coords()
        prev = self.hover_handle
        if abs(e.x - x_in) <= 14: self.hover_handle = "in"
        elif not self.single and abs(e.x - x_out) <= 14: self.hover_handle = "out"
        else: self.hover_handle = None
        if prev != self.hover_handle and self.drag_handle is None: self.trigger_animation()

    def on_leave(self, e):
        if self.drag_handle is None:
            self.hover_handle = None
            self.trigger_animation()

    def on_press(self, e):
        x_in, x_out = self.get_coords()
        if abs(e.x - x_in) <= 16: self.drag_handle = "in"
        elif not self.single and abs(e.x - x_out) <= 16: self.drag_handle = "out"
        else:
            self.drag_handle = "in" if self.single or abs(e.x - x_in) < abs(e.x - x_out) else "out"
            self.on_drag(e)
        self.trigger_animation()

    def on_drag(self, e):
        if not self.drag_handle: return
        w = self.winfo_width() - 32
        x = max(16, min(self.winfo_width() - 16, e.x))
        if w <= 0: return
        oran = (x - 16) / w
        secilen_sn = int(oran * self.total_duration)
        if self.single: self.in_point = secilen_sn
        elif self.drag_handle == "in": self.in_point = min(secilen_sn, self.out_point - 1)
        elif self.drag_handle == "out": self.out_point = max(secilen_sn, self.in_point + 1)
        self.ciz()
        if self.on_change:
            if self.single: self.on_change(self.in_point)
            else: self.on_change(self.in_point, self.out_point)

    def on_release(self, e):
        self.drag_handle = None
        self.on_motion(e)
        self.trigger_animation()

    def set(self, value):
        """Set the single cursor without invoking the user callback."""
        self.in_point = max(0, min(self.total_duration, int(value)))
        self.ciz()

    def destroy(self):
        if self._animation_id is not None:
            self.after_cancel(self._animation_id)
            self._animation_id = None
        super().destroy()

