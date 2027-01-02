"""Content-sized input guide with intact groups and a small-screen fallback."""
from __future__ import annotations

from . import ui_standard as ui
import re
import tkinter as tk

import customtkinter as ctk
from .app_window import AppWindow

from .controls_help import HELP_TEXT_DE, HELP_TEXT_EN
from .hover_menu import ModalScrollableFrame, work_area
from .theme import (
    APP_BG, PANEL_BG, PANEL_RADIUS, SECONDARY_BG, BORDER, GOLD_LIGHT, TEXT_PRIMARY,
    restore_dark_titlebar,
)


def help_groups(language):
    source = HELP_TEXT_EN if language == 'en' else HELP_TEXT_DE
    groups = []
    for block in source.split('\n\n'):
        lines = [line for line in block.splitlines() if line.strip()]
        rows = []
        for line in lines[1:]:
            parts = re.split(r'\s{2,}', line.strip(), maxsplit=1)
            key, action = parts if len(parts) == 2 else (parts[0], '')
            rows.append((key, action))
        groups.append((lines[0], rows))
    return groups


def column_groups(groups, columns):
    if columns == 3:
        return [[groups[i] for i in indices] for indices in ((0, 1), (2, 5), (3, 4))]
    if columns == 1:
        return [groups]
    result, heights = [[], []], [0, 0]
    for group in groups:
        index = 0 if heights[0] <= heights[1] else 1
        result[index].append(group)
        heights[index] += len(group[1])+2
    return result


def _fit_native_frame(dialog, area):
    """Check the final Windows frame while this guide is still transparent."""
    import ctypes as ct
    from ctypes import wintypes as wt
    user = ct.WinDLL('user32', use_last_error=True)
    user.GetAncestor.restype = wt.HWND
    hwnd = user.GetAncestor(wt.HWND(dialog.winfo_id()), 2)  # GA_ROOT
    rect = wt.RECT()
    if not hwnd or not user.GetWindowRect(wt.HWND(hwnd), ct.byref(rect)):
        raise ct.WinError(ct.get_last_error())
    left, top, right, bottom = area
    x = max(left, min(rect.left, right - (rect.right - rect.left)))
    y = max(top, min(rect.top, bottom - (rect.bottom - rect.top)))
    if (x, y) != (rect.left, rect.top):
        # Keep the measured client size, focus and stacking order.
        if not user.SetWindowPos(wt.HWND(hwnd), None, x, y, 0, 0, 0x0015):
            raise ct.WinError(ct.get_last_error())
        dialog.update_idletasks()


class ControlsGuide(AppWindow):
    # The shared titlebar handler can apply the dark frame without CTk's delayed
    # withdraw/deiconify cycle. Keep CTk's per-monitor scaling for the contents.
    def __init__(self, app):
        super().__init__(app)
        self.withdraw()
        self.attributes('-alpha', 0)
        self.app = app
        self.title(app._t('help_title'))
        self.configure(fg_color=APP_BG)
        self.transient(app)
        self.protocol('WM_DELETE_WINDOW', app._close_shortcuts_help)
        self.bind('<Escape>', lambda e: app._close_shortcuts_help())
        self.scale = app.preview_label._get_widget_scaling()
        self.groups = help_groups(app.settings.language)
        self.panels, self.actions, self._layout_key = [], [], None
        self._resize_job = None
        outer = ctk.CTkFrame(self, fg_color=PANEL_BG, corner_radius=PANEL_RADIUS)
        outer.pack(fill='both', expand=True, padx=ui.INSET, pady=ui.INSET)
        ctk.CTkLabel(outer, text=app._t('help_heading'), text_color=GOLD_LIGHT,
            font=app._font(22, 'bold'), anchor='w').pack(fill='x', padx=ui.INSET, pady=(ui.INSET, ui.GAP_CONTROL))
        self.content = ModalScrollableFrame(outer, fg_color='transparent', corner_radius=0)
        self.content.pack(fill='both', expand=True, padx=ui.INSET, pady=(0, ui.GAP_SECTION))
        l, t, r, b = work_area(app)
        available = (r-l-48)/self.scale
        columns = 3 if available >= 1250 else 2 if available >= 820 else 1
        width = min(r-l-48, round((1360 if columns == 3 else 1100 if columns == 2 else 650)*self.scale))
        self._arrange(width, force=True)
        self.update_idletasks()
        content_height = self.content.winfo_reqheight()
        chrome_height = self.winfo_reqheight() - self.content._parent_frame.winfo_reqheight()
        # Tk geometry takes client dimensions but the origin is the outer frame.
        # Reserve the DPI-scaled caption and borders before the first map.
        frame_h = 0
        if self.tk.call("tk", "windowingsystem") == "win32":
            import ctypes
            user = ctypes.windll.user32
            dpi = round(96 * self.scale)
            def metric(index):
                try:
                    return user.GetSystemMetricsForDpi(index, dpi)
                except AttributeError:
                    return user.GetSystemMetrics(index)
            frame_h = 2 * (metric(33) + metric(92)) + metric(4)
        # Include the complete heading, outer margins and canvas clearance.
        # Compact themes can report a smaller frame before the first map.
        overhead = max(round(100 * self.scale), chrome_height + round(ui.GAP_CONTROL * self.scale))
        height = min(b-t-max(70, frame_h + 16), max(round(540*self.scale), content_height + overhead))
        scrollbar = self.content._scrollbar
        if content_height <= height-chrome_height+2:
            scrollbar.grid_remove()
        self.initial_columns = columns
        self.initial_content_height = content_height
        self.initial_window_size = (width, height)
        self._window_size = self.initial_window_size
        tk.Toplevel.geometry(self, f'{width}x{height}')
        ui.place_dialog(self, 'help', (width, height))
        self.minsize(min(520, self._reverse_window_scaling(width)),
                     min(360, self._reverse_window_scaling(height)))
        if app.state() != 'withdrawn':
            # Let Tk lay out the native frame and canvas before the first
            # opaque paint. No timer should alter the opening geometry later.
            self.deiconify()
            self.update_idletasks()
            restore_dark_titlebar(self)
            if self.tk.call("tk", "windowingsystem") == "win32":
                # Tk's logical frame allowance can differ from the actual
                # per-monitor caption after CTk has applied its scale.
                _fit_native_frame(self, work_area(app))
            self.lift()
            self.focus_set()
            if self.tk.call("tk", "windowingsystem") == "win32":
                # Configure events set the scrollable canvas width on Windows.
                # Process these while the guide is still transparent.
                self.update()
            self._settle_layout()
            self._window_size = self.winfo_width(), self.winfo_height()
            if self.tk.call("tk", "windowingsystem") == "win32":
                self.update()
                self.update_idletasks()
            self.attributes('-alpha', 1)
        self.bind('<Configure>', self._resized, add='+')

    def _arrange(self, width, *, force=False):
        logical = width/self.scale
        columns = 3 if logical >= 1250 else 2 if logical >= 820 else 1
        # The canvas width already accounts for both insets and the actual
        # scrollbar width. Before mapping only the target size is available.
        usable = logical - 4 * ui.INSET if force else self.content._parent_canvas.winfo_width() / self.scale
        column_width = max(200, (usable - (columns - 1) * ui.GAP_CONTROL) / columns)
        signature = (columns, int(column_width))
        if signature == self._layout_key and not force:
            return
        if self._layout_key is None or self._layout_key[0] != columns or force:
            for panel in self.panels:
                panel.destroy()
            self.panels, self.actions, self.rows, self.headings = [], [], [], []
            for index, groups in enumerate(column_groups(self.groups, columns)):
                panel = ctk.CTkFrame(self.content, fg_color=SECONDARY_BG, corner_radius=PANEL_RADIUS)
                panel.grid(row=0, column=index, sticky='nsew',
                           padx=(ui.HALF_CONTROL if index else 0, ui.HALF_CONTROL if index + 1 < columns else 0))
                panel.grid_columnconfigure(1, weight=1)
                self.panels.append(panel)
                row = 0
                for title, entries in groups:
                    if row > 0:
                        ctk.CTkFrame(panel, height=1, fg_color=BORDER, corner_radius=0).grid(
                            row=row, column=0, columnspan=2, sticky='ew', padx=ui.INSET,
                            pady=(ui.GAP_CONTROL, ui.GAP_CONTROL - 1))
                        row += 1
                    heading = ctk.CTkLabel(panel, text=title, text_color=TEXT_PRIMARY,
                        font=self.app._font(13, 'bold'), justify='left', anchor='w')
                    heading.grid(row=row, column=0, columnspan=2, sticky='ew', padx=ui.INSET,
                                 pady=(ui.HALF_CONTROL if not row else 0, ui.GAP_LABEL))
                    self.headings.append(heading)
                    row += 1
                    for key, action in entries:
                        # Keep 28 + 2 logical pixels for one line. Wrapped text can grow freely.
                        shortcut = ctk.CTkLabel(panel, text=key, height=28, text_color=GOLD_LIGHT,
                            font=self.app._font(13, 'bold'), anchor='e', justify='right')
                        shortcut.grid(row=row, column=0, sticky='ne', padx=(ui.INSET, ui.GAP_CONTROL), pady=1)
                        label = ctk.CTkLabel(panel, text=action, height=28, text_color=TEXT_PRIMARY,
                            font=self.app._font(13), anchor='w', justify='left')
                        label.grid(row=row, column=1, sticky='nw', padx=(ui.GAP_CONTROL, ui.INSET), pady=1)
                        panel.grid_rowconfigure(row, minsize=round(30 * self.scale))
                        self.rows.append((shortcut, label))
                        self.actions.append(label)
                        row += 1
            for i in range(3):
                self.content.grid_columnconfigure(i, weight=int(i < columns),
                                                  uniform='guide' if i < columns else '')
        for heading in self.headings:
            heading.configure(wraplength=column_width - 2 * ui.INSET)
        available = int(column_width - 2 * (ui.INSET + ui.GAP_CONTROL))
        for panel in self.panels:
            rows = [(key, action) for key, action in self.rows if key.master is panel]
            natural = max(int(self.tk.call('font', 'measure', key._label.cget('font'), key.cget('text')))
                          for key, _ in rows)
            keys = min(int(natural / self.scale) + 2, int(available * .44))
            for key, action in rows:
                key.configure(wraplength=keys)
                action.configure(wraplength=available - keys)
        self._layout_key = signature

    def _resized(self, event):
        if event.widget is not self or (event.width, event.height) == self._window_size:
            return
        self._window_size = (event.width, event.height)
        if self._resize_job is not None:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after_idle(self._resize)

    def _resize(self):
        self._resize_job = None
        self._settle_layout()

    def _settle_layout(self):
        # Measure the wide layout first, even if a previous narrow layout
        # wrapped enough lines to require scrolling. Never hide a needed bar.
        canvas = self.content._parent_canvas
        bar = self.content._scrollbar
        self.update_idletasks()
        if not self.winfo_exists():
            return
        width = self.winfo_width()
        was_visible = bool(bar.winfo_manager())
        if was_visible:
            bar.grid_remove()
            self.update_idletasks()
        self._arrange(width)
        self.update_idletasks()
        if self.content.winfo_reqheight() > canvas.winfo_height():
            bar.grid()
            self.update_idletasks()
            self._arrange(width)
            self.update_idletasks()
        else:
            canvas.yview_moveto(0)

    def destroy(self):
        if getattr(self, '_resize_job', None) is not None:
            self.after_cancel(self._resize_job)
        super().destroy()
