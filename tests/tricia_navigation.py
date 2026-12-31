"""Verify both packaged Tricia settings panels with real Tk events and no inference."""
import ctypes
from importlib import import_module
from importlib.resources.abc import TraversableResources
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from time import monotonic
import traceback

from packaged_modules import load_shipped
from ui_display import u
from keyboard_navigation import controls, cycle, key, settle, visible

from navigation_scales import app, exe, run
name = app.lower()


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
        start_button = root.start_button
        visible(start_button)
        layout = dict(client=[root.winfo_width(), root.winfo_height()],
                      button=[start_button.winfo_rootx()-root.winfo_rootx(),
                              start_button.winfo_rooty()-root.winfo_rooty(),
                              start_button.winfo_width(), start_button.winfo_height()])
        if app == "DepthTricia":
            preset = root.preset_menu
            visible(preset)
            layout["preset"] = [preset.winfo_rootx()-root.winfo_rootx(),
                                preset.winfo_rooty()-root.winfo_rooty(),
                                preset.winfo_width(), preset.winfo_height()]
            layout["titles"] = [root.tr("preset.create"),root.tr("preset.edit")]
        Path(prefix+"-layout.json").write_text(json.dumps(layout), encoding="utf8")
        mapped = []
        def record(event):
            if isinstance(event.widget,ActionDialog):
                mapped.append(str(event.widget))
        root.bind_all("<Map>",record,add="+")
        returned = []
        for index,symbol in enumerate(("Return","KP_Enter","space"),1):
            # CTkButton.focus_set redirects to its label. Traverse to the
            # frame bound to the real keyboard actions instead.
            normal[0].focus_set()
            for _ in range(normal.index(start_button)):
                key(root,"Tab")
            settle(root,.12)
            assert root.focus_get() is start_button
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
            binding = tk.Misc.bind(start_button,"<FocusIn>",on_focus,add="+")
            try:
                key(root,symbol)
                settle(root,.55)
            finally:
                tk.Misc.unbind(start_button,"<FocusIn>",binding)
            assert len(elapsed)==1, (symbol, closed, elapsed)
            print("FOCUS RETURN MS",prefix,symbol,elapsed[0],flush=True)
            assert not errors, errors
            assert len(mapped)==index and len(closed)==1 and not root.is_running
            print("RETURN TARGET",prefix,symbol,root.focus_get(),start_button,flush=True)
            returned.append(root.focus_get() is start_button)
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
        assert walk("restored")==normal
        assert not errors, errors
        assert all(returned), returned
        # Exercise optional settings without applying a draft. Invoke the actual
        # menu entry or focused button, never a direct dialog constructor.
        if app == "DepthTricia":
            target = root.preset_menu
            labels = ("preset.create", "preset.edit")
            before = root.current_profile()
        else:
            target = root.wiggle_button
            labels = ("wiggle.title",)
            original = root.save_wiggle.get()
            if not original:
                root.save_wiggle_check.invoke()
            before = root.wiggle_options
        settle(root,.2)
        route = walk("editor-access")
        assert target in route
        for label in labels:
            for iteration in range(2):
                tk.Misc.focus_set(first)
                settle(root,.08)
                for _ in range(route.index(target)):
                    key(root,"Tab")
                assert root.focus_get() is target
                visible(target)
                if app == "DepthTricia":
                    index = list(target.cget("values")).index(root.tr(label))
                    tk.Menu.invoke(target._dropdown_menu, index)
                else:
                    key(root,"Return")
                settle(root,.45)
                assert not errors, errors
                dialog, = [child for child in root.winfo_children()
                           if isinstance(child,tk.Toplevel) and child.winfo_viewable()]
                owner = root.focus_get()
                print("EDITOR OPEN",prefix,label,iteration,dialog.title(),owner,flush=True)
                assert dialog.title()==root.tr(label)
                assert owner is not None and owner.winfo_toplevel() is dialog
                if app == "SplatTricia":
                    assert dialog.grab_current() is dialog
                if app == "DepthTricia" and label == "preset.create" and not iteration:
                    from control_states import check_states
                    entries = [w for w in controls(dialog) if isinstance(w, ctk.CTkEntry)]
                    assert len(entries) == 3
                    for i, field in enumerate(entries + [dialog.res_menu]):
                        check_states(field, field._entry, f"{prefix}-preset{i}", 0)
                start = monotonic()
                owner.event_generate("<KeyPress-Escape>")
                while dialog.winfo_exists() or root.focus_get() is not target:
                    root.update()
                    assert monotonic()-start < 1, (label,dialog.winfo_exists(),root.focus_get(),target)
                elapsed = round(1000*(monotonic()-start),1)
                settle(root,.22)
                assert root.focus_get() is target and not root.grab_current()
                assert not any(isinstance(w,tk.Toplevel) and w.winfo_viewable()
                               for w in root.winfo_children())
                assert not errors, errors
                assert before == (root.current_profile() if app=="DepthTricia" else root.wiggle_options)
                print("EDITOR ESCAPE MS",prefix,label,iteration,elapsed,flush=True)
        if app=="SplatTricia" and not original:
            root.save_wiggle_check.invoke()
            settle(root,.12)
            assert target.cget("state")=="disabled" and not root.save_wiggle.get()
    finally:
        root.destroy()


def test_panel(dpi, lang):
    with TemporaryDirectory() as folder:
        check(Path(folder),dpi,lang)


if __name__=="__main__":
    assert app in ("DepthTricia","SplatTricia")
    run(test_panel)
