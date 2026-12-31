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
        # The lower panel corners are below the initial viewport at 150%.
        # Measure the actual desktop at both ends, with the footer fixed.
        from PIL import ImageGrab
        from control_states import check_states
        # The new EXE opens at its initial scroll position. A full Tab cycle
        # may have scrolled even if its last target is the first entry.
        photos = root.photos_button
        def photos_bounds():
            visible(photos)
            return [photos.winfo_rootx()-root.winfo_rootx(),
                    photos.winfo_rooty()-root.winfo_rooty(),
                    photos.winfo_width(), photos.winfo_height()]
        u.SetCursorPos(3,3)
        settle(root,.15)
        opening = photos_bounds()
        px,py,pw,ph = opening
        px += root.winfo_rootx()
        py += root.winfo_rooty()
        ImageGrab.grab(bbox=(px,py,px+pw,py+ph)).save(prefix+"-photos.png")
        panels = sorted(root.main_area.grid_slaves(row=0),key=lambda item:item.winfo_rootx())
        assert len(panels)==3 and all(panel.cget("corner_radius")==0 for panel in panels)
        view = root.main_canvas
        def footer():
            w = root.start_button
            return w.winfo_rootx(),w.winfo_rooty(),w.winfo_width(),w.winfo_height()
        fixed = footer()
        before_scroll = view.yview()[0]
        u.SetCursorPos(3,3)
        for lower in (False,True):
            view.yview_moveto(int(lower))
            settle(root,.25)
            assert footer()==fixed
            screen = ImageGrab.grab().convert("RGB")
            measures = []
            for panel in panels:
                x,y = panel.winfo_rootx(),panel.winfo_rooty()
                w,h = panel.winfo_width(),panel.winfo_height()
                assert w>150 and h>150
                for right in (False,True):
                    xx,dx = (x+w-1,-1) if right else (x,1)
                    yy,dy = (y+h-1,-1) if lower else (y,1)
                    assert view.winfo_rooty() <= yy < view.winfo_rooty()+view.winfo_height()
                    # CTk draws an even-sized rectangle, leaving a background
                    # pixel on the trailing edge of an odd-sized allocation.
                    pad_x, pad_y = (w % 2 if right else 0), (h % 2 if lower else 0)
                    for j in range(7+pad_y):
                        for i in range(7+pad_x):
                            if i < pad_x or j < pad_y:
                                assert screen.getpixel((xx+i*dx,yy+j*dy)) == (17,17,17), (prefix,w,h,i,j)
                    xx += pad_x*dx
                    yy += pad_y*dy
                    colors = [screen.getpixel((xx+i*dx,yy+j*dy)) for j in range(7) for i in range(7)]
                    thickness = next((m for m in (1,2) if colors==[
                        (51,51,51) if min(i,j)<m else (32,32,32) for j in range(7) for i in range(7)]),None)
                    assert thickness == (2 if dpi==144 else 1), (prefix,x,y,w,h,right,lower,colors)
                    measures.append(thickness)
            print("PANEL EDGES",prefix,"bottom" if lower else "top",measures,flush=True)
        view.yview_moveto(before_scroll)
        settle(root,.15)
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
        view.yview_moveto(0)
        settle(root,.25)
        for index, field in enumerate((root.input_file_entry,root.input_folder_entry,root.output_entry)):
            check_states(field, field._entry, f"{prefix}-path{index}", 0)
        path.invoke()
        settle(root,.12)
        assert walk("defaults")==normal
        start_button = root.start_button
        visible(start_button)
        layout = dict(client=[root.winfo_width(), root.winfo_height()],
                      button=[start_button.winfo_rootx()-root.winfo_rootx(),
                              start_button.winfo_rooty()-root.winfo_rooty(),
                              start_button.winfo_width(), start_button.winfo_height()])
        assert photos in normal
        print("PHOTOS LAYOUT",prefix,"initial",opening,"after Tab",photos_bounds(),flush=True)
        layout["photos"] = opening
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
        # Output options now own the Wiggle editor. Return to the invoking
        # button at both levels without applying a draft.
        before = (root.photos, root.save_cross.get(), getattr(root, "wiggle_options", None))
        tk.Misc.focus_set(photos)
        settle(root,.1)
        key(root,"Return")
        settle(root,.42)
        options = root.grab_current()
        assert isinstance(options, gui.PhotoDialog) and options.winfo_viewable()
        assert root.focus_get() is options.sbs, (prefix, root.focus_get())
        assert options.sbs._focused and options.sbs._canvas.find_withtag("standard04")
        assert "Standard04Keys" in options.sbs.bindtags()
        print("OUTPUT FOCUS", prefix, "SBS", flush=True)
        if app == "SplatTricia":
            target = options.wiggle_button
            original = options.flags["wiggle"].get()
            if not original:
                options.wiggle_box.invoke()
            settle(root,.15)
            path = cycle(options, options.sbs, prefix+"-editor-access")
            assert target in path
            for iteration in range(2):
                tk.Misc.focus_set(options.sbs)
                settle(root,.08)
                for _ in range(path.index(target)):
                    key(root,"Tab")
                assert root.focus_get() is target
                visible(target)
                key(root,"Return")
                settle(root,.45)
                child = root.grab_current()
                assert isinstance(child,gui.WiggleDialog) and child.master is options
                assert child.title() == root.tr("wiggle.title")
                assert root.focus_get().winfo_toplevel() is child
                if not iteration:
                    if child.options.format != "mp4":
                        child.format_menu.set(child.formats["mp4"])
                        child._format_changed(child.formats["mp4"])
                        settle(root,.12)
                    for index, field in enumerate((child.duration,child.cycles)):
                        check_states(field, field._entry, f"{prefix}-wiggle{index}", 0)
                start = monotonic()
                root.focus_get().event_generate("<KeyPress-Escape>")
                while child.winfo_exists() or root.focus_get() is not target or root.grab_current() is not options:
                    root.update()
                    assert monotonic()-start < 1, (prefix,root.focus_get(),root.grab_current())
                print("EDITOR ESCAPE MS",prefix,"wiggle.title",iteration,round(1000*(monotonic()-start),1),flush=True)
                assert options.wiggle == before[2] and not errors, errors
            if not original:
                options.wiggle_box.invoke()
                assert target.cget("state")=="disabled" and not options.flags["wiggle"].get()
        tk.Misc.focus_set(options.sbs)
        settle(root,.08)
        key(root,"Escape")
        settle(root,.35)
        assert not options.winfo_exists() and root.grab_current() is None
        assert root.focus_get() is photos and not errors, (prefix,root.focus_get(),errors)
        assert before == (root.photos, root.save_cross.get(), getattr(root,"wiggle_options",None))
        print("OUTPUT RETURN", prefix, flush=True)
        if app == "SplatTricia":
            return
        target = root.preset_menu
        labels = ("preset.create", "preset.edit")
        before = root.current_profile()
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
                if label == "preset.create" and not iteration:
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
                assert before == root.current_profile()
                print("EDITOR ESCAPE MS",prefix,label,iteration,elapsed,flush=True)
    finally:
        root.destroy()


def test_panel(dpi, lang):
    with TemporaryDirectory() as folder:
        check(Path(folder),dpi,lang)


if __name__=="__main__":
    assert app in ("DepthTricia","SplatTricia")
    run(test_panel)
