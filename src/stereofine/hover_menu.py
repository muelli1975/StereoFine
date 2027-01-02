"""Native LUT selection and work-area utilities for the controls guide."""
from __future__ import annotations

from . import ui_ctk as ui_widgets
import sys
import tkinter as tk
from . import ui_standard as ui

import customtkinter as ctk


def work_area(widget):
    if sys.platform.startswith('win'):
        try:
            import ctypes
            from ctypes import wintypes
            class Info(ctypes.Structure):
                _fields_ = [('size', wintypes.DWORD), ('monitor', wintypes.RECT),
                            ('work', wintypes.RECT), ('flags', wintypes.DWORD)]
            # Keep this local Info pointer type off the shared user32 functions.
            # Tooltips use their own monitor structure after the menu closes.
            user = ctypes.WinDLL("user32")
            user.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
            user.MonitorFromWindow.restype = wintypes.HANDLE
            user.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(Info)]
            user.GetMonitorInfoW.restype = wintypes.BOOL
            monitor = user.MonitorFromWindow(wintypes.HWND(widget.winfo_id()), 2)
            info = Info(); info.size = ctypes.sizeof(info)
            if user.GetMonitorInfoW(monitor, ctypes.byref(info)):
                r = info.work
                return r.left, r.top, r.right, r.bottom
        except (OSError, AttributeError):
            pass
    return 0, 0, widget.winfo_screenwidth(), widget.winfo_screenheight()


class ModalScrollableFrame(ctk.CTkScrollableFrame):
    def bind_all(self, sequence=None, func=None, add=None):
        # CTk registers wheel/Shift callbacks application-wide. A short-lived
        # popup owns its bindings so closing it also removes those callbacks.
        return self.winfo_toplevel().bind(sequence, func, add)


class HoverOptionMenu(ui_widgets.CTkOptionMenu):
    """Use Tk cascades for LUT families and preview only the active leaf."""
    def __init__(self, *args, before_open, on_hover, on_cancel, **kwargs):
        self.is_open = False
        self.before_open, self.on_hover, self.on_cancel = before_open, on_hover, on_cancel
        self.section_headers = {}
        self.builtin_count = 0
        self.groups = []
        super().__init__(*args, **kwargs)
        self._dropdown_menu.bind("<Unmap>", self._unmapped, add="+")
        self._dropdown_menu.bind("<<MenuSelect>>", self._highlight, add="+")

    def _highlight(self, event):
        if not self.is_open:
            return
        menu = event.widget
        index = menu.index("active")
        if index is not None and menu.type(index) == "command":
            self.on_hover(menu.entrycget(index, "label"))
        elif menu is self._dropdown_menu:
            self.on_cancel()

    def _build_menu(self):
        menu = self._dropdown_menu
        menu.configure(values=[])
        for group in self.groups:
            group.destroy()
        self.groups.clear()
        ui.prepare_dropdown(menu)
        face = menu.tk.call(menu._w, "cget", "-font")
        values = self.cget("values")
        selected = self.get()
        marks = []
        first = 0
        starts = list(self.section_headers)
        for start, end in zip(starts, starts[1:] + [self.builtin_count]):
            group = tk.Menu(menu, font=face, **ui.menu_options(menu))
            self.groups.append(group)
            group.bind("<<MenuSelect>>", self._highlight)
            entries = values[start:end]
            for label in entries:
                group.add_command(label=label, command=lambda item=label: self._choose(item))
            ui.mark_choices(group, entries, selected)
            menu.add_cascade(label=self.section_headers[start], menu=group)
            marks.append(selected in entries)
            first = end
        # A custom file stays selectable. Import is an action, never a choice.
        for label in values[first:]:
            menu.add_command(label=label, command=lambda item=label: self._choose(item))
            marks.append(label == selected and label != values[-1])
        ui.mark_choices(menu, marks, True)

    def _begin(self):
        if self._state == "disabled" or self.is_open or not self.before_open():
            return False
        self._full_choice.hide()
        self._build_menu()
        self.is_open = True
        return True

    def _open_dropdown_menu(self):
        if not self._begin():
            return
        menu = self._dropdown_menu
        try:
            menu.open(self.winfo_rootx(), self.winfo_rooty() + self.winfo_height())
        finally:
            # Win32/Aqua run a modal menu loop. X11 returns before selection.
            if self.tk.call("tk", "windowingsystem") != "x11" or not menu.winfo_ismapped():
                self.close_menu()

    def _unmapped(self, event):
        if event.widget is self._dropdown_menu:
            self.close_menu()

    def _choose(self, label):
        self.close_menu(cancel=False)
        self._dropdown_callback(label)

    def close_menu(self, *, cancel=True):
        if not self.is_open:
            return
        self.is_open = False
        if self.tk.call("tk", "windowingsystem") == "x11" and self._dropdown_menu.winfo_ismapped():
            self.tk.call("tk::MenuUnpost", self._dropdown_menu)
        if cancel:
            self.on_cancel()
