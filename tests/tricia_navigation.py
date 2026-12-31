"""Verify both packaged Tricia settings panels with real Tk events and no inference."""
import ctypes
from importlib import import_module
from importlib.resources.abc import TraversableResources
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic
import traceback

from packaged_modules import load_shipped
from ui_display import info, scale, u
from keyboard_navigation import controls, cycle, key, settle, visible

build = json.loads(Path("ui-package/build.json").read_text(encoding="utf-8-sig"))
app = build["app"]
name = app.lower()
exe = Path("ui-unpacked",build["executable"]).resolve()


def check(folder, dpi, lang):
    import tkinter as tk
    import customtkinter as ctk
    loader = load_shipped(exe, (name,))
    package = exe.parent / "_internal" / name
    assert (package / "locales" / (lang+".json")).is_file(), package

    class Resources(TraversableResources):
        def files(self):
            return package

    loader.get_resource_reader = lambda module: Resources() if module == name else None
    gui = import_module(name+".gui")
    dialogs = import_module(name+".app_dialogs")
    assert gui.__loader__ is dialogs.__loader__ is loader
    ActionDialog = dialogs.ActionDialog
    if (exe.parent/"assets").is_dir():
        shutil.copytree(exe.parent/"assets", folder/"assets")
    (folder/"settings.json").write_text(json.dumps({"language":lang}),encoding="utf8")
    root = getattr(gui, app+"App")(folder)
    errors = []
    root.report_callback_exception = lambda *e: errors.append("".join(traceback.format_exception(*e)))
    try:
        settle(root,.7)
        prefix = f"{app}-{dpi}-{lang}"
        assert u.GetDpiForWindow(ctypes.c_void_p(root.winfo_id())) == dpi
        assert root.translator.locale == lang and root.tr("dialog.no_input") != "dialog.no_input"
        assert root.focus_displayof() is not None
        first = root.input_file_entry._entry
        def walk(label):
            expected = set()
            for w in controls(root):
                if isinstance(w, (ctk.CTkEntry, ctk.CTkButton, ctk.CTkCheckBox, ctk.CTkOptionMenu)):
                    if w.cget("state") != "disabled":
                        expected.add(getattr(w, "_entry", w))
            path = cycle(root, first, prefix+"-"+label)
            assert len(expected) >= 12 and set(path)==expected, (label,expected-set(path),set(path)-expected)
            return path
        normal = walk("initial")
        assert root.start_button in normal and root.cancel_button not in normal
        assert root.output_entry._entry not in normal
        path = root.input_subfolder_check
        first.focus_set()
        for _ in range(normal.index(path)):
            key(root,"Tab")
        assert root.focus_get() is path
        key(root,"space")
        assert root.output_entry._entry in walk("output")
        path.invoke()
        settle(root,.12)
        assert walk("defaults")==normal
        first = root.start_button
        mapped = []
        def record(event):
            if isinstance(event.widget,ActionDialog):
                mapped.append(str(event.widget))
        root.bind_all("<Map>",record,add="+")
        returned = []
        for index,symbol in enumerate(("Return","KP_Enter","space"),1):
            # CTkButton.focus_set redirects to its label. Traverse to the
            # frame bound to the real keyboard actions instead.
            root.file_entry._entry.focus_set()
            for _ in range(normal.index(first)):
                key(root,"Tab")
            settle(root,.12)
            assert root.focus_get() is first
            closed, elapsed = [], []
            def on_focus(event):
                if closed and not elapsed:
                    elapsed.append(round(1000*(monotonic()-closed[0]),1))
            def dismiss():
                dialogs = [w for w in root.winfo_children() if isinstance(w,ActionDialog)]
                try:
                    dialog, = dialogs
                    assert dialog.winfo_viewable() and root.focus_get().winfo_toplevel() is dialog
                    assert dialog.title()==root.tr("dialog.no_input_title") and dialog.message==root.tr("dialog.no_input"), dialog.message
                    closed.append(monotonic())
                    root.focus_get().event_generate("<KeyPress-Escape>")
                    assert not dialog.winfo_exists()
                finally:
                    for dialog in dialogs:
                        if dialog.winfo_exists():
                            dialog.destroy()
            root.after(450,dismiss)
            binding = tk.Misc.bind(first,"<FocusIn>",on_focus,add="+")
            try:
                key(root,symbol)
                settle(root,.55)
            finally:
                tk.Misc.unbind(first,"<FocusIn>",binding)
            assert len(elapsed)==1, (symbol, closed, elapsed)
            print("FOCUS RETURN MS",prefix,symbol,elapsed[0],flush=True)
            assert not errors, errors
            assert len(mapped)==index and len(closed)==1 and not root.is_running
            print("RETURN TARGET",prefix,symbol,root.focus_get(),first,flush=True)
            returned.append(root.focus_get() is first)
        root.is_running = True
        root._set_processing_controls(True)
        key(root,"Tab")
        settle(root,.12)
        for shift in (False,True):
            key(root,"Tab",shift)
            assert root.focus_get() is root.cancel_button, root.focus_get()
            visible(root.cancel_button)
        assert root.start_button.cget("state")=="disabled"
        key(root,"space")
        assert root.cancel_event.is_set() and root.cancel_button.cget("state")=="disabled"
        root._reset_running_state()
        first = root.input_file_entry._entry
        assert walk("restored")==normal
        assert not errors, errors
        assert all(returned), returned
    finally:
        root.destroy()


if __name__=="__main__":
    assert __debug__ and not os.getenv("GH_TOKEN")
    assert app in ("DepthTricia","SplatTricia") and build["mode"]=="regular"
    if len(sys.argv)==3:
        with TemporaryDirectory() as folder:
            check(Path(folder),int(sys.argv[1]),sys.argv[2])
        print("NAVIGATION OK",*sys.argv[1:],build["exe_sha256"],flush=True)
    else:
        failures = []
        try:
            for dpi in (96,120,144):
                scale(dpi)
                assert info()[:2]==(1920,1080)
                for lang in ("de","en"):
                    result=subprocess.run([sys.executable,"-B",__file__,str(dpi),lang],timeout=70)
                    if result.returncode:
                        failures.append((dpi,lang))
        finally:
            scale(96)
        assert not failures, failures
