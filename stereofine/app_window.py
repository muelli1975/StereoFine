"""Program-owned CustomTkinter windows with the native application icon."""
from pathlib import Path
import customtkinter as ctk

from .resources import asset_path
from .titlebar import restyle_tk_titlebar


class AppWindow(ctk.CTkToplevel):
    _deactivate_windows_window_header_manipulation = True

    def iconbitmap(self, bitmap=None, default=None):
        # CTk 5.2 queues its packaged icon even after a custom icon was set.
        if bitmap and Path(bitmap).name == 'CustomTkinter_icon_Windows.ico':
            return
        return super().iconbitmap(bitmap, default)

    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.attributes("-alpha", 0)
        if self.tk.call("tk", "windowingsystem") == "win32":
            self.iconbitmap(str(asset_path("stereofine.ico")))

    def finish_opening(self):
        self.update_idletasks()
        restyle_tk_titlebar(self)
        self.attributes("-alpha", 1)
