"""Check modal focus ownership on each current development branch in isolation."""
from importlib import import_module
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep

APPS = ("TransCora", "Scalerina", "Dreamhild", "RestoRenate", "StereoFine", "AnaChroma",
        "Freeda", "DepthTricia", "SplatTricia", "Wigglinde", "DiaDoris")


def exercise(app):
    import tkinter as tk
    from tkinter import ttk
    root_dir = Path.cwd().resolve()
    base = root_dir
    if (base/"src"/app.lower()/"app_dialogs.py").is_file() or (base/"src/app_dialogs.py").is_file():
        base = base/"src"
    sys.path.insert(0,str(base))
    name = "app_dialogs" if (base/"app_dialogs.py").is_file() else app.lower()+".app_dialogs"
    dialogs = import_module(name)
    expected = base.joinpath(*name.split(".")).with_suffix(".py")
    assert expected.samefile(dialogs.__file__), (expected,dialogs.__file__)
    root = tk.Tk()
    errors = []
    root.report_callback_exception = lambda *exc: errors.append(repr(exc[1]))
    button = ttk.Button(root, text="Start", command=lambda: dialogs.showerror("Test", "Example", parent=root))
    button.pack(padx=50,pady=30)
    root.update()
    results = []
    try:
        for symbol in ("Escape","Return"):
            button.focus_force()
            root.update()
            assert root.focus_get() is button
            opened = []
            def dismiss():
                windows=[w for w in root.winfo_children() if isinstance(w,dialogs.ActionDialog)]
                try:
                    dialog, = windows
                    focus = root.focus_get()
                    assert focus.winfo_toplevel() is dialog
                    opened.append(monotonic())
                    focus.event_generate(f"<KeyPress-{symbol}>")
                    assert not dialog.winfo_exists()
                finally:
                    for window in windows:
                        if window.winfo_exists():
                            window.destroy()
            root.after(450,dismiss)
            button.invoke()
            deadline = monotonic()+.5
            while monotonic() < deadline:
                root.update()
                sleep(.01)
            assert len(opened)==1 and not errors, (opened,errors)
            results.append(root.focus_get() is button)
            print("MODAL",app,symbol,root.focus_get(),button,results[-1],flush=True)
        assert all(results), (app,results)
    finally:
        root.destroy()


def run():
    if len(sys.argv)==2:
        assert sys.argv[1] in APPS and __debug__
        exercise(sys.argv[1])
        return
    failures=[]
    with TemporaryDirectory() as folder:
        for app in APPS:
            try:
                if app=="StereoFine":
                    source=Path.cwd()
                else:
                    source=Path(folder,app)
                    url=f"https://github.com/muelli1975/{app}.git"
                    ref, = subprocess.check_output(["git","ls-remote","--heads",url,"refs/heads/development/*"],
                                                   text=True,timeout=30).splitlines()
                    sha,branch=ref.split()
                    subprocess.run(["git","clone","--quiet","--filter=blob:none","--no-checkout","--depth=1",
                                    "--branch",branch.removeprefix("refs/heads/"),url,source],check=True,timeout=60)
                    subprocess.run(["git","sparse-checkout","set","--no-cone","*.py","*.ico"],cwd=source,
                                   check=True,timeout=60)
                    subprocess.run(["git","checkout","--quiet","--detach",sha],cwd=source,check=True,timeout=60)
                commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=source,text=True).strip()
                print("REVISION",app,commit,flush=True)
                subprocess.run([sys.executable,"-I","-B",str(Path(__file__).resolve()),app],
                               check=True,cwd=source,timeout=20)
            except (subprocess.SubprocessError,OSError,ValueError) as error:
                failures.append(app)
                print("FAILED",app,str(error),flush=True)
    assert not failures, failures


if __name__=="__main__":
    run()
