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


def from_package():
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
