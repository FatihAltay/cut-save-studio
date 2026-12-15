"""The Pixel Art rail button follows the monitor scale like the CTkButtons beside it.

Opens a withdrawn Tk window; run it on the hidden desktop (development/hidden_desktop.py).
"""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import customtkinter as ctk
from customtkinter import ScalingTracker
import modern_pixel_studio as studio


class RailScalingTest(unittest.TestCase):
    def setUp(self):
        self.root = ctk.CTk(); self.root.withdraw()
        self.addCleanup(self.root.destroy)
        rail = ctk.CTkFrame(self.root, width=54, height=46)
        rail.pack()
        self.neighbour = ctk.CTkButton(rail, text='x', width=48, height=44)
        self.neighbour.pack(side='right')
        self.button = studio.RailButton(rail, object(), lambda: None)
        self.button.pack(side='right')
        self.root.update_idletasks()

    def set_monitor(self, scale):
        ScalingTracker.window_dpi_scaling_dict[self.root] = scale
        ScalingTracker.update_scaling_callbacks_for_window(self.root)
        self.root.update_idletasks()

    def size(self):
        return int(self.button.cget('width')), int(self.button.cget('height'))

    def test_grows_and_shrinks_with_the_monitor(self):
        base = ScalingTracker.get_widget_scaling(self.root)
        self.assertEqual(self.size(), (round(48 * base), round(44 * base)))
        self.set_monitor(3.0)
        self.assertEqual(self.size(), (144, 132))
        self.assertEqual(self.button.winfo_reqwidth(), self.neighbour._canvas.winfo_reqwidth())
        self.set_monitor(1.0)
        self.assertEqual(self.size(), (48, 44))

    def test_unregisters_on_destroy(self):
        callbacks = ScalingTracker.window_widgets_dict[self.root]
        self.assertIn(self.button._scaling_callback, callbacks)
        self.button.destroy()
        self.assertNotIn(self.button._scaling_callback, callbacks)
        self.set_monitor(3.0)  # must not touch the destroyed canvas


if __name__ == '__main__':
    unittest.main()
