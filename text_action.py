"""Borderless localized secondary action with visible keyboard focus."""
import ui_theme as brand
import localized_widgets as ctk

class TextActionButton(ctk.CTkButton):
    def __init__(self, master, **kwargs):
        for key in ('fg_color', 'hover_color', 'border_width', 'text_color', 'hover'):
            kwargs.pop(key, None)
        super().__init__(master, fg_color='transparent', hover=False, border_width=0,
                         text_color=brand.BRAND_BLUE, text_color_disabled=brand.TEXT_SECONDARY, **kwargs)
        # The shared CTkButton owns keyboard/hover bindings exactly once.
