"""Measure the released and candidate programs on the same disposable desktop."""
from statistics import median
import psutil
from ui_windows import APP, VERSION, archive, exe, sha, out, scale, monitor, windows, u
from ui_evidence import checked, digest
from ui_ready import sample
from ui_review import box
from ui_actions import HELP
from pathlib import Path
import json
import subprocess
import time
import zipfile

BUILD = checked(archive,APP,VERSION,sha)
assert BUILD["mode"] == "regular"
REFERENCE = '37db864a2a6d96db5c5cfe4b4f8216372f107e7cac8202e286956115cd6698c5'


def wait(f, timeout=5):
    deadline = time.monotonic()+timeout
    while time.monotonic()<deadline:
        if result := f():
            return result
        time.sleep(.015)
    raise TimeoutError(f.__name__)


def key(hwnd, code):
    assert u.GetForegroundWindow() == hwnd
    u.keybd_event(code,0,0,0)
    time.sleep(.03)
    u.keybd_event(code,0,2,0)


def benchmark(binary):
    settings = binary.parent/"settings.json"
    assert settings.parent == binary.parent
    settings.write_text(json.dumps(dict(language="de",schema_version=2)),encoding="utf-8")
    u.SetCursorPos(4,4)
    start = time.monotonic()
    proc = subprocess.Popen([str(binary)],cwd=binary.parent)
    try:
        process = psutil.Process(proc.pid)
        hwnd,title,_ = wait(lambda: next((w for w in windows(proc.pid) if APP in w[1]),None),40)
        state = sample(hwnd,start)
        assert monitor(hwnd) == 96
        time.sleep(3)
        assert u.GetForegroundWindow()==hwnd
        row = dict(title=title,exe=digest(binary),first=state,dialogs=[],close=[],rss=[],idle=[],resize=[])
        def idle():
            row["idle"].append(process.cpu_percent(interval=2))
            row["rss"].append(process.memory_info().rss)
        def children():
            return [w for w in windows(proc.pid) if w[0]!=hwnd and w[1]]
        idle()
        for i in range(6):
            t = time.monotonic()
            key(hwnd,112)
            def opened():
                views = children()
                assert len(views)<=1
                return views[0] if views and u.GetForegroundWindow()==views[0][0] else None
            dh,caption,_ = wait(opened)
            assert caption == HELP[APP][0], caption
            assert sample(dh,t)["responded"]
            row["dialogs"].append(round(time.monotonic()-t,3))
            time.sleep(.35)
            t = time.monotonic()
            key(dh,27)
            wait(lambda: not children() and u.GetForegroundWindow()==hwnd)
            row["close"].append(round(time.monotonic()-t,3))
            time.sleep(.3)
            if i in (1,5):
                idle()
        original = box(hwnd)
        for action in (3,9,3,9):
            t = time.monotonic()
            u.ShowWindowAsync(hwnd,action)
            wait(lambda: bool(u.IsZoomed(hwnd))==(action==3) and (box(hwnd)==original)==(action==9))
            assert sample(hwnd,t)["responded"]
            row["resize"].append(round(time.monotonic()-t,3))
            time.sleep(.45)
        row["summary_ms"] = {k:[round(1000*median(row[k])), round(1000*max(row[k]))]
                             for k in ("dialogs","close","resize")}
        print("RESOURCES",json.dumps(row),flush=True)
        return row
    finally:
        for hw,_,_ in windows(proc.pid):
            u.PostMessageW(hw,16,0,0)
        try:
            proc.wait(12)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        assert proc.returncode==0


previous = Path("reference.zip")
assert digest(previous)==REFERENCE
folder = Path("reference-app").resolve()
assert not folder.exists()
with zipfile.ZipFile(previous) as z:
    z.extractall(folder)
prior, = [f for f in folder.rglob(APP+".exe") if "_internal" not in f.parts]
scale(96)
results = {"build":BUILD,"reference_sha256":REFERENCE}
for label, binary in (("released",prior),("candidate",exe)):
    results[label] = benchmark(binary)
    (out/"resources.json").write_text(json.dumps(results,indent=2))
assert digest(exe)==sha and digest(archive)==BUILD["archive_sha256"]
