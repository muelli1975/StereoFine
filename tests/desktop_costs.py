"""Measure two authenticated portable Windows packages on the same desktop.

The inventory step downloads regular archives. This process has no repository
token. Neither program is modified or imported. Timings include observation
overhead. They are not intended to replace the separate cold-start gate.
"""
import ctypes as c
from hashlib import sha256
import json
import os
from pathlib import Path
import statistics
import subprocess
import tempfile
import time
from zipfile import ZipFile

from PIL import ImageChops, ImageGrab
import psutil
import win32gui
import win32process

from ui_ready import sample

u = c.windll.user32
clock = time.monotonic
TARGETS = {
    # 96 DPI, German defaults, client coordinates. A pointer response alone
    # is insufficient. Each click needs the specified dialog and focus return.
    "TransCora": ((640, 516), "Tonoptionen"),
    "Scalerina": ((512, 179), "Modelle vorab laden …"),
    "DiaDoris": ((1414, 529), "Tastaturbefehle"),
    "DepthTricia": ((333, 192), "Einzelbild auswählen"),
    "SplatTricia": ((333, 192), "Einzelbild auswählen"),
    "Wigglinde": ((735, 80), "SBS-Bild auswählen"),
}


def digest(path):
    h = sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(2**20), b""):
            h.update(chunk)
    return h.hexdigest()


def wait_for(test, name, seconds=6):
    end = clock() + seconds
    while clock() < end:
        result = test()
        if result:
            return result
        time.sleep(.015)
    raise TimeoutError(name)


def windows(pid):
    seen = {}
    def visit(hwnd, _):
        if win32gui.IsWindowVisible(hwnd) and win32process.GetWindowThreadProcessId(hwnd)[1] == pid:
            title = win32gui.GetWindowText(hwnd)
            if title:
                seen[hwnd] = title
        return True
    win32gui.EnumWindows(visit, None)
    return seen


def ready(hwnd):
    row = sample(hwnd, clock())
    return all(row[k] for k in ("foreground", "active", "focus", "enabled", "responded"))


def elapsed(start):
    return round(1000 * (clock() - start))


def input_button(hwnd):
    """Find the upper file picker in the first column, not the folder below it."""
    x0, y0 = win32gui.ClientToScreen(hwnd, (0,0))
    boxes = set()

    def add(child, _):
        if win32gui.IsWindowVisible(child):
            x, y, right, bottom = win32gui.GetWindowRect(child)
            if 108 <= right-x <= 112 and 26 <= bottom-y <= 30:
                boxes.add((x-x0, y-y0, right-x, bottom-y))
        return True
    win32gui.EnumChildWindows(hwnd, add, None)
    print("PICKERS", sorted(boxes), flush=True)
    first = [(x+w//2,y+h//2) for x,y,w,h in boxes
             if 170 <= x <= 360 and 128 <= y <= 245]
    assert first, "no input button in first column"
    return min(first, key=lambda pair: pair[1])


def exercise(proc, app, row):
    pid = proc.pid
    def main():
        assert proc.poll() is None, proc.returncode
        return next((h for h, name in windows(pid).items() if app.lower() in name.lower()), None)
    h = wait_for(main, "main window", 60)
    wait_for(lambda: ready(h), "initial focus")
    assert u.GetDpiForWindow(h) == 96
    time.sleep(4)
    process = psutil.Process(pid)
    row["title"] = win32gui.GetWindowText(h)
    assert row["version"] in row["title"], row["title"]
    row["client"] = win32gui.GetClientRect(h)
    print("DESKTOP", row["title"], row["client"], flush=True)
    orig = win32gui.GetWindowRect(h)

    gui_thread = win32process.GetWindowThreadProcessId(h)[0]
    row["thread_ms"] = []
    def idle():
        before = {t.id:t.user_time+t.system_time for t in process.threads()}
        row["idle_percent"].append(process.cpu_percent(interval=2))
        used = {t.id:round(1000*(t.user_time+t.system_time-before.get(t.id,0)))
                for t in process.threads()}
        row["thread_ms"].append(dict(gui=used.pop(gui_thread, None),
                                     others=sorted((v for v in used.values() if v),reverse=True)))
        row["rss"].append(process.memory_info().rss)
    idle()
    for i in range(6):
        assert ready(h) and len(windows(pid)) == 1
        point, title = TARGETS[app]
        if app in ("DepthTricia", "SplatTricia"):
            point = input_button(h)
            row.setdefault("targets", []).append(point)
        assert 0 < point[0] < row["client"][2] and 0 < point[1] < row["client"][3]
        x, y = win32gui.ClientToScreen(h, point)
        region = (x-42, y-17, x+42, y+17)
        u.SetCursorPos(4, 4)
        time.sleep(.35)
        before = ImageGrab.grab(region)
        start = clock()
        u.SetCursorPos(x, y)
        def hovered():
            diff = ImageChops.difference(before, ImageGrab.grab(region)).getbbox()
            return diff and diff[2] - diff[0] >= 30 and diff[3] - diff[1] >= 12
        wait_for(hovered, "missing hover at " + str(point), 2)
        row["hover_ms"].append(elapsed(start))
        assert ready(h) and win32process.GetWindowThreadProcessId(win32gui.WindowFromPoint((x,y)))[1] == pid
        start = clock()
        u.mouse_event(2, 0, 0, 0, 0)
        time.sleep(.045)
        u.mouse_event(4, 0, 0, 0, 0)
        def opened():
            dialogs = {k:v for k,v in windows(pid).items() if k != h}
            assert len(dialogs) <= 1, dialogs
            return next((k for k,v in dialogs.items() if v == title and ready(k)), None)
        dh = wait_for(opened, title)
        row["open_ms"].append(elapsed(start))
        time.sleep(.45)
        assert opened() == dh
        start = clock()
        u.keybd_event(27, 0, 0, 0)
        time.sleep(.035)
        u.keybd_event(27, 0, 2, 0)
        wait_for(lambda: len(windows(pid)) == 1 and ready(h), "dialog close and focus return")
        row["escape_ms"].append(elapsed(start))
        if i in (1,5):
            idle()
    u.SetCursorPos(4, 4)
    for cmd in (3,9,3,9):
        start = clock()
        u.ShowWindowAsync(h, cmd)
        wait_for(lambda: bool(u.IsZoomed(h)) == (cmd == 3) and
                 (win32gui.GetWindowRect(h) == orig) == (cmd == 9) and ready(h), "maximize or restore")
        row["resize_ms"].append(elapsed(start))
        time.sleep(.45)
    if app in ("Wigglinde", "DepthTricia", "SplatTricia"):
        # Isolate short-lived work after a native file picker from sustained idle cost.
        for delay in (5, 15):
            time.sleep(delay)
            assert ready(h) and len(windows(pid)) == 1
            idle()
    row["median_max_ms"] = {k: [statistics.median(row[k]),max(row[k])]
                            for k in ("hover_ms","open_ms","escape_ms","resize_ms")}
    row["rss_growth"] = row["rss"][-1] - row["rss"][0]


def measure(app, label, source, build, row):
    with tempfile.TemporaryDirectory(dir=".") as directory:
        root = Path(directory).resolve()
        for path, checksum in source["files"]:
            assert digest(path) == checksum, path
            with ZipFile(path) as z:
                z.extractall(root)
        matches = [p for p in root.rglob("*.exe") if p.stem.lower() == app.lower() and "_internal" not in p.parts]
        assert len(matches) == 1, matches
        binary = matches[0]
        row["exe"] = digest(binary)
        if label == "candidate":
            assert row["exe"] == build["exe_sha256"] and binary == root / build["executable"]
        env = os.environ.copy()
        assert not env.get("GH_TOKEN") and not env.get("GITHUB_TOKEN")
        if app == "DiaDoris":
            local = root/"local"
            local.mkdir()
            env["LOCALAPPDATA"] = str(local)
        u.SetCursorPos(4,4)
        proc = subprocess.Popen([str(binary)], cwd=binary.parent, env=env)
        try:
            exercise(proc, app, row)
        except Exception:
            print("WINDOWS", windows(proc.pid), flush=True)
            raise
        finally:
            for h in windows(proc.pid):
                u.PostMessageW(h, 16, 0, 0)
            try:
                proc.wait(12)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            row["exit"] = proc.returncode
        assert row["exit"] == 0 and digest(binary) == row["exe"]


def run():
    assert __debug__
    u.SetProcessDPIAware()
    assert (u.GetSystemMetrics(0), u.GetSystemMetrics(1)) == (1920,1080)
    spec = json.loads(Path("inventory-spec.json").read_text(encoding="utf-8"))
    app = spec["app"]
    build = json.loads(Path("current/build.json").read_text(encoding="utf-8-sig"))
    assert app in TARGETS and app == build["app"] and build["mode"] == "regular"
    rows = []
    result = dict(spec=spec, build=build, measurements=rows)
    failed = []
    for label in ("previous", "candidate"):
        version = spec[label]["version"] if label == "previous" else build["version"]
        row = dict(label=label,version=version,hover_ms=[],open_ms=[],escape_ms=[],resize_ms=[],idle_percent=[],rss=[])
        rows.append(row)
        try:
            measure(app, label, spec[label], build, row)
        except Exception:
            import traceback
            row["error"] = traceback.format_exc()
            failed.append(label)
        print("RESPONSE", json.dumps(row), flush=True)
        Path("desktop-costs.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    assert not failed, failed


if __name__ == "__main__":
    run()
