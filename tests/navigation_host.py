"""Exercise keyboard navigation with the same packaged controls as wheel timing."""
import ctypes
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wheel_timing import app, build, dist, exe, host
from keyboard_navigation import cycle, key, settle, u, visible


def check(root, window, dpi, lang):
    import tkinter as tk
    settle(root,.6)
    assert u.GetDpiForWindow(ctypes.c_void_p(root.winfo_id()))==dpi and window.language==lang
    assert root.focus_displayof() is not None, "missing initial focus"
    prefix = f"{dpi}-{lang}"
    dd = app == "DiaDoris"
    launch = window.help_button if dd else window.download_button
    start = window.export_button
    cancel = window.cancel_button
    table = window.table.canvas if dd else window.results
    normal = cycle(root,launch,prefix+"-main")
    assert launch in normal and start in normal and cancel not in normal and table in normal
    expected = (("Tastaturbefehle","Keyboard shortcuts") if dd else
                ("Modelle vorab laden …","Download models …"))[int(lang=="en")]
    mapped = []
    def record(event):
        if isinstance(event.widget,tk.Toplevel) and event.widget.title()==expected:
            mapped.append(str(event.widget))
    root.bind_all("<Map>",record,add="+")
    for index, symbol in enumerate(("Return","KP_Enter","space"),1):
        launch.focus_set()
        settle(root,.1)
        visible(launch)
        opened = []
        def dismiss():
            dialogs = [w for w in root.winfo_children() if w is w.winfo_toplevel() and w.winfo_viewable()]
            assert len(dialogs)==1, dialogs
            dialog, = dialogs
            try:
                assert dialog.title()==expected, dialog.title()
                assert root.focus_get().winfo_toplevel() is dialog
                opened.append(str(dialog))
                root.focus_get().event_generate("<KeyPress-Escape>")
            finally:
                if dialog.winfo_exists():
                    dialog.destroy()
        # Scalerina waits inside a modal call, DiaDoris opens a modeless guide.
        root.after(600, dismiss)
        key(root,symbol)
        settle(root,.85)
        assert len(mapped)==index and opened==mapped[-1:], (symbol,mapped,opened)
        assert root.focus_get() is launch, (symbol,root.focus_get(),launch)
        assert not any(w.winfo_viewable() and w is w.winfo_toplevel() for w in root.winfo_children())
    finished = []
    if dd:
        window.start_task(lambda event, progress: event.wait(15), finished.append, "Test")
    else:
        window.set_busy(True)
    settle(root,.15)
    assert start.instate(["disabled"]) and not cancel.instate(["disabled"])
    busy = cycle(root,cancel,prefix+"-busy")
    assert start not in busy and cancel in busy
    if dd:
        key(root,"space")
        end = monotonic()+3
        while window.task and monotonic()<end:
            settle(root)
        assert finished==[True] and window.task is None and not cancel.winfo_viewable()
    else:
        window.set_busy(False)
    settle(root,.12)
    assert not start.instate(["disabled"])
    assert cycle(root,launch,prefix+"-restored") == normal


if __name__=="__main__":
    assert __debug__ and not os.getenv("GH_TOKEN") and app in ("DiaDoris","Scalerina")
    assert build["mode"]=="regular"
    if len(sys.argv)==3:
        with TemporaryDirectory() as folder:
            host(Path(folder),int(sys.argv[1]),sys.argv[2],check)
        print("NAVIGATION OK",sys.argv[1],sys.argv[2],build["exe_sha256"],flush=True)
    else:
        sys.path.insert(0,str(Path("tests").resolve()))
        from ui_display import scale,info
        python = dist/"_internal/runtime/python/python.exe" if app=="Scalerina" else sys.executable
        failures = []
        try:
            for dpi in (96,120,144):
                scale(dpi)
                assert info()[:2]==(1920,1080)
                for lang in ("de","en"):
                    result=subprocess.run([str(python),"-I","-B",__file__,str(dpi),lang],timeout=70)
                    if result.returncode:
                        failures.append((dpi,lang))
        finally:
            scale(96)
        assert not failures, failures
