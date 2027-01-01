"""Observe passive paint and immediate Tab in separate starts of a regular ZIP."""
import ctypes as ct
from ctypes import wintypes as wt
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic, perf_counter, sleep
import traceback

from PIL import ImageChops, ImageGrab
from ui_evidence import check_speed, check_window, digest, assess_startup, ROUNDS

# Use the tested program's own DPI and window helpers, also when called remotely.
sys.path.insert(0, str(Path("tests").resolve()))
build = json.loads(Path("ui-package/build.json").read_text(encoding="utf-8-sig"))
sys.argv[1:] = [build["app"], build["version"]]
from ui_windows import APP, exe, info, monitor, out, scale, sha, u, windows
from ui_ready import sample
from ui_review import box

assert __debug__ and not os.getenv("UI04_TEST_EXE") and not os.getenv("GH_TOKEN")
assert build["mode"] == "regular" and sha == build["exe_sha256"]
assert exe == Path("ui-unpacked", build["executable"]).resolve()
reference = json.loads(Path("tests/ui_reference.json").read_text(encoding="utf-8"))
assert reference["app"] == APP
settings = exe.parent / "settings.json"
if APP == "DiaDoris":
    settings = Path(os.environ["LOCALAPPDATA"], "StereoTools", APP, "settings.json")
    settings.parent.mkdir(parents=True, exist_ok=True)


def cpu_ms(process):
    # GetProcessTimes returns kernel and user execution time in 100 ns units.
    created, exited, kernel, user = (wt.FILETIME() for _ in range(4))
    if not ct.windll.kernel32.GetProcessTimes(
            wt.HANDLE(process._handle), ct.byref(created), ct.byref(exited),
            ct.byref(kernel), ct.byref(user)):
        raise ct.WinError()
    ticks = sum((t.dwHighDateTime << 32) | t.dwLowDateTime for t in (kernel, user))
    return round(ticks / 10_000, 2)


def measure(row, active):
    u.SetCursorPos(4, 4)
    start = monotonic()
    process = subprocess.Popen([str(exe)], cwd=exe.parent)
    try:
        row["spawn_ms"] = round(1000*(monotonic()-start), 2)
        while not (visible := windows(process.pid)):
            assert monotonic() - start < 20 and process.poll() is None, "No initial window"
            sleep(.01)
        hwnd, title, _ = visible[-1]
        bounds = box(hwnd)
        row["visible"] = [[round(monotonic() - start, 3), title, bounds]]
        row["first"] = sample(hwnd, start)
        row["first_cpu_ms"] = cpu_ms(process)
        assert len(visible) == 1 and title and row["first"]["foreground"]
        assert monitor(hwnd) == u.GetDpiForWindow(hwnd) == row["target"]
        assert bounds[2] - bounds[0] > 300 and bounds[3] - bounds[1] > 200
        capture = perf_counter()
        base = ImageGrab.grab(bbox=tuple(bounds))
        row["base_capture_ms"] = round(1000*(perf_counter()-capture), 2)
        if active:
            assert u.GetForegroundWindow() == hwnd
            captures = row["captures_ms"] = []
            prior = cpu_ms(process)
            key_down = perf_counter()
            sent = monotonic()
            row["sent"] = round(sent - start, 3)
            u.keybd_event(9, 0, 0, 0)
            try:
                sleep(.025)
            finally:
                u.keybd_event(9, 0, 2, 0)
            row["key_release_ms"] = round(1000*(perf_counter()-key_down), 2)
            while monotonic() - sent < 1:
                assert u.GetForegroundWindow() == hwnd and box(hwnd) == bounds
                capture = perf_counter()
                image = ImageGrab.grab(bbox=tuple(bounds))
                seen = monotonic()
                # Record both ends of the sampling interval. Keep the original
                # key-down to visible-change measurement as the acceptance gate.
                captures.append([round(1000*(t-key_down), 2) for t in (capture, perf_counter())])
                diff = ImageChops.difference(base, image).getbbox()
                if diff:
                    row["tab_cpu_ms"] = round(cpu_ms(process)-prior, 2)
                    row.update(response=round(seen-start, 3), tab_seconds=round(seen-sent, 3),
                               changed=diff)
                    break
                sleep(.01)
            assert row.get("tab_seconds"), "No visible response to immediate Tab"
        else:
            # Compare each sample with the final frame, including late preview paint.
            last = base.tobytes()
            row["complete"] = round(monotonic()-start, 3)
            row["updates"] = 0
            until = monotonic() + 2.6
            while monotonic() < until:
                sleep(.03)
                assert u.GetForegroundWindow() == hwnd and box(hwnd) == bounds
                image = ImageGrab.grab(bbox=tuple(bounds))
                seen = monotonic()
                pixels = image.tobytes()
                if pixels != last:
                    row.update(complete=round(seen-start, 3), updates=row["updates"]+1)
                    last = pixels
            row["paint_delta"] = ImageChops.difference(base, image).getbbox()
            assert monotonic() - start - row["complete"] >= .35, "Frame still changing"
        row["settled"] = sample(hwnd, start)
        assert box(hwnd) == bounds and len(windows(process.pid)) == 1
        assert all(row[t][k] for t in ("first", "settled")
                   for k in ("foreground", "focus", "active", "enabled", "responded"))
        if active:
            check_speed(row)
        else:
            check_window(row)
    finally:
        for win, _, _ in windows(process.pid):
            u.PostMessageW(win, 16, 0, 0)
        try:
            process.wait(6)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        row["exit"] = process.returncode
        assert process.returncode == 0


def run():
    rows = []
    try:
        for active, order in ((False, (96, 120, 144)), (True, (120, 144, 96))):
            protocol = 'immediate' if active else 'passive'
            series = []
            for name in ROUNDS:
                records = []
                series.append(records)
                for dpi in order:
                    scale(dpi)
                    assert info()[:2] == (1920, 1080)
                    settings.unlink(missing_ok=True)
                    for i in (0, 1):
                        if i and APP in ("Freeda", "AnaChroma"):
                            settings.write_text('{"language":"en","schema_version":2}', encoding="utf-8")
                        row = dict(target=dpi, iteration=i, immediate=active, existing=settings.exists(),
                                   round=name, exe_sha256=sha)
                        records.append(row)
                        rows.append(row)
                        try:
                            assert row["existing"] == bool(i)
                            measure(row, active)
                        except Exception:
                            row["error"] = traceback.format_exc()
                            raise
                        finally:
                            print("EARLY", json.dumps(row), flush=True)
                            (out / "early-start.json").write_text(
                                json.dumps(dict(build=build, rows=rows), indent=2), encoding="utf-8")
            assess_startup(out, series, reference, build, protocol, order)
    finally:
        scale(96)
    assert digest(exe) == sha and len(rows) == 12 * len(ROUNDS)


if __name__ == "__main__":
    run()
