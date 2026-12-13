"""Modern presentation tokens. Classic uses its own preserved palette module."""
from brand_identity import PRODUCT_NAME, BRAND_SLOGAN
DARK = dict(BACKGROUND='#0E0F12', SURFACE='#15171C', SURFACE_RAISED='#262A33',
            INPUT_SURFACE='#1B1E25', CARD_SURFACE='#1C2027',
            TEXT_PRIMARY='#F5F6F8', TEXT_SECONDARY='#A0A6B3', TEXT_MUTED='#A0A6B3',
            SEPARATION='#262A33', BRAND_BLUE='#365CF5', BRAND_BLUE_HOVER='#466BFF',
            PRIMARY_ACTION='#6F8CFF', FOCUS='#B5C3FF', NAV_ACTIVE='#6F8CFF',
            BRAND_ORANGE='#FF7B33', ORANGE_HOVER='#FF8A4C', AMBIENT_BLUE='#38558C',
            REORDER_GREEN='#61D6AE', DANGER_RED='#FF939F', WARNING='#E8BF78')
LIGHT = dict(BACKGROUND='#F4F5F9', SURFACE='#FFFFFF', SURFACE_RAISED='#E8ECF6',
             INPUT_SURFACE='#F7F8FB', CARD_SURFACE='#FAFBFE',
             TEXT_PRIMARY='#202632', TEXT_SECONDARY='#60697A', TEXT_MUTED='#60697A',
             SEPARATION='#DFE2EB', BRAND_BLUE='#365CF5', BRAND_BLUE_HOVER='#466BFF',
             PRIMARY_ACTION='#365CF5', FOCUS='#5364BC', NAV_ACTIVE='#365CF5',
             BRAND_ORANGE='#AD440A', ORANGE_HOVER='#8C3918', AMBIENT_BLUE='#CEDAFF',
             REORDER_GREEN='#15765B', DANGER_RED='#B82745', WARNING='#865D15')
# Web and Modern share one semantic accent source. Classic uses its frozen module.
import json
from runtime_paths import asset
_accents=json.loads(asset('assets/shared/brand_palette.json').read_text(encoding='utf-8'))
for _name,_palette in (('dark',DARK),('light',LIGHT)):
    _a=_accents[_name]
    _palette.update(BRAND_BLUE=_a['action'],BRAND_BLUE_HOVER=_a['hover'],
                    PRIMARY_ACTION=_a['link'],FOCUS=_a['focus'],NAV_ACTIVE=_a['link'],AMBIENT_BLUE=_a['glow'])
# Compatibility aliases are internal; semantic roles determine presentation.
for palette in (DARK, LIGHT):
    palette.update(TIMELINE_ACCENT=palette['BRAND_ORANGE'],
                   TIMELINE_HOVER=palette['ORANGE_HOVER'])
globals().update(DARK)
SPACING = (8, 12, 16, 24, 32)
CARD_RADIUS = 16
CONTROL_RADIUS = 10
MEDIA_DRAG = SURFACE
NEUTRAL_BUTTON = SURFACE
NEUTRAL_HOVER = SEPARATION
TIMELINE_TRACK = BACKGROUND
TIMELINE_ACCENT = BRAND_ORANGE
TIMELINE_HOVER = ORANGE_HOVER
TIMELINE_LINE_WIDTH = 2

def primary_style():
    return dict(scs_role='primary',fg_color=BRAND_BLUE,hover=True,hover_color=BRAND_BLUE_HOVER,
                border_width=0,corner_radius=CONTROL_RADIUS,height=44,
                text_color='#FFFFFF',text_color_disabled=TEXT_SECONDARY)

def secondary_style():
    return dict(fg_color=NEUTRAL_BUTTON,hover_color=NEUTRAL_HOVER,border_width=0,corner_radius=CONTROL_RADIUS,height=34,text_color=TEXT_PRIMARY)

def text_action_style():
    return dict(fg_color='transparent',hover=False,border_width=0,text_color=TEXT_SECONDARY)

def install_ctk_palette(ctk):
    """Explicit defaults also cover controls without a per-widget color override."""
    theme = ctk.ThemeManager.theme
    for name, values in theme.items():
        if not isinstance(values, dict):
            continue
        for key in list(values):
            if 'color' not in key:
                continue
            if values[key] == 'transparent':
                continue
            if key in ('text_color', 'dropdown_text_color'):
                values[key] = TEXT_PRIMARY
            elif 'text_color_disabled' in key or key == 'placeholder_text_color':
                values[key] = TEXT_SECONDARY
            elif key in ('border_color', 'hover_color', 'button_hover_color', 'dropdown_hover_color'):
                values[key] = SEPARATION
            elif key == 'button_color' and name in ('CTkScrollbar', 'CTkComboBox', 'CTkOptionMenu'):
                values[key] = SEPARATION
            elif key in ('progress_color', 'button_color', 'selected_color'):
                values[key] = BRAND_BLUE
            else:
                values[key] = SURFACE
    theme['CTk']['fg_color'] = BACKGROUND
    theme['CTkToplevel']['fg_color'] = BACKGROUND
    theme['CTkFrame']['top_fg_color'] = SURFACE
    theme['CTkButton'].update(secondary_style())
    for name in ('CTkEntry', 'CTkComboBox', 'CTkOptionMenu'):
        theme[name].update(fg_color=INPUT_SURFACE, corner_radius=CONTROL_RADIUS)
        if 'border_width' in theme[name]: theme[name]['border_width'] = 1
    for name in ('CTkComboBox', 'CTkOptionMenu'):
        theme[name].update(button_color=INPUT_SURFACE, button_hover_color=SURFACE_RAISED,
                           dropdown_fg_color=SURFACE_RAISED, dropdown_hover_color=SEPARATION)
