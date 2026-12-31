"""Compare ordinary preload clicks and separately profile each packaged implementation."""
import ctypes
from ctypes import wintypes as W
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time
import traceback
import zipfile

sys.path.append(str(Path("tests").resolve()))
from ui_display import info, scale, u

build = json.loads(Path("ui-package/build.json").read_text(encoding="utf-8-sig"))
app = build["app"]
assert __debug__ and app in ("Dreamhild","RestoRenate")
assert build["mode"]=="regular" and not os.getenv("GH_TOKEN") and not os.getenv("GITHUB_TOKEN")
assert build["platform"]=="Windows_x64"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def instrument(executable, lang, phase):
    """Locate the requested button before operating the real EXE. No backend calls."""
    import cProfile
    import pstats
    import tkinter as tk
    from keyboard_navigation import settle
    from prompt_navigation import from_package
    errors = []
    def offline(event, args):
        if event in ("socket.connect","socket.getaddrinfo","subprocess.Popen","os.system"):
            errors.append(event)
            raise AssertionError(event)
    sys.addaudithook(offline)
    main = from_package(executable)
    import preload_models
    dream = app=="Dreamhild"
    root = tk.Tk() if dream else main.create_window()
    root.report_callback_exception = lambda *e: errors.append("".join(traceback.format_exception(*e)))
    try:
        root.withdraw()
        gui = (main.App if dream else main.Application)(root)
        root.deiconify()
        root.attributes("-alpha",1)
        settle(root,.65)
        assert gui.language==lang and not errors, errors
        assert u.GetDpiForWindow(ctypes.c_void_p(root.winfo_id()))==96
        button = gui.preload_button
        title = str(button.cget("text"))
        assert title==("Modelle vorab laden …" if lang=="de" else "Download models …"), title
        coords = [root.winfo_width(), root.winfo_height(), button.winfo_rootx()-root.winfo_rootx(),
                  button.winfo_rooty()-root.winfo_rooty(), button.winfo_width(),button.winfo_height()]
        print("CONTROL",phase,lang,title,coords,flush=True)
        assert button.winfo_viewable() and min(coords)>0
        Path("control.json").write_text(json.dumps([title,coords]))
        if lang!="de":
            return
        for attempt in range(2):
            pr = cProfile.Profile()
            start = time.perf_counter()
            pr.enable()
            if dream:
                win = preload_models.PreloadDialog(gui,lambda *a: errors.append("submit"))
            else:
                win = preload_models.PreloadDialog(root,executable.parent,main.CPU,False)
            root.update_idletasks()
            pr.disable()
            ms = round(1000*(time.perf_counter()-start),1)
            settle(root,.25)
            assert win.winfo_viewable() and win.title()==title
            data = []
            for (path,line,func),(_,nc,own,total,_) in pstats.Stats(pr).stats.items():
                if total>=.0005:
                    data.append((round(total*1000,2),round(own*1000,2),nc,Path(path).name,line,func))
            print("PRELOAD PROFILE",phase,attempt,ms,json.dumps(sorted(data,reverse=True)[:45]),flush=True)
            if dream:
                deadline = time.monotonic()+10
                while win.timer is not None and time.monotonic()<deadline:
                    settle(root,.03)
                assert win.timer is None and not win.errors,win.errors
            win.destroy()
            settle(root,.15)
            assert not errors,errors
    finally:
        root.destroy()


def measure(binary, phase, lang, title, coords, dpi=96):
    from ui_regular import focused, wait_for, windows, press
    from PIL import ImageGrab, ImageChops
    rows = []
    u.SetCursorPos(2,2)
    proc = subprocess.Popen([str(binary)],cwd=binary.parent)
    try:
        hwnd = wait_for(lambda:next((w for w,t,_ in windows(proc.pid) if app in t and focused(w)),None),35)
        time.sleep(.9)
        assert u.GetDpiForWindow(hwnd)==dpi
        cr,pt = W.RECT(),W.POINT()
        assert u.GetClientRect(hwnd,ctypes.byref(cr)) and u.ClientToScreen(hwnd,ctypes.byref(pt))
        width,height,x,y,w,h = coords
        assert (cr.right,cr.bottom)==(width,height),(phase,lang,cr.right,cr.bottom,coords)
        x+=pt.x
        y+=pt.y
        region = (x,y,x+w,y+h)
        for iteration in range(3):
            u.SetCursorPos(2,2)
            time.sleep(.35)
            assert focused(hwnd) and len(windows(proc.pid))==1
            initial = ImageGrab.grab(region)
            assert u.SetCursorPos(x+w//2,y+h//2)
            time.sleep(.3)
            hover = ImageChops.difference(initial,ImageGrab.grab(region)).getbbox()
            assert hover and hover[2]-hover[0]>=.7*w and hover[3]-hover[1]>=.65*h, (phase,lang,hover,coords)
            assert focused(hwnd)
            t = time.perf_counter()
            u.mouse_event(2,0,0,0,0)
            time.sleep(.045)
            u.mouse_event(4,0,0,0,0)
            u.SetCursorPos(2,2)
            def opened():
                others=[(a,b) for a,b,_ in windows(proc.pid) if a!=hwnd and b]
                assert len(others)<=1 and all(b==title for _,b in others), others
                return next((a for a,_ in others if focused(a)),None)
            dialog = wait_for(opened,6)
            elapsed = round(1000*(time.perf_counter()-t),1)
            time.sleep(.45)
            assert opened()==dialog and press(dialog,27)
            wait_for(lambda:not u.IsWindowVisible(dialog) and focused(hwnd))
            rows.append(elapsed)
            print("MODEL CLICK",phase,lang,iteration,elapsed,flush=True)
    finally:
        for hw,_,_ in windows(proc.pid):
            u.PostMessageW(hw,16,0,0)
        try:
            proc.wait(8)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            raise
        assert proc.returncode==0
    return rows


def compare_development():
    """Compare two unchanged layouts in one desktop session at all real DPIs."""
    old = json.loads(Path("reference-package/build.json").read_text(encoding="utf-8-sig"))
    for k in ("app", "repository", "mode", "platform", "version", "executable"):
        assert old[k] == build[k], k
    assert old["commit"] != build["commit"] and old["archive_sha256"] != build["archive_sha256"]
    paths = {}
    for phase, source, folder, record in (
        ("previous","reference-package","reference-app",old),
        ("candidate","ui-package","ui-unpacked",build),
    ):
        src=Path(source,record["archive"])
        assert digest(src)==record["archive_sha256"] and not Path(folder).exists()
        with zipfile.ZipFile(src) as package:
            package.extractall(folder)
        binary=Path(folder,record["executable"]).resolve()
        assert binary.is_relative_to(Path(folder).resolve()) and digest(binary)==record["exe_sha256"]
        paths[phase]=binary
        print("PAIR SOURCE",phase,record["run"],record["archive_sha256"],record["exe_sha256"],flush=True)
    os.environ["UI05_REUSE"]="1"
    sys.argv[1:]=[app,build["version"]]
    from ui_regular import CASES
    assert info()[:2]==(1920,1080)
    try:
        for dpi in (96,144,120):
            scale(dpi)
            for lang,order in (("de",("previous","candidate")),("en",("candidate","previous"))):
                size,buttons=CASES[dpi,lang]
                title="Modelle vorab laden …" if lang=="de" else "Download models …"
                for phase in order:
                    binary=paths[phase]
                    settings=binary.parent/"settings.json"
                    settings.write_text(json.dumps(dict(language=lang,schema_version=2)))
                    rows=measure(binary,phase,lang,title,[*size,*buttons[title]],dpi)
                    assert len(rows)==3
                    print("PAIR MS",dpi,lang,phase,json.dumps(rows),flush=True)
        assert digest(paths["previous"])==old["exe_sha256"]
        assert digest(paths["candidate"])==build["exe_sha256"]
    finally:
        scale(96)


def run():
    spec = json.loads(Path("inventory-spec.json").read_text(encoding="utf-8"))
    assert app==spec["app"]
    paths = {}
    for phase in ("previous","candidate"):
        (filename,expected), = spec[phase]["files"]
        src = Path(filename) if phase=="previous" else Path("ui-package",Path(filename).name)
        assert digest(src)==expected
        folder = Path("ui-unpacked" if phase=="candidate" else "reference-app").resolve()
        assert not folder.exists()
        with zipfile.ZipFile(src) as package:
            package.extractall(folder)
        binary, = [p for p in folder.rglob(app+".exe") if "_internal" not in p.parts]
        sha = digest(binary)
        if phase=="candidate":
            assert sha==build["exe_sha256"] and binary==folder/build["executable"]
        print("PRELOAD SOURCE",phase,expected,sha,flush=True)
        paths[phase]=(binary,sha)
    os.environ["UI05_REUSE"]="1"
    sys.argv[1:]=[app,build["version"]]
    scale(96)
    assert info()[:2]==(1920,1080)
    for lang,order in (("de",("previous","candidate")),("en",("candidate","previous"))):
        for phase in order:
            binary,sha = paths[phase]
            settings = binary.parent/"settings.json"
            profile = json.dumps(dict(language=lang,schema_version=2))
            settings.write_text(profile)
            subprocess.run([sys.executable,"-B","-u",__file__,str(binary),lang,phase],check=True,timeout=60)
            title,coords = json.loads(Path("control.json").read_text())
            settings.write_text(profile)
            rows = measure(binary,phase,lang,title,coords)
            assert digest(binary)==sha and len(rows)==3
            print("MODEL SUMMARY",phase,lang,statistics.median(rows),max(rows),sha,flush=True)


if __name__=="__main__":
    if sys.argv[1:]==["--pair"]:
        compare_development()
    elif len(sys.argv)==4:
        instrument(Path(sys.argv[1]),sys.argv[2],sys.argv[3])
    else:
        run()
