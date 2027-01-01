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


def measure_inputs(root, gui, prefix, mode):
    """Visit editable fields without committing settings or writing a preset."""
    import customtkinter as ctk
    from control_states import check_states
    def measure(top, label):
        settle(root, .3)
        entries = [w for w in controls(top) if isinstance(w, ctk.CTkEntry)
                   and w.cget("state") == "normal"]
        assert entries, (prefix, label)
        for i, field in enumerate(entries):
            gui.ui_widgets.reveal(field)
            settle(root, .1)
            check_states(field, field._entry, f"{prefix}-{label}{i}", 0)
        return entries

    if mode == "custom":
        assert root.pixel_entry in measure(root, mode)
        original = root.selected_method()
        root.editor = gui.PresetEditor(root, next(m for m in gui.BUILTINS if m.editable))
        root._state()
        editor = root.editor
        try:
            editor.correct.set(True)
            editor._changed()
            assert len(measure(editor, "preset")) == 2 + 18 + 3
        finally:
            editor.cancel()
            settle(root, .25)
        assert root.editor is None and root.selected_method() == original
        return

    if mode == "Web":
        size, aspect = root.size_var.get(), root.aspect_var.get()
        try:
            root.size_var.set("Benutzerdefiniert")
            root._size_changed(root.size_var.get())
            root.aspect_var.set("Benutzerdefiniert")
            root._aspect_changed(root.aspect_var.get(), clear=False)
            fields = measure(root, "web")
            assert root.custom_width in fields and root.custom_aspect_entry in fields
        finally:
            root.size_var.set(size)
            root._size_changed(size)
            root.aspect_var.set(aspect)
            root._aspect_changed(aspect, clear=False)
    else:
        paper = root.print_format_var.get()
        caption, unit = root.caption_mode_var.get(), root.logo_unit_var.get()
        margin, layout = root.margin_mode_var.get(), root.layout_var.get()
        caption_unit, palette = root.caption_unit_var.get(), root.color_preset_var.get()
        expand = not root.print_precision.winfo_manager()
        try:
            if expand:
                root._toggle_print_precision()
            root.print_format_var.set("Benutzerdefiniert")
            root._print_format_changed(root.print_format_var.get())
            root.caption_unit_var.set("Punkt (pt)")
            root.margin_mode_var.set("Exakte Ränder in mm")
            root.layout_var.set("Parallelblick + Kreuzblick")
            root.color_preset_var.set(next(k for k, v in gui.COLOR_PRESETS.items() if v is None))
            root._color_preset_changed(root.color_preset_var.get())
            root._refresh_layout_controls()
            fields = measure(root, "print")
            assert len(fields) >= 15, len(fields)
            assert all(w in fields for w in (root.bleed_entry, root.dpi_entry, root.caption_points_entry))
            root.caption_mode_var.set("Logo")
            root.logo_unit_var.set("Millimeter (mm)")
            root._refresh_layout_controls()
            settle(root, .25)
            gui.ui_widgets.reveal(root.logo_mm_entry)
            settle(root, .1)
            check_states(root.logo_mm_entry, root.logo_mm_entry._entry, prefix+"-logo", 0)
            variables = (root.margin_mode_var, root.layout_var, root.caption_unit_var,
                         root.color_preset_var, root.caption_mode_var, root.logo_unit_var,
                         root.print_format_var)
            expanded = [v.get() for v in variables]
        finally:
            # The collapsed margin and size settings are above the logo section.
            # Reach them through the sidebar before hiding the expanded rows.
            gui.ui_widgets.reveal(root.precision_button)
            settle(root, .15)
            visible(root.precision_button)
            root.margin_mode_var.set(margin)
            root.layout_var.set(layout)
            root.caption_unit_var.set(caption_unit)
            root.color_preset_var.set(palette)
            root._color_preset_changed(palette)
            root.caption_mode_var.set(caption)
            root.logo_unit_var.set(unit)
            root._refresh_layout_controls()
            root.print_format_var.set(paper)
            root._print_format_changed(paper)
            if expand:
                root._toggle_print_precision()
        settle(root, .25)
        assert root.sidebar.winfo_viewable()
        # Also exercise switching a full preset in one operation with the
        # viewport still at the very bottom. Do not scroll back to recover.
        initial = [v.get() for v in variables]
        def apply_settings(values):
            for var, value in zip(variables, values):
                var.set(value)
            root._refresh_preset_controls()
            if expand:
                root._toggle_print_precision()
            settle(root, .25)

        apply_settings(expanded)
        scroll = root.sidebar._parent_canvas
        scroll.yview_moveto(1)
        settle(root, .12)
        offset = scroll.canvasy(0)
        apply_settings(initial)
        height = scroll.bbox("all")[3]
        print("PRINT COLLAPSE", prefix, offset, height, scroll.canvasy(0), flush=True)
        assert scroll.canvasy(0) < height and root.sidebar.winfo_viewable()
    settle(root, .25)
    canvas = root.sidebar._parent_canvas
    print("SIDEBAR RESTORED", prefix, mode, root.sidebar.winfo_viewable(), canvas.yview(),
          canvas.bbox("all"), canvas.winfo_height(), root.sidebar.winfo_geometry(), flush=True)
    assert root.sidebar.winfo_viewable() and canvas.winfo_viewable()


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
        def walk(label, first=None):
            # Traversing the controls must not change the selected picture,
            # grid, export edge or slider values, even for a full round trip.
            watched = (root.preview_mode, root.grid_mode) if app == "StereoFine" else (
                (root.edge_var,) if app == "AnaChroma" else ())
            sliders = [w for w in controls(root) if isinstance(w, ctk.CTkSlider)]
            def values():
                return tuple(v.get() for v in (*watched, *sliders))
            initial = values()
            changes = []
            def changed(*_):
                current = values()
                if current != initial:
                    changes.append(current)
            traces = [(var, var.trace_add("write", changed)) for var in watched]
            expected = set()
            for w in controls(root):
                if isinstance(w, (ctk.CTkEntry, ctk.CTkComboBox, ctk.CTkButton, ctk.CTkCheckBox, ctk.CTkOptionMenu)):
                    if w.cget("state") != "disabled":
                        expected.add(getattr(w, "_entry", w))
            first = first or root.language_menu
            if len(expected)==1:
                tk.Misc.focus_set(first)
                settle(root,.12)
                for shift in (False,True):
                    key(root,"Tab",shift)
                    assert root.focus_get() is first
                    visible(first)
                path = [first]
                print("TAB SINGLE",prefix,label,first,flush=True)
            else:
                path = cycle(root, first, prefix+"-"+label)
            radios = [w for w in controls(root) if isinstance(w,ctk.CTkRadioButton)
                      and w.cget("state")!="disabled"]
            if app == "StereoFine":
                assert len(sliders) == 2, (prefix, label, sliders)
                for var in watched:
                    group = [w for w in radios if w.cget("variable") is var]
                    stops = [w for w in group if w in path]
                    if label == "locked":
                        assert not group, (prefix, label, group)
                    else:
                        assert len(group) == 3 and len(stops) == 1, (prefix, label, group, stops)
                        assert stops[0].cget("value") == var.get(), (prefix, label, var.get())
            expected.update(w for w in radios if w.cget("variable").get() == w.cget("value"))
            print("RADIO FOCUS",prefix,label,[(str(w),w in path) for w in radios],flush=True)
            assert expected and set(path)==expected, (label,expected-set(path),set(path)-expected)
            for var, token in traces:
                var.trace_remove("write", token)
            assert not changes and values() == initial, (prefix, label, initial, changes, values())
            print("TAB VALUES", prefix, label, len(watched), len(sliders), flush=True)
            return path
        normal = walk("initial")
        assert len(normal)>=3 and help_button in normal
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
            if app == "StereoFine":
                outer, = [w for w in dialog.winfo_children() if isinstance(w, ctk.CTkFrame)]
                assert outer.cget("corner_radius") == 0
                assert dialog.panels and all(panel.cget("corner_radius") == 0 for panel in dialog.panels)
                print("GUIDE EDGES", prefix, symbol, len(dialog.panels), flush=True)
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
        # Load a disposable pair to expose additional controls and choices.
        from PIL import Image
        from unittest.mock import patch
        source = exe.parent/"SBS_Test.png"
        Image.new("RGB",(640,200),"#4c6982").save(source)
        if app=="StereoFine":
            session = import_module("stereofine.session")
            pair = session.source_from_selected_stereo_file(source)
            root.sources = [pair]
            root.source_index = 0
            root.current = session.browse_source(pair)
            root._sync_vars_from_current()
            root._refresh_control_states()
            root._refresh_preview()
        elif app=="Freeda":
            with patch.object(gui.filedialog,"askopenfilenames",return_value=[str(source)]):
                root.choose_files()
        else:
            root.preview_image = None
            root.load_input(source)
        settle(root,.4)
        if app!="StereoFine":
            deadline = monotonic()+12
            while (root.preview_photo is None if app=="Freeda" else
                   root.scanning or root.inputs is None or root.preview_image is None):
                assert monotonic()<deadline, errors
                settle(root)
        if app=="AnaChroma":
            root.size_var.set("Benutzerdefiniert")
            root._size_changed()
            settle(root,.15)
            assert root.pixel_entry._entry in walk("custom")
            measure_inputs(root, gui, prefix, "custom")
        if app=="Freeda":
            for mode in ("Web","Print"):
                root.mode_var.set(mode)
                root._mode_changed(mode)
                settle(root,.3)
                walked = walk(mode)
                measure_inputs(root, gui, prefix, mode)
                if mode == 'Web':
                    web_path = walked
        if app == "StereoFine":
            folder = import_module("stereofine.folder_dialog")
            assert folder.__loader__ is loader
            before = source.read_bytes()
            editor = folder.FolderSettingsDialog(root, [pair])
            settle(root, .35)
            assert editor.winfo_viewable() and not editor.running
            from control_states import check_states
            assert len(editor.checkboxes) == 4
            for index, box in enumerate(editor.checkboxes):
                check_states(box, box, f"{prefix}-folder{index}", 2, neutral=editor.cancel_button)
            for box in editor.checkboxes:
                assert box.master.cget("corner_radius") == 0 and box.cget("corner_radius") == 2
                assert box._canvas.winfo_width() == box._canvas.winfo_height() == round(dpi/4)
            assert editor.apply_button.instate(["disabled"])
            for box in editor.checkboxes:
                initial = box.winfo_geometry()
                tk.Misc.focus_set(box)
                settle(root, .05)
                assert root.focus_get() is box
                for expected in (True, False):
                    key(root, "space")
                    settle(root, .05)
                    assert bool(box.get()) == expected and box.winfo_geometry() == initial
                    assert editor.apply_button.instate(["disabled"]) != expected
                    assert not editor.running
            key(root, "Escape")
            settle(root, .3)
            assert not editor.winfo_exists() and source.read_bytes() == before
            print("FOLDER EDGES", prefix, "four boxes, Escape, input unchanged", flush=True)
            suffix = root.sbs_suffix_menu
            enabled = root.use_custom_sbs_suffix.get()
            try:
                root.use_custom_sbs_suffix.set(True)
                root._refresh_control_states()
                gui.ui_widgets.reveal(suffix)
                settle(root, .2)
                check_states(suffix, suffix._entry, prefix+"-suffix", 0)
            finally:
                root.use_custom_sbs_suffix.set(enabled)
                root._refresh_control_states()
                settle(root, .12)
        loaded = walk("loaded")
        if app == "Freeda":
            assert loaded == walked, (prefix, len(loaded), len(walked))
        if __import__("os").environ.get("VISIBLE_OPTIONS") == "true":
            from visible_choices import verify_choices
            verify_choices(root,loaded,prefix+"-loaded")
        # A scroll command changes yview before Tk repaints the child window.
        # Deliver Tab in that interval, as when wheel and key events queue up.
        canvas = root.sidebar._parent_canvas
        def rapid_scroll(label, path):
            first, last = canvas.yview()
            if last - first >= 1:
                print("NO OVERFLOW",prefix,label,flush=True)
                return
            clipped = []
            checked = 0
            for shift in (False,True):
                tk.Misc.focus_set(path[0])
                settle(root,.1)
                order = list(reversed(path)) if shift else path[1:] + path[:1]
                for target in order:
                    inside = str(target).startswith(str(root.sidebar)+".")
                    if inside:
                        height = canvas.bbox("all")[3]
                        relative_y = target.winfo_rooty() - root.sidebar.winfo_rooty()
                        canvas.yview_moveto(1 if relative_y < height/2 else 0)
                    key(root,"Tab",shift)
                    assert root.focus_get() is target, (prefix,target,root.focus_get())
                    if inside:
                        checked += 1
                        try:
                            visible(target)
                        except AssertionError:
                            clipped.append((str(target),shift,target.winfo_rooty()-canvas.winfo_rooty()))
            print("SCROLL TAB",prefix,label,checked,"clipped",len(clipped),clipped[:4],flush=True)
            assert checked and not clipped, (prefix,label,checked,len(clipped))
        rapid_scroll("loaded",loaded)
        if app == "StereoFine":
            # Four sidebar choices moved into Output options. Check the
            # packaged dialog itself, including both dynamic field groups.
            before = (root._photo_options(), root.save_cross.get(), root.gray_anaglyph.get(),
                      root.append_deviation_to_filename.get())
            assert root.photos_button in loaded
            tk.Misc.focus_set(root.photos_button)
            settle(root, .18)
            visible(root.photos_button)
            key(root, "Return")
            settle(root, .4)
            options = root.grab_current()
            assert isinstance(options, gui.PhotoDialog) and options.winfo_viewable()
            assert options.title() == ("Ausgabeoptionen" if lang == "de" else "Output options")
            print("OUTPUT OPEN", prefix, options.focus_get(), options.sbs, flush=True)
            assert options.focus_get() is options.sbs
            assert options.sbs._focused and options.sbs._canvas.find_withtag("standard04")
            assert "Standard04Keys" in options.sbs.bindtags()
            append, = [w for w in controls(options) if isinstance(w, ctk.CTkCheckBox)
                       and w not in (options.ana_box, options.cross_box)]
            common = [options.sbs, options.ana_box, options.cross_box, options.entries["sbs_suffix"]._entry,
                      append, options.reset_button, options.cancel_button, options.apply_button]
            for active in (True, False):
                for box, var in ((options.ana_box, options.enabled), (options.cross_box, options.flags["cross"])):
                    if var.get() != active:
                        tk.Misc.focus_set(box)
                        settle(root, .08)
                        key(root, "space")
                        assert var.get() == active
                targets = set(common)
                if active:
                    targets.update([options.mode, options.ana, options.cross, options.entries["ana_suffix"]._entry,
                                    options.entries["cross_suffix"]._entry])
                route = cycle(options, options.sbs, prefix+"-outputs-"+str(active))
                print("OUTPUT ROUTE", prefix, active, len(route), flush=True)
                assert set(route) == targets, (prefix, targets-set(route), set(route)-targets)
            key(root, "Escape")
            settle(root, .35)
            assert not options.winfo_exists() and root.grab_current() is None
            assert before == (root._photo_options(), root.save_cross.get(), root.gray_anaglyph.get(),
                              root.append_deviation_to_filename.get())
            print("OUTPUT RETURN", prefix, root.focus_get(), root.photos_button, flush=True)
            assert root.focus_get() is root.photos_button
            visible(root.photos_button)
        if app=="Freeda":
            root.mode_var.set("Web")
            root._mode_changed("Web")
            settle(root,.3)
            rapid_scroll("Web",web_path)
            if __import__("os").environ.get("VISIBLE_OPTIONS") == "true":
                verify_choices(root,web_path,prefix+"-web")
            root.mode_var.set("Print")
            root._mode_changed("Print")
            settle(root,.3)
        def lock(busy):
            if app=="StereoFine":
                root.busy_state = "processing" if busy else "idle"
                root._refresh_control_states()
                return root.start_button
            if app=="Freeda":
                root._set_busy(busy)
            else:
                root.batch_running = busy
                root._state()
            return root.cancel_button
        cancel = lock(True)
        settle(root,.2)
        assert root.language_menu not in walk("locked",cancel)
        lock(False)
        settle(root,.3)
        assert walk("unlocked")==loaded
        assert not errors, errors
    finally:
        if errors:
            print("PACKAGE CALLBACK ERRORS", *errors, sep="\n", flush=True)
        root.destroy()


if __name__=="__main__":
    assert app in ("StereoFine","Freeda","AnaChroma")
    run(check)
