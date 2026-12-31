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

from ui_evidence import describe
import sys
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


def benchmark(binary, dpi=96, fresh=False):
    settings = binary.parent/"settings.json"
    assert settings.parent == binary.parent
    if fresh:
        settings.unlink(missing_ok=True)
    else:
        settings.write_text(json.dumps(dict(language="de",schema_version=2)),encoding="utf-8")
    u.SetCursorPos(4,4)
    start = time.monotonic()
    proc = subprocess.Popen([str(binary)],cwd=binary.parent)
    try:
        process = psutil.Process(proc.pid)
        if replay:
            from startup_timeline import LoadTimeline
            timeline = LoadTimeline(proc,start)
        def observe():
            if proc.poll() is not None:
                raise AssertionError(("early exit", proc.returncode))
            if replay:
                timeline.poll()
            return next((w for w in windows(proc.pid) if APP in w[1]),None)
        hwnd,title,_ = wait(observe,40)
        state = sample(hwnd,start)
        assert monitor(hwnd) == dpi and u.GetDpiForWindow(hwnd)==dpi
        assert all(state[field] for field in ("foreground","active","focus","enabled","responded")),state
        if replay:
            print("LOAD TIMELINE",binary.name,binary==exe,dpi,json.dumps(timeline.times),state,flush=True)
        time.sleep(3)
        assert u.GetForegroundWindow()==hwnd
        row = dict(dpi=dpi, fresh=fresh, title=title,exe=digest(binary),first=state,dialogs=[],close=[],rss=[],idle=[],resize=[])
        if replay:
            row["loaded_by"] = timeline.times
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
            assert caption in (HELP[APP] if fresh else HELP[APP][:1]), caption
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
        if dpi==96:
            original = box(hwnd)
            for action in (3,9,3,9):
                t = time.monotonic()
                u.ShowWindowAsync(hwnd,action)
                wait(lambda: bool(u.IsZoomed(hwnd))==(action==3) and (box(hwnd)==original)==(action==9))
                assert sample(hwnd,t)["responded"]
                row["resize"].append(round(time.monotonic()-t,3))
                time.sleep(.45)
        row["summary_ms"] = {k:[round(1000*median(row[k])), round(1000*max(row[k]))]
                             for k in ("dialogs","close","resize") if row[k]}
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


# Retests are explicitly separate from the current build. A retest never
# certifies the current revision or replaces its fail-fast startup assessment.
replay = len(sys.argv)>3 and sys.argv[3]=="--repeat"
if replay:
    import os
    run, expected = sys.argv[4:]
    BUILD = json.loads(archive.with_name("build.json").read_text(encoding="utf-8"))
    identity = {k:BUILD[k] for k in ("app","version","mode","platform","repository","commit","run","attempt")}
    assert BUILD==describe(archive,identity)
    assert BUILD["archive_sha256"]==expected and BUILD["exe_sha256"]==sha
    assert BUILD["run"]==run and BUILD["repository"]==os.environ["GITHUB_REPOSITORY"]
    assert BUILD["app"]==APP and BUILD["version"]==VERSION and BUILD["platform"]=="Windows_x64"
    print("RETEST ONLY",BUILD,flush=True)
else:
    BUILD=checked(archive,APP,VERSION,sha)
assert BUILD["mode"]=="regular"
previous = Path("reference.zip")
assert digest(previous)==REFERENCE
folder = Path("reference-app").resolve()
assert not folder.exists()
with zipfile.ZipFile(previous) as z:
    z.extractall(folder)
prior, = [f for f in folder.rglob(APP+".exe") if "_internal" not in f.parts]
scale(96)
results = {"build":BUILD,"reference_sha256":REFERENCE}
if replay:
    cases = [("candidate",exe),("released",prior)]
    results["rounds"]=[]
    try:
        # First use, reversed order and repeated launches on the same desktop.
        for dpi,reverse in ((144,False),(120,True),(96,False),(96,True),(144,True),(96,False)):
            scale(dpi)
            for label,binary in (cases[::-1] if reverse else cases):
                measurement=benchmark(binary,dpi,fresh=True)
                results["rounds"].append(dict(name=label,observation=measurement))
                (out/"repeat.json").write_text(json.dumps(results,indent=2))
    finally:
        scale(96)
else:
    for label, binary in (("released",prior),("candidate",exe)):
        results[label] = benchmark(binary)
        (out/"resources.json").write_text(json.dumps(results,indent=2))
assert digest(exe)==sha and digest(archive)==BUILD["archive_sha256"]
