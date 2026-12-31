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
    if not dd:
        from control_states import check_states
        from theme import set_control_state
        check_states(window.full_box, window.full_box._text_label, f"{app}-{prefix}-whole", 2,
                     configure=set_control_state, neutral=launch)
    normal = cycle(root,launch,prefix+"-main")
    if not dd:
        assert window.method_button in normal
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
        closed = []
        def dismiss():
            dialogs = [w for w in root.winfo_children() if w is w.winfo_toplevel() and w.winfo_viewable()]
            try:
                assert len(dialogs)==1, dialogs
                dialog, = dialogs
                assert dialog.title()==expected, dialog.title()
                assert root.focus_get().winfo_toplevel() is dialog
                if not dd and index == 1:
                    key(root,"Tab")
                    fields = cycle(dialog, root.focus_get(), prefix+"-models")
                    assert len(fields) >= 4
                    options = [w.master for w in fields if isinstance(w.master, type(window.full_box))]
                    assert len(options) == len(dialog.values) >= 2
                    before = {k: v.get() for k, v in dialog.values.items()}
                    for position, option in (("first", options[0]), ("last", options[-1])):
                        # Focus scrolls the row into view before the first measurement.
                        option._text_label.focus_set()
                        settle(dialog, .18)
                        check_states(option, option._text_label, f"{app}-{prefix}-{position}", 2,
                                     configure=set_control_state, neutral=dialog.submit)
                    assert before == {k: v.get() for k, v in dialog.values.items()}
                path = str(dialog)
                closed.append(monotonic())
                root.focus_get().event_generate("<KeyPress-Escape>")
                assert not dialog.winfo_exists(), ("Escape failed",path)
                opened.append(path)
            finally:
                for dialog in dialogs:
                    if dialog.winfo_exists():
                        dialog.destroy()
        # Scalerina waits inside a modal call, DiaDoris opens a modeless guide.
        root.after(600, dismiss)
        returned = []
        def on_return(event):
            if closed and not returned:
                returned.append(round(1000*(monotonic()-closed[0]),1))
        binding = launch.bind("<FocusIn>", on_return, add="+")
        try:
            key(root,symbol)
            settle(root,.85)
        finally:
            launch.unbind("<FocusIn>",binding)
        assert len(returned)==1, (symbol,closed,returned,root.focus_get())
        print("FOCUS RETURN MS",prefix,symbol,returned[0],flush=True)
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
    if not dd:
        assert window.method_button not in busy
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
    if dpi==96 and lang=="de" and os.getenv("RESIZE_PROFILE")=="true":
        from resize_comparison import compare
        if len(sys.argv)==5:
            compare(root,lang,reference=Path(sys.argv[4]),record=sys.argv[3]=='baseline')
        else:
            compare(root,lang)


if __name__=="__main__":
    assert __debug__ and not os.getenv("GH_TOKEN") and app in ("DiaDoris","Scalerina")
    assert build["mode"]=="regular"
    if len(sys.argv)==5 and sys.argv[3]=='candidate':
        # Isolated experiment only. Never count a modified session as package evidence.
        from tkinter import ttk
        original = ttk.Style.element_create
        constrained = []
        def fixed_size(style, name, kind, *args, **options):
            if kind=='image' and name.startswith("Standard04.") and options.get('border')==2:
                assert args[0].width()==args[0].height()==14
                options.update(width=14,height=14)
                constrained.append(name)
            return original(style,name,kind,*args,**options)
        ttk.Style.element_create = fixed_size
        with TemporaryDirectory() as folder:
            host(Path(folder),int(sys.argv[1]),sys.argv[2],check)
        assert constrained
        print("RESIZE EXPERIMENT ONLY",constrained,flush=True)
    elif len(sys.argv) in (3,5):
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
                    cmd=[str(python),"-I","-B",__file__,str(dpi),lang]
                    if dpi==96 and lang=="de" and app=="DiaDoris" and os.getenv("RESIZE_TRIAL")=="true":
                        assert os.getenv("RESIZE_PROFILE")=="true"
                        with TemporaryDirectory() as temp:
                            reference=str(Path(temp)/"baseline.json")
                            result=subprocess.run(cmd+["baseline",reference],timeout=70)
                            if not result.returncode:
                                result=subprocess.run(cmd+["candidate",reference],timeout=70)
                    else:
                        result=subprocess.run(cmd,timeout=70)
                    if result.returncode:
                        failures.append((dpi,lang))
        finally:
            scale(96)
        assert not failures, failures
