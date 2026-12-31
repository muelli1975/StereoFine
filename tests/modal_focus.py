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
    root_dir = Path.cwd().resolve()
    base = root_dir
    if (base/"src"/app.lower()/"app_dialogs.py").is_file() or (base/"src/app_dialogs.py").is_file():
        base = base/"src"
    sys.path.insert(0,str(base))
    name = "app_dialogs" if (base/"app_dialogs.py").is_file() else app.lower()+".app_dialogs"
    dialogs = import_module(name)
    expected = base.joinpath(*name.split(".")).with_suffix(".py")
    assert expected.samefile(dialogs.__file__), (expected,dialogs.__file__)
    check_dialog(app, dialogs)


def packaged():
    import hashlib
    import json
    import os
    assert __debug__ and not os.getenv("GH_TOKEN")
    build=json.loads(Path("ui-package/build.json").read_text(encoding="utf-8-sig"))
    app=build["app"]
    assert app in APPS and build["mode"]=="regular"
    exe=Path("ui-unpacked",build["executable"]).resolve()
    def verify():
        with exe.open("rb") as f:
            assert hashlib.file_digest(f,"sha256").hexdigest()==build["exe_sha256"]
    verify()
    if app=="Scalerina":
        root=exe.parent/"_internal"
        assert Path(sys.executable).resolve().is_relative_to(root)
        sys.path.insert(0,str(root))
        dialogs=import_module("app_dialogs")
        assert (root/"app_dialogs.py").samefile(dialogs.__file__)
    else:
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        from packaged_modules import load_shipped
        flat=app in ("Dreamhild","RestoRenate")
        names=("app_dialogs","titlebar","dialog_buttons","ui_standard") if flat else (app.lower(),)
        loader=load_shipped(exe,names)
        if app in ("Freeda","StereoFine","AnaChroma"):
            # The onedir bootloader provides this resource root at runtime.
            # The isolated test process reads the EXE without that bootloader.
            bundle=exe.parent/"_internal"
            icon=bundle/"assets"/(app+".ico")
            assert icon.is_file(), icon
            sys._MEIPASS=str(bundle)
            sys.frozen=True
        dialogs=import_module("app_dialogs" if flat else app.lower()+".app_dialogs")
        assert dialogs.__loader__ is loader
    check_dialog(app, dialogs)
    verify()
    print("MODAL PACKAGE",app,build["run"],build["archive_sha256"],build["exe_sha256"],flush=True)


def check_dialog(app,dialogs):
    import tkinter as tk
    from tkinter import ttk
    root = tk.Tk()
    errors = []
    root.report_callback_exception = lambda *exc: errors.append(repr(exc[1]))
    button = ttk.Button(root, text="Start", command=lambda: dialogs.showerror("Test", "Example", parent=root))
    button.pack(padx=50,pady=30)
    root.update()
    results = []
    returned = []
    def timing(event):
        if opened and not returned:
            returned.append(round(1000*(monotonic()-opened[0]),1))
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
            returned.clear()
            binding=button.bind("<FocusIn>",timing,add="+")
            root.after(450,dismiss)
            button.invoke()
            deadline = monotonic()+.5
            while monotonic() < deadline:
                root.update()
                sleep(.01)
            button.unbind("<FocusIn>",binding)
            assert len(opened)==1 and not errors, (opened,errors)
            assert len(returned)==1, (symbol, returned)
            print("RETURN MS",app,symbol,returned[0],flush=True)
            results.append(root.focus_get() is button)
            print("MODAL",app,symbol,root.focus_get(),button,results[-1],flush=True)
        assert all(results), (app,results)
    finally:
        root.destroy()


def run():
    if sys.argv[1:]==["--package"]:
        packaged()
        return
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
