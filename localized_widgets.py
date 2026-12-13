"""CTk presentation adapters: option values remain canonical for application logic."""
import ui_theme as brand
from customtkinter import *
import customtkinter as _ctk
import localization as _i18n
import ui_theme as _theme
_theme.install_ctk_palette(_ctk)


class _Window:
    def title(self, text=None):
        if text is None: return super().title()
        self._source_title = text
        _i18n.widgets.add(self)
        return super().title(_i18n.tr(text))

    def refresh_language(self):
        if hasattr(self, '_source_title'): super().title(_i18n.tr(self._source_title))


class CTk(_Window, _ctk.CTk): pass
class CTkToplevel(_Window, _ctk.CTkToplevel): pass

class CTkFont(_ctk.CTkFont):
    """Readable modern UI scale; native timeline pixel labels stay independent."""
    def __init__(self, *args, **kwargs):
        if not args:kwargs.setdefault('family','Segoe UI')
        if 'size' in kwargs and 9 <= kwargs['size'] <= 12:
            kwargs['size'] = 13 if kwargs['size'] <= 11 else 14
        super().__init__(*args, **kwargs)

class CTkFrame(_ctk.CTkFrame):
    def __init__(self, *args, **kwargs):
        if kwargs.get('corner_radius') in (6,8):kwargs['corner_radius']=_theme.CARD_RADIUS
        super().__init__(*args, **kwargs)


class _Text:
    def _display_text(self,value):
        value=_i18n.tr(value)
        return value[:1]+value[1:].lower() if getattr(self,'_sentence_case',False) and isinstance(value,str) else value
    def __init__(self, *args, **kwargs):
        self._source_text = {key: kwargs[key] for key in ('text', 'placeholder_text') if key in kwargs}
        for key, value in self._source_text.items():
            kwargs[key] = self._display_text(value)
        super().__init__(*args, **kwargs)
        _i18n.widgets.add(self)

    def configure(self, **kwargs):
        for key in ('text', 'placeholder_text'):
            if key in kwargs:
                self._source_text[key] = kwargs[key]
                kwargs[key] = self._display_text(kwargs[key])
        return super().configure(**kwargs)

    def refresh_language(self):
        super().configure(**{key: self._display_text(value) for key, value in self._source_text.items()})


class CTkLabel(_Text, _ctk.CTkLabel):
    def __init__(self, *args, **kwargs):
        self._sentence_case=kwargs.pop('sentence_case',False)
        if kwargs.get('text_color') == brand.BRAND_BLUE:
            kwargs['text_color'] = brand.PRIMARY_ACTION
        super().__init__(*args, **kwargs)

    def configure(self, **kwargs):
        if kwargs.get('text_color') == brand.BRAND_BLUE:
            kwargs['text_color'] = brand.PRIMARY_ACTION
        return super().configure(**kwargs)

class BrandSubtitle(CTkLabel):
    def refresh_language(self):
        _ctk.CTkLabel.configure(self,text=_i18n.tr(_theme.BRAND_SLOGAN).upper())


def brand_subtitle(parent):
    """One live-localized subtitle style for the main brand areas."""
    label = BrandSubtitle(parent, text=_theme.BRAND_SLOGAN, font=_ctk.CTkFont(size=13, weight='bold'),
                    text_color=_theme.BRAND_ORANGE, fg_color='transparent', anchor='w',
                    wraplength=500, justify='left')
    label.refresh_language()
    return label

class CTkButton(_Text, _ctk.CTkButton):
    """Shared primary text action, with a full hit area and keyboard activation."""
    def __init__(self, *args, **kwargs):
        self._filled_action = kwargs.pop('scs_role', None) == 'primary'
        self._primary_action = (kwargs.get('fg_color') in (None, _theme.BRAND_BLUE)
                                or kwargs.get('text_color') == _theme.BRAND_BLUE)
        if self._filled_action:
            kwargs.update(fg_color=_theme.BRAND_BLUE,hover=True,hover_color=_theme.BRAND_BLUE_HOVER,
                          border_width=0,text_color='#FFFFFF')
        elif self._primary_action:
            defaults = _theme.primary_style()
            defaults.pop('scs_role',None)
            defaults.update(kwargs)
            defaults.update(fg_color='transparent', hover=False, border_width=0,
                            text_color=_theme.PRIMARY_ACTION, text_color_disabled=_theme.TEXT_SECONDARY)
            kwargs = defaults
        super().__init__(*args, **kwargs)
        if self._filled_action:
            # White CTA text is invariant, even when it equals the light surface.
            self._theme_fixed_colors = {'text_color': '#FFFFFF'}
            if self._text_label is not None:
                self._text_label._theme_fixed_colors = {'foreground': '#FFFFFF'}
        if self._primary_action:
            self._canvas.configure(takefocus=1)
            self._canvas.bind('<Return>', lambda e: self.invoke(), add='+')
            self._canvas.bind('<space>', lambda e: self.invoke(), add='+')
            self._canvas.bind('<FocusIn>', lambda e: self.configure(border_width=1, border_color=_theme.FOCUS), add='+')
            self._canvas.bind('<FocusOut>', lambda e: self.configure(border_width=0), add='+')
            self.bind('<Enter>', lambda e: self._primary_tone(_theme.FOCUS), add='+')
            self.bind('<Leave>', lambda e: self._primary_tone(_theme.PRIMARY_ACTION), add='+')
            self.bind('<ButtonPress-1>', lambda e: self._primary_tone(_theme.FOCUS), add='+')

    def _primary_tone(self, color):
        if self.cget('state') != 'disabled' and not self._filled_action:
            self.configure(text_color=color)
class CTkEntry(_Text, _ctk.CTkEntry):
    def __init__(self, *args, **kwargs):
        if kwargs.get('fg_color') in (None, brand.SURFACE):
            kwargs['fg_color'] = brand.INPUT_SURFACE
        kwargs.setdefault('border_width', 1)
        kwargs.setdefault('corner_radius', brand.CONTROL_RADIUS)
        super().__init__(*args, **kwargs)
class CTkScrollbar(_ctk.CTkScrollbar):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        # CTk calls this from _draw; defer painting to the outer Tk event loop.
        self._canvas.update_idletasks = lambda: None
    def set(self, start_value, end_value):
        # Canvas can reissue identical fractions during update_idletasks inside
        # CTk's draw. Avoid recursively painting an unchanged scrollbar.
        start_value, end_value = float(start_value), float(end_value)
        if (start_value, end_value) == (self._start_value, self._end_value):
            return
        super().set(start_value, end_value)

class MinimalCheckBox(_Text, _ctk.CTkCheckBox):
    """Small visible square, full label hit target; selection is a light fill."""
    def __init__(self,*args,**kwargs):
        defaults=dict(checkbox_width=12,checkbox_height=12,border_width=1,
                      corner_radius=2,fg_color=brand.TEXT_PRIMARY,hover_color=brand.TEXT_SECONDARY,
                      border_color=brand.TEXT_SECONDARY,checkmark_color=brand.BACKGROUND,height=26)
        defaults.update(kwargs)
        super().__init__(*args,**defaults)

CTkCheckBox = MinimalCheckBox
class CTkSwitch(_Text, _ctk.CTkSwitch): pass


class _Options:
    def __init__(self, *args, **kwargs):
        self._source_values = list(kwargs.get('values', []))
        self._display_sources = {_i18n.tr(v): v for v in self._source_values}
        command = kwargs.pop('command', None)
        self._source_command = command
        kwargs['command'] = self._selected
        kwargs['values'] = list(self._display_sources)
        super().__init__(*args, **kwargs)
        _i18n.widgets.add(self)

    def _selected(self, value):
        if self._source_command:
            self._source_command(self._display_sources.get(value, value))

    def get(self):
        value = super().get()
        return self._display_sources.get(value, value)

    def set(self, value):
        self._display_sources[_i18n.tr(value)] = value
        return super().set(_i18n.tr(value))

    def configure(self, **kwargs):
        if 'values' in kwargs:
            self._source_values = list(kwargs['values'])
            self._display_sources = {_i18n.tr(v): v for v in self._source_values}
            kwargs['values'] = list(self._display_sources)
        if 'command' in kwargs:
            self._source_command = kwargs['command']
            kwargs['command'] = self._selected
        return super().configure(**kwargs)

    def refresh_language(self):
        current = self.get()
        self.configure(values=self._source_values)
        self.set(current)


class CTkOptionMenu(_Options, _ctk.CTkOptionMenu):
    def __init__(self,*args,**kwargs):
        from ui_theme import BRAND_BLUE,BRAND_BLUE_HOVER
        defaults=dict(fg_color=_theme.INPUT_SURFACE,button_color=_theme.INPUT_SURFACE,
                      button_hover_color=_theme.SURFACE_RAISED,text_color=_theme.TEXT_PRIMARY,
                      dynamic_resizing=False)
        defaults.update(kwargs);super().__init__(*args,**defaults)
        # Do not recursively process geometry events from inside _draw.
        self._canvas.update_idletasks = lambda: None
        # Caller overrides of fg_color must also reach the arrow segment.
        # Otherwise the split renderer leaves a differently coloured square end.
        self.configure(button_color=self.cget('fg_color'))
class CTkComboBox(_Options, _ctk.CTkComboBox):
    def __init__(self, *args, **kwargs):
        defaults = dict(fg_color=_theme.INPUT_SURFACE,
                        button_color=_theme.INPUT_SURFACE,
                        button_hover_color=_theme.SURFACE_RAISED,
                        border_width=0, corner_radius=_theme.CONTROL_RADIUS)
        defaults.update(kwargs)
        super().__init__(*args, **defaults)
        self.configure(button_color=self.cget('fg_color'))

class CTkScrollableFrame(_ctk.CTkScrollableFrame):
    """Remove only this scrollable frame's global bindings when it is destroyed."""
    def __init__(self, *args, **kwargs):
        self._owned_global_bindings = []
        super().__init__(*args, **kwargs)
        # This scrollbar is constructed by CTk, bypassing our public adapter.
        self._scrollbar._canvas.update_idletasks = lambda: None
        original_set = self._scrollbar.set
        def set_fraction(start, end):
            start, end = float(start), float(end)
            if (start, end) != (self._scrollbar._start_value, self._scrollbar._end_value):
                original_set(start, end)
        self._scrollbar.set = set_fraction
        option = 'xscrollcommand' if self._orientation == 'horizontal' else 'yscrollcommand'
        self._parent_canvas.configure(**{option: set_fraction})
        self._scrollbar_visible = True
        def overflow_set(start, end):
            set_fraction(start, end)
            needed = float(end)-float(start) < .999
            if needed != self._scrollbar_visible:
                self._scrollbar_visible = needed
                if needed: self._scrollbar.grid()
                else: self._scrollbar.grid_remove()
        self._parent_canvas.configure(**{option: overflow_set})

    def bind_all(self, sequence=None, func=None, add=None):
        binding = super().bind_all(sequence, func, add)
        if func is not None and binding:
            self._owned_global_bindings.append((sequence, binding))
        return binding

    def destroy(self):
        root = self._root()
        for sequence, binding in self._owned_global_bindings:
            # tkinter's targeted implementation preserves bindings belonging to peers.
            root._unbind(('bind', 'all', sequence), binding)
            script = root.tk.call('bind', 'all', sequence)
            root.tk.call('bind', 'all', sequence, script.rstrip('\n') + ('\n' if script.strip() else ''))
        self._owned_global_bindings = []
        super().destroy()
