"""Test the keyboard targets exposed by the three packaged sidebar applications."""
import ctypes
from importlib import import_module
import json
import sys
from time import monotonic
import traceback

from packaged_modules import load_shipped
from ui_display import u
from keyboard_navigation import controls, cycle, key, settle, visible

from navigation_scales import app, exe, run
name = app.lower()


def check(dpi, lang):
    import tkinter as tk
    import customtkinter as ctk
    bundle = exe.parent / "_internal"
    assert (bundle / "assets" / (name+".ico")).is_file()
    sys._MEIPASS = str(bundle)
    sys.frozen = True
    sys.executable = str(exe)
    loader = load_shipped(exe, (name,))
    gui = import_module(name+".gui")
    assert gui.__loader__ is loader
    (exe.parent/"settings.json").write_text(json.dumps({"language":lang,"schema_version":2}),encoding="utf8")
    root = getattr(gui, app+"App")()
    errors = []
    root.report_callback_exception = lambda *e: errors.append("".join(traceback.format_exception(*e)))
    try:
        settle(root,.8)
        prefix = f"{app}-{dpi}-{lang}"
        assert u.GetDpiForWindow(ctypes.c_void_p(root.winfo_id())) == dpi
        if app=="StereoFine":
            assert root.settings.language == lang
            help_button = root.help_footer_label
            title = root._t("help_title")
        else:
            assert root.language == lang
            help_button = root.shortcuts_button
            title = (root.tr if app=="Freeda" else root.t)("Tastenkürzel")
        assert root.focus_displayof() is not None
        def walk(label):
            expected = set()
            for w in controls(root):
                if isinstance(w, (ctk.CTkEntry, ctk.CTkComboBox, ctk.CTkButton, ctk.CTkCheckBox, ctk.CTkOptionMenu)):
                    if w.cget("state") != "disabled":
                        expected.add(getattr(w, "_entry", w))
            path = cycle(root, root.language_menu, prefix+"-"+label)
            assert len(expected)>=3 and set(path)==expected, (label,expected-set(path),set(path)-expected)
            return path
        normal = walk("initial")
        assert help_button in normal
        # Tk maps the transparent geometry pass and the visible frame of
        # the same window. Count dialog instances, retaining their identity.
        mapped = set()
        def record(event):
            if isinstance(event.widget,tk.Toplevel) and event.widget.title()==title:
                mapped.add(event.widget)
        root.bind_all("<Map>",record,add="+")
        for index,symbol in enumerate(("Return","KP_Enter","space","F1"),1):
            tk.Misc.focus_set(root.language_menu)
            settle(root,.1)
            for _ in range(normal.index(help_button)):
                key(root,"Tab")
            assert root.focus_get() is help_button
            visible(help_button)
            key(root,symbol)
            settle(root,.55)
            assert not errors, errors
            dialog = root._shortcut_help_window if app=="StereoFine" else root.controls_guide
            assert dialog and dialog.winfo_viewable() and dialog.title()==title
            assert root.focus_get().winfo_toplevel() is dialog
            assert dialog in mapped and len(mapped)==index, (symbol,mapped)
            elapsed = []
            def on_focus(event):
                elapsed.append(round(1000*(monotonic()-start),1))
            binding = tk.Misc.bind(help_button,"<FocusIn>",on_focus,add="+")
            start = monotonic()
            try:
                key(root,"Escape")
                settle(root,.35)
            finally:
                tk.Misc.unbind(help_button,"<FocusIn>",binding)
            print("FOCUS RETURN MS",prefix,symbol,elapsed,root.focus_get(),help_button,flush=True)
            assert not dialog.winfo_exists()
            assert len(elapsed)==1 and root.focus_get() is help_button
        assert walk("restored")==normal
        assert not errors, errors
    finally:
        root.destroy()


if __name__=="__main__":
    assert app in ("StereoFine","Freeda","AnaChroma")
    run(check)
