"""One scope selector and multiple format outputs; no media category modes."""
import localization
from localization import RawText
from download_scope_copy import copy as scope_copy

def install_modes(panel,tabs):
    tabs.grid_columnconfigure((0,1),weight=0,uniform='download_modes')
    panel.asset_buttons={}
    from download_outputs_ui import Outputs
    panel.outputs_ui=Outputs(panel)

def sync_layout(panel):
    # Audio-only sources have no video resolution/FPS to choose.
    if getattr(panel,'audio_only',False):panel.options.pack_forget()
    elif not panel.options.winfo_manager() and panel.outputs_ui.frame.winfo_manager():
        panel.options.pack(fill='x',pady=(12,4),before=panel.outputs_ui.frame) # back in its original place
    else:panel.options.pack(fill='x',pady=(12,4))
    panel.outputs_ui.frame.pack(fill='x',pady=(4,12))
    if panel.cut_mode:
        panel.main.pack(before=panel.options,fill='x');panel.cut_section.pack(before=panel.options,fill='x')
    else:panel.main.pack_forget();panel.cut_section.pack_forget();panel.stop()
    refresh(panel)
    panel.start_button.configure(state='normal' if panel.metadata and not panel.operation else 'disabled')

def refresh(panel):
    values=scope_copy(localization.language)
    for button,key in zip(panel.tab_buttons,('whole','cuts')):button.configure(text=RawText(values[key]))
    panel.outputs_ui.refresh()
    panel._asset_language=localization.language
