"""Test the shipped prompt editor, keyboard help and busy state offline."""
from importlib import import_module
import json
import os
from pathlib import Path
import sys
from threading import Event
from time import monotonic
import traceback
from types import ModuleType

from packaged_modules import load_shipped
from ui_display import u
from keyboard_navigation import cycle, key, settle, visible
from navigation_scales import app, exe, run


def from_package(exe=exe):
    import marshal
    from PyInstaller.archive.readers import CArchiveReader
    bundle = exe.parent/"_internal"
    sys._MEIPASS = str(bundle)
    sys.frozen = True
    sys.executable = str(exe)
    # Use only the names from the checkout, with bytecode from this exact EXE.
    modules = {p.stem for p in Path.cwd().glob("*.py")}
    assert "app" in modules and "theme" in modules
    loader = load_shipped(exe, modules, resource_dir=bundle)
    if app=="Dreamhild":
        archive = CArchiveReader(str(exe))
        assert archive.toc["app"][-1]=="s"
        main = ModuleType("app")
        sys.modules["app"] = main
        main.__file__ = str(bundle/"app.py")
        exec(marshal.loads(archive.extract("app")),main.__dict__)
    else:
        main = import_module("app")
        assert main.__loader__ is loader
    assert sys.modules["theme"].__loader__ is loader
    assert main.ROOT.resolve()==exe.parent
    return main


def profile_resize(root, lang):
    """Attribute the existing external resize measurements to Tk callbacks."""
    import cProfile
    import pstats
    from time import perf_counter
    assert root.state()=="normal"
    initial = root.geometry()
    for target in ("zoomed","normal"):
        profiler = cProfile.Profile()
        profiler.enable()
        start = perf_counter()
        root.state(target)
        root.update()
        elapsed = round((perf_counter()-start)*1000,2)
        settle(root,.45)
        profiler.disable()
        assert root.state()==target
        stats = pstats.Stats(profiler).stats
        rows = []
        for (path, line, function), (_, calls, own, total, _) in stats.items():
            if total>=.0006 and function not in ("<built-in method time.sleep>", "settle"):
                rows.append((round(total*1000,2),round(own*1000,2),calls,
                             Path(path).name,line,function))
        print("RESIZE PROFILE",app,lang,target,elapsed,json.dumps(sorted(rows,reverse=True)[:32]),flush=True)
    assert root.geometry()==initial,(initial,root.geometry())


def model_rows(root, gui, main, prefix):
    """Exercise actual captions and indicators in a disposable, offline window."""
    from keyboard_navigation import controls
    import theme
    import preload_models as models

    starts = []
    if app=="Dreamhild":
        win = models.PreloadDialog(gui, lambda *args: starts.append(True))
        end = monotonic()+12
        while win.timer is not None and monotonic()<end:
            settle(root,.04)
        assert win.timer is None and not win.errors, win.errors
    else:
        win = models.PreloadDialog(root, exe.parent, main.CPU, False)
        win.grab_set()
        win.focus_set()
    settle(root,.2)
    canvas = win.list_canvas
    checks = [w for w in controls(win) if isinstance(w,theme.ctk.CTkCheckBox)]
    assert len(checks)>5
    def geometry():
        return (win.winfo_width(),win.winfo_height(),canvas.winfo_width(),canvas.winfo_height(),
                win.download_list.canvas.winfo_height(),win.submit.winfo_rooty())
    # Extra models can select their parent as well. The catalogue yields space
    # to the file list, so compare both views at the same selection.
    win.select_all(False)
    settle(root,.12)
    initial = geometry()
    state = [bool(w._variable.get()) for w in checks]
    clicks = locked = 0
    sizes = set()
    active = [w for w in checks if w.cget("state")!="disabled"]
    assert len(active) >= 2
    measured = []
    from control_states import check_states, bounds
    # Measure both ends in a clean dialog, before synthesising any clicks.
    for item, suffix in ((active[0], "-model"), (active[-1], "-model-last")):
        y = canvas.canvasy(0) + item.winfo_rooty() - canvas.winfo_rooty()
        canvas.yview_moveto(max(0,(y+(item.winfo_height()-canvas.winfo_height())/2)/canvas.bbox("all")[3]))
        settle(root,.18)
        print("MODEL TARGET",prefix+suffix,bounds(win),bounds(canvas),bounds(item._canvas),flush=True)
        # Cross real controls in this dialog before capturing all four states.
        def point_at(child):
            x,y,w,h = bounds(child)
            pos = x+w//2, y+h//2
            assert u.SetCursorPos(*pos)
            settle(root,.16)
            actual = win.winfo_pointerxy()
            owner = win.winfo_containing(*actual)
            print("MODEL POINTER",prefix+suffix,pos,actual,owner,item._over,flush=True)
            assert pos==actual and (owner is child or str(owner).startswith(str(child)+"."))
        point_at(win.submit)
        assert not item._over
        point_at(item._text_label)
        assert item._over, (prefix,suffix,"caption")
        point_at(item._canvas)
        assert item._over, (prefix,suffix,"indicator")
        point_at(win.submit)
        assert not item._over
        check_states(item, item._text_label, prefix+suffix, 2, configure=theme.set_control_state,
                     neutral=win.submit)
        measured.append(item)
        assert not starts and getattr(win,"result",None) is None

    def click(child):
        x,y = child.winfo_width()//2,child.winfo_height()//2
        assert win.winfo_containing(child.winfo_rootx()+x,child.winfo_rooty()+y) is child
        for sequence in ("<Enter>","<Button-1>","<ButtonRelease-1>","<Leave>"):
            child.event_generate(sequence, x=x, y=y)
        root.update()
        current = geometry()
        assert current[:2]==initial[:2] and current[-1]==initial[-1], (prefix,name,initial,current)
        assert sum(current[3:5])==sum(initial[3:5]), (prefix,name,initial,current)

    for check in checks:
        field, box, var = check._text_label,check._canvas,check._variable
        name = check.cget("text")
        assert name and field.winfo_reqwidth()<=field.winfo_width(), (name, field.winfo_reqwidth(),field.winfo_width())
        sizes.add((box.winfo_width(),box.winfo_height()))
        height = canvas.bbox("all")[3]
        top = check.winfo_rooty()-canvas.winfo_rooty()
        target = canvas.canvasy(0)+top+(check.winfo_height()-canvas.winfo_height())/2
        canvas.yview_moveto(max(0,target/height))
        root.update()
        for child in (field,box):
            visible(child)
            x = child.winfo_rootx()-canvas.winfo_rootx()
            assert 0<=x and x+child.winfo_width()<=canvas.winfo_width(), (prefix,name,x)
        disabled = check.cget("state")=="disabled"
        # Include both ends of the scrolled list and the compact Dreamhild
        # layout. No state change may move the caption or its click target.
        edge = check.cget("checkbox_width")
        if prefix.endswith("-trial24"):
            assert edge == 24 and box.winfo_width() == box.winfo_height() == round(check._apply_widget_scaling(24))
            assert check.winfo_height() >= box.winfo_height()
        assert edge == check.cget("checkbox_height") and check.cget("corner_radius")==2
        assert edge == 24 or (app == "Dreamhild" and edge == 17), (prefix, name, edge)
        assert all(abs(v-check._apply_widget_scaling(edge))<=1
                   for v in (box.winfo_width(),box.winfo_height())), (prefix,name,edge,sizes)
        before = bool(var.get())
        changes = []
        trace = var.trace_add("write",lambda *_:changes.append(bool(var.get())))
        try:
            if not disabled:
                # Visit checked state even for controls initially selected.
                if before:
                    click(box)
                    assert changes==[False], (prefix,name,changes)
                    changes.clear()
                click(field)
                assert changes==[True], (prefix,name,changes)
                theme.set_control_state(check,"disabled")
                root.update()
            assert var.get(), (prefix,name)
            assert {box.itemcget(i,"fill").lower() for i in box.find_withtag("checkmark")}=={theme.TEXT}
            previous = list(changes)
            click(field)
            click(box)
            assert changes==previous and var.get(), (prefix,name,changes)
            locked+=1
            if not disabled:
                theme.set_control_state(check,"normal")
                root.update()
                click(box)
                assert changes==[True,False] and not box.find_withtag("checkmark"), (prefix,name,changes)
                if before:
                    click(field)
                    assert changes==[True,False,True]
                clicks+=1
            assert bool(var.get())==before
        finally:
            var.trace_remove("write",trace)
    assert measured == [active[0],active[-1]]
    assert clicks>5 and locked==len(checks)
    print("MODEL LAYOUT",prefix,initial,geometry(),flush=True)
    win.select_all(False)
    settle(root,.12)
    assert state==[bool(w._variable.get()) for w in checks]
    assert initial==geometry(), (prefix,initial,geometry())
    assert not starts and getattr(win,"result",None) is None
    win.focus_set()
    settle(root)
    key(root,"Escape")
    assert not win.winfo_exists() and not starts
    print("MODEL ROWS",prefix,len(checks),clicks,locked,sorted(sizes),flush=True)


def dream_inputs(root, gui, main, prefix, neutral):
    """Check the real controls in an offline instance, without submitting a prompt."""
    import theme
    from control_states import check_states
    assert gui.prompt_model in main.DETAIL_MODELS and gui.prompt_model in main.GLASSES_MODELS
    for box, name in ((gui.detail_check, "detail"), (gui.feet_check, "feet"),
                      (gui.glasses_check, "glasses")):
        check_states(box, box._text_label, prefix+"-"+name, 2,
                     configure=theme.set_control_state, neutral=neutral)
    gui.open_assistant()
    settle(root, .5)
    assistant = gui.get_assistant()
    try:
        box = assistant.include_box
        check_states(box, box._text_label, prefix+"-include", 2,
                     configure=theme.set_control_state, neutral=assistant.send_button)
    finally:
        assistant.close()
        settle(root, .2)
    assert not assistant.winfo_viewable() and not assistant.working


def compare_compact_rows(root, gui, main, prefix):
    """Isolated layout experiment. Only the second disposable window is adjusted."""
    from unittest.mock import patch
    import preload_models
    factory = preload_models.checkbox

    def standard(*args, **kwargs):
        box = factory(*args, **kwargs)
        configure = box.configure

        def standard_size(*args, **kwargs):
            if kwargs.get("checkbox_width") == 17:
                kwargs.update(height=24, checkbox_height=24, checkbox_width=24)
            return configure(*args, **kwargs)

        box.configure = standard_size
        return box

    with patch.object(preload_models, "checkbox", standard):
        model_rows(root, gui, main, prefix+"-trial24")


def check(dpi, lang):
    import ctypes
    import tkinter as tk
    attempts = []
    def audit(event, args):
        if event in ("socket.connect", "socket.getaddrinfo", "subprocess.Popen", "os.system"):
            attempts.append(event)
            raise AssertionError(event)
    sys.addaudithook(audit)
    (exe.parent/"settings.json").write_text(json.dumps({"language":lang}),encoding="utf8")
    for directory in ("logs","work"):
        (exe.parent/directory).mkdir(exist_ok=True)
    main = from_package()
    dream = app=="Dreamhild"
    root = tk.Tk() if dream else main.create_window()
    errors = []
    root.report_callback_exception = lambda *e: errors.append("".join(traceback.format_exception(*e)))
    finish = Event()
    try:
        root.withdraw()
        root.attributes("-alpha",0)
        gui = (main.App if dream else main.Application)(root)
        root.update_idletasks()
        root.deiconify()
        root.update()
        root.attributes("-alpha",1)
        settle(root,.75)
        prefix = f"{app}-{dpi}-{lang}"
        assert u.GetDpiForWindow(ctypes.c_void_p(root.winfo_id()))==dpi
        assert gui.language==lang and not errors, errors
        if dpi==96 and app=="RestoRenate" and os.getenv("RESIZE_PROFILE")=="true":
            profile_resize(root,lang)
        prompt = gui.prompt
        before = prompt.get("1.0","end-1c")
        normal = cycle(root,gui.language_button,prefix+"-normal")
        assert prompt in normal and prompt.get("1.0","end-1c")==before
        help_button, = [w for w in normal if w.winfo_class()=="TButton" and w.cget("text").startswith("F1")]
        seen = set()
        title = (main.tr if dream else main.translate)("Bedienhilfe")
        def record(event):
            if isinstance(event.widget,tk.Toplevel) and event.widget.title()==title:
                seen.add(event.widget)
        root.bind_all("<Map>",record,add="+")
        for index,symbol in enumerate(("Return","KP_Enter","space","F1"),1):
            help_button.focus_set()
            settle(root,.12)
            visible(help_button)
            key(root,symbol)
            settle(root,.45)
            assert not errors, errors
            dialog = gui.controls_help
            assert dialog in seen and len(seen)==index and dialog.winfo_viewable()
            assert root.focus_get().winfo_toplevel() is dialog
            elapsed = []
            def on_focus(event):
                elapsed.append(round(1000*(monotonic()-start),1))
            binding = help_button.bind("<FocusIn>",on_focus,add="+")
            start = monotonic()
            try:
                key(root,"Escape")
                settle(root,.25)
            finally:
                help_button.unbind("<FocusIn>",binding)
            print("FOCUS RETURN MS",prefix,symbol,elapsed,root.focus_get(),help_button,flush=True)
            assert not dialog.winfo_exists()
            assert len(elapsed)==1 and root.focus_get() is help_button
        model_rows(root,gui,main,prefix)
        if dream:
            dream_inputs(root, gui, main, prefix, help_button)
            if dpi > 96 and os.getenv("VISIBLE_OPTIONS") == "true":
                compare_compact_rows(root, gui, main, prefix)
        assert not attempts and not errors, (attempts,errors)
        # Keep an inert worker open while exercising the real busy controls.
        if dream:
            gui.run(lambda store:finish.wait(25))
            action = gui.start
        else:
            def worker():
                finish.wait(25)
                gui.events.put(("done", [("Bearbeitung abgebrochen.",)]))
                # RestoRenate reports the result and releases the controls separately.
                gui.events.put(("idle", (False, None)))
            gui.start_worker("run",worker)
            action = gui.start_button
        settle(root,.2)
        busy = cycle(root,action,prefix+"-busy")
        assert gui.language_button not in busy and action in busy
        assert action.cget("text") in ("Abbrechen","Cancel"),action.cget("text")
        finish.set()
        settle(root,.65)
        assert not (gui.busy if dream else gui.action)
        assert cycle(root,gui.language_button,prefix+"-restored")==normal
        assert prompt.get("1.0","end-1c")==before
        if dpi==96 and app=="RestoRenate" and lang=="de" and os.getenv("RESIZE_PROFILE")=="true":
            from resize_comparison import compare
            compare(root,lang)
        assert not errors and not attempts,(errors,attempts)
    finally:
        finish.set()
        root.destroy()


if __name__=="__main__":
    assert app in ("Dreamhild","RestoRenate")
    run(check)
