"""Measure from native wheel input to visible change in the shipped Tk controls.

The test host creates long fixtures using the modules in the authenticated
package. Only the host touches Tk. The observer samples pixels from a second
process without waiting for a callback to declare the UI responsive.
"""
import ctypes as c
import hashlib
import importlib.util
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep

build = json.loads(Path("ui-package/build.json").read_text(encoding="utf-8-sig"))
app = build["app"]
exe = Path("ui-unpacked", build["executable"]).resolve()
dist = exe.parent
user = c.windll.user32


def load_shipped():
    from PyInstaller.archive.readers import CArchiveReader
    pyz = CArchiveReader(str(exe)).open_embedded_archive("PYZ.pyz")

    class Modules:
        def find_spec(self, name, path=None, target=None):
            if name.split(".")[0] in ("wigglinde", "diadoris", "transcora"):
                assert name in pyz.toc, name
                return importlib.util.spec_from_loader(name, self, is_package=pyz.toc[name][0] in (1, 3))

        def create_module(self, spec):
            return None

        def exec_module(self, module):
            name = module.__name__
            module.__file__ = str(dist.joinpath(*name.split("."))) + ".py"
            code = pyz.extract(name)
            if code is not None:
                exec(code, module.__dict__)

    sys.meta_path.insert(0, Modules())


def host(folder, dpi, lang, keyboard=None):
    user.SetProcessDpiAwarenessContext(c.c_void_p(-4))
    import tkinter as tk
    if app == "Scalerina":
        sys.path.insert(0, str(dist / "_internal"))
        import app as gui
        assert Path(gui.__file__).resolve().is_relative_to(dist)
    else:
        load_shipped()
    settings = folder / "settings.json"
    settings.write_text(json.dumps({"language":lang}), encoding="utf-8")
    errors = []

    def drive(widget):
        top = widget.winfo_toplevel()
        top.update_idletasks()
        top.update()
        assert widget.winfo_viewable()
        assert user.GetDpiForWindow(c.c_void_p(top.winfo_id())) == dpi
        widget.yview_moveto(0)
        top.update()
        initial = widget.yview()
        assert initial[0] == 0 and initial[1] < 1, initial
        bounds = (widget.winfo_rootx(), widget.winfo_rooty(),
                  widget.winfo_width(), widget.winfo_height())
        (folder/"ready.tmp").write_text(json.dumps(bounds))
        (folder/"ready.tmp").replace(folder/"ready")
        deadline = monotonic()+22
        moved = False
        count = 0
        while not (folder/"done").exists():
            top.update()
            position = widget.yview()[0]
            if position > 0:
                moved = True
            if moved and position == 0:
                count += 1
                moved = False
            assert monotonic() < deadline, (initial, widget.yview(), count)
            sleep(.003)
        assert count == 2 and widget.yview() == initial, (count, widget.yview(), initial)
        assert bounds == (widget.winfo_rootx(), widget.winfo_rooty(),
                          widget.winfo_width(), widget.winfo_height())

    if app == "DiaDoris":
        from PIL import Image
        from diadoris.app import MainWindow
        from diadoris.model import Project, Slide, save_project
        root = MainWindow(folder)
    else:
        root = tk.Tk()
        root.withdraw()
    root.report_callback_exception = lambda typ, err, tb: errors.append(str(err))
    try:
        if app == "Scalerina":
            gui.SETTINGS = settings
            window = gui.App(root)
            assert window.language == lang
            table = window.results
            for i in range(80):
                table.insert("", "end", values=(f"Lanczos {i:02}", f"{i+1} s", f"Test {i:02}.mp4"),
                             tags=("odd" if i%2 else "even",))
            root.deiconify()
            root.update()
            if keyboard:
                keyboard(root,window,dpi,lang)
            else:
                drive(table)
        elif app == "DiaDoris":
            root.update()
            assert root.language == lang
            project = Project(width=160, height=90, start_fade=0, end_fade=0)
            path = folder/"source.png"
            Image.new("RGB", (320,90), "navy").save(path)
            image = project.add_resource(path, layout="full_sbs")
            for i in range(48):
                project.slides.append(Slide(name=f"Test {i:02}", resource=image.id, duration=1,
                                           transition="cut", transition_duration=0))
            save_project(project, folder/"test.dido")
            root.open_project(path=folder/"test.dido")
            root.update()
            assert len(root.rows) >= 48, len(root.rows)
            if keyboard:
                keyboard(root,root,dpi,lang)
            else:
                drive(root.table.canvas)
            assert root.project == project and not root.dirty
        else:
            from wigglinde.app_dialogs import ActionDialog
            def descendants(widget):
                for child in widget.winfo_children():
                    yield child
                    yield from descendants(child)
            def exercise():
                dialog, = [w for w in root.winfo_children() if isinstance(w, ActionDialog)]
                try:
                    view, = [w for w in descendants(dialog) if isinstance(w, tk.Text)]
                    assert view.cget("state") == "disabled"
                    drive(view)
                finally:
                    dialog.cancel()
            root.geometry("600x360+240+180")
            root.deiconify()
            root.update()
            root.after(450, exercise)
            prefix = "Datei" if lang == "de" else "File"
            ActionDialog(root, app, "\n".join(f"{prefix} {i:03} · Test.png" for i in range(100)), "OK")
        assert not errors, errors
    finally:
        if app == "DiaDoris":
            root.close()
        else:
            root.destroy()


def observe(folder, dpi, lang):
    from PIL import ImageGrab, ImageChops
    from ui_windows import windows
    from ui_regular import focused
    python = dist/"_internal/runtime/python/python.exe" if app == "Scalerina" else sys.executable
    p = subprocess.Popen([str(python), "-I", "-B", str(Path(__file__).resolve()), "host",
                          str(folder), str(dpi), lang])
    try:
        deadline = monotonic()+35
        while not (folder/"ready").exists():
            assert p.poll() is None and monotonic()<deadline, "No scrollable widget"
            sleep(.04)
        x, y, w, h = json.loads((folder/"ready").read_text())
        print("WHEEL TARGET", app, dpi, lang, x,y,w,h,flush=True)
        assert 0 <= x < x+w <= 1920 and 0 <= y < y+h <= 1080 and h>80
        deadline = monotonic()+3
        while True:
            foreground = user.GetForegroundWindow()
            if any(hw == foreground for hw,_,_ in windows(p.pid)) and focused(foreground):
                break
            assert monotonic() < deadline, ("missing input focus", windows(p.pid))
            sleep(.03)
        assert user.SetCursorPos(x+w//3, y+h//2)
        region = (x+5, y+int(h*.3), x+min(w-6,650), y+h-6)
        sleep(.5)
        original = ImageGrab.grab(region)
        def difference():
            return ImageChops.difference(original, ImageGrab.grab(region)).getbbox()
        sleep(.1)
        assert difference() is None, "unstable before wheel"
        measurements = []
        for delta in (-120,120,-120,120):
            assert focused(foreground)
            start = monotonic()
            user.mouse_event(0x800, 0, 0, delta, 0)
            while True:
                change = difference()
                if delta > 0 and change is None:
                    break
                if delta < 0 and change and change[2]-change[0] > 3 and change[3]-change[1] > 10:
                    break
                assert monotonic()-start < 2, (delta,change)
                sleep(.008)
            measurements.append(round((monotonic()-start)*1000,1))
            sleep(.28)
            assert (difference() is None) == (delta > 0) and focused(foreground)
        (folder/"done").touch()
        assert p.wait(10)==0
        return measurements
    finally:
        user.SetCursorPos(4,4)
        if p.poll() is None:
            p.kill()
            p.wait()


if __name__ == "__main__":
    assert __debug__ and not os.getenv("GH_TOKEN")
    assert app in ("Wigglinde","DiaDoris","Scalerina") and build["mode"] == "regular"
    if sys.argv[1:2] == ["host"]:
        host(Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
    else:
        os.environ["UI05_REUSE"] = "1"
        from early_start import info, scale, sha
        assert sha == build["exe_sha256"]
        records = []
        try:
            for dpi in (96,120,144):
                scale(dpi)
                assert info()[:2] == (1920,1080)
                for lang in ("de","en"):
                    with TemporaryDirectory() as folder:
                        values = observe(Path(folder), dpi, lang)
                    records.extend(values)
                    print("WHEEL", app, dpi, lang, values, flush=True)
        finally:
            scale(96)
        with exe.open("rb") as stream:
            assert hashlib.file_digest(stream,"sha256").hexdigest() == sha
        assert len(records) == 24
        print("WHEEL MS", app, sha, median(records), max(records))
