"""Time actual input on a disposable 150% desktop after the launch checks."""
import ctypes as c
from ctypes import wintypes as W
import json
import os
import statistics
import subprocess
from time import monotonic, sleep

from PIL import ImageGrab, ImageChops

# The preceding step unpacked these exact files. Recheck the EXE on import.
os.environ["UI05_REUSE"] = "1"
from early_start import APP, build, digest, exe, info, scale, settings, sha, u, windows
from ui_regular import CASES, HELP, focused, required_dialogs, wait_for
from ui_windows import press


def origin(hwnd):
    rect, pt = W.RECT(), W.POINT()
    assert u.GetClientRect(hwnd, c.byref(rect)) and u.ClientToScreen(hwnd, c.byref(pt))
    return pt.x, pt.y, rect.right, rect.bottom


def changed(before, region, width, height):
    box = ImageChops.difference(before, ImageGrab.grab(region)).getbbox()
    return box and box[2]-box[0] >= width and box[3]-box[1] >= height


def record(row, key, start):
    row[key] = round((monotonic()-start)*1000, 1)


SETTINGS = APP in ("SplatTricia", "DepthTricia")


def scroll(hwnd, sidebar, row):
    left, top, w, h = origin(hwnd)
    assert focused(hwnd)
    if SETTINGS:
        target = (left+105, top+255)
        region = (left+44, top+208, left+580, top+530)
        anchors = [(left+20, top+10, left+w-20, top+90),
                   (left+20, top+h-85, left+w-20, top+h-8)]
        fixed = [ImageGrab.grab(area) for area in anchors]
    elif sidebar:
        # Exclude the photo, fixed status, taskbar and the scrollbar itself.
        target = (left+142, top+188)
        region = (left+40, top+155, left+385, top+490)
    else:
        target = (left+w//4, top+175)
        region = (left+48, top+95, left+w//2, top+408)
    assert region[2] < left+w and region[3] < top+h
    assert u.SetCursorPos(*target)
    sleep(.4)
    before = ImageGrab.grab(region)
    sleep(.1)
    assert not changed(before, region, 40, 25), "list still painting before scroll"
    start = monotonic()
    u.mouse_event(0x0800, 0, 0, -120, 0)
    wait_for(lambda: changed(before, region, 40, 25), 2)
    record(row, "down", start)
    sleep(.3)
    assert focused(hwnd) and changed(before, region, 40, 25), "no sustained list change"
    if SETTINGS:
        for area, image in zip(anchors, fixed):
            assert not ImageChops.difference(image, ImageGrab.grab(area)).getbbox(), area
    start = monotonic()
    u.mouse_event(0x0800, 0, 0, 120, 0)
    wait_for(lambda: not ImageChops.difference(before, ImageGrab.grab(region)).getbbox(), 2)
    record(row, "up", start)
    sleep(.25)
    assert focused(hwnd) and not ImageChops.difference(before, ImageGrab.grab(region)).getbbox()


def measure(lang, rows):
    sidebar = APP in ("StereoFine", "AnaChroma", "Freeda")
    if SETTINGS:
        title = "settings"
    elif sidebar:
        index = ("de", "en").index(lang)
        label = ("F1 · Bedienhilfe", "F1 · Controls")[index]
        title = HELP[APP][index]
    else:
        assert APP in ("Dreamhild", "RestoRenate")
        label = "Modelle vorab laden …" if lang == "de" else "Download models …"
        title = required_dialogs(APP, lang)[label]
    if not SETTINGS:
        size, buttons = CASES[144, lang]
    settings.write_text(json.dumps(dict(language=lang, schema_version=2)), encoding="utf-8")
    u.SetCursorPos(4, 4)
    proc = subprocess.Popen([str(exe)], cwd=exe.parent)
    try:
        main = wait_for(lambda: next((hw for hw, name, _ in windows(proc.pid)
                                      if APP.lower() in name.lower() and focused(hw)), None), 30)
        sleep(1)
        left, top, w, h = origin(main)
        work = W.RECT()
        assert u.SystemParametersInfoW(48, 0, c.byref(work), 0)
        dpi = u.GetDpiForWindow(main)
        if SETTINGS:
            assert dpi == 144 and w > 600 and h > 700
            assert work.left <= left and work.top <= top and left+w <= work.right and top+h <= work.bottom
            # Let the background runtime and device checks finish before
            # comparing the pinned header and footer pixel for pixel.
            sleep(5)
            for attempt in range(2):
                row = dict(app=APP, language=lang, iteration=attempt, title=title, exe=sha)
                scroll(main, False, row)
                assert origin(main) == (left, top, w, h) and len(windows(proc.pid)) == 1
                print("POINTER", json.dumps(row), flush=True)
                rows.append(row)
            return
        print("POINTER GEOMETRY", APP, lang, "dpi", dpi, "work", list((work.left, work.top,
              work.right, work.bottom)), "client", [left, top, w, h], "reference", size, flush=True)
        assert dpi == 144 and w == size[0]
        assert work.left <= left and work.top <= top and left+w <= work.right and top+h <= work.bottom
        # Both CTk controls are bottom anchored. The reference taskbar is
        # 72 physical pixels. A different work area must account for the
        # *entire* height difference; never translate by an arbitrary delta.
        offset = 0
        if APP in ("AnaChroma", "Freeda"):
            offset = work.bottom - work.top - 1008
        assert h == size[1] + offset, (h, size, offset)
        initial = origin(main)
        x, y, w, h = buttons[label]
        y += offset
        x, y = left+x, top+y
        region = (x, y, x+w, y+h)
        def opened():
            other = [(hw, name) for hw, name, _ in windows(proc.pid) if hw != main and name]
            assert len(other) <= 1, other
            return next((hw for hw, name in other if title == name and focused(hw)), None)
        for attempt in range(2):
            row = dict(app=APP, language=lang, iteration=attempt, title=title, exe=sha)
            if sidebar:
                scroll(main, True, row)
            assert u.SetCursorPos(4, 4)
            sleep(.35)
            assert focused(main) and len(windows(proc.pid)) == 1
            before = ImageGrab.grab(region)
            start = monotonic()
            assert u.SetCursorPos(x+w//2, y+h//2)
            wait_for(lambda: changed(before, region, .75*w, .7*h), 2)
            record(row, "hover", start)
            sleep(.2)
            assert focused(main)
            start = monotonic()
            u.mouse_event(2, 0, 0, 0, 0)
            sleep(.045)
            u.mouse_event(4, 0, 0, 0, 0)
            dialog = wait_for(opened, 5)
            record(row, "click", start)
            # A stationary pointer may now be over a model hint (550 ms).
            # Verify it cannot take focus and disappears on pointer leave.
            sleep(.6)
            if not sidebar:
                assert focused(dialog)
                extra = [(hw, name, rect) for hw, name, rect in windows(proc.pid)
                         if hw not in (main, dialog)]
                for hw, name, rect in extra:
                    style = u.GetWindowLongW(hw, -16) & 0xffffffff
                    print("POINTER POPUP", hw, name, rect, hex(style), flush=True)
                    assert style & 0x80000000 and not style & 0x00c00000, extra
                assert len(extra) <= 1, extra
                assert u.SetCursorPos(4, 4)
                wait_for(lambda: all(not u.IsWindow(hw) for hw, _, _ in extra), 1)
            assert opened() == dialog
            if not sidebar:
                scroll(dialog, False, row)
            assert press(dialog, 27)
            wait_for(lambda: not u.IsWindowVisible(dialog) and focused(main))
            sleep(.2)
            assert len(windows(proc.pid)) == 1 and focused(main)
            assert origin(main) == initial
            print("POINTER", json.dumps(row), flush=True)
            rows.append(row)
    finally:
        for hw, _, _ in windows(proc.pid):
            u.PostMessageW(hw, 16, 0, 0)
        try:
            proc.wait(8)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            raise
        assert proc.returncode == 0


if __name__ == "__main__":
    results = []
    try:
        scale(144)
        assert __debug__ and info()[:2] == (1920,1080)
        for language in ("de", "en"):
            measure(language, results)
    finally:
        scale(96)
    assert len(results) == 4 and digest(exe) == sha == build["exe_sha256"]
    keys = ("down", "up") if SETTINGS else ("down", "up", "hover", "click")
    for key in keys:
        series = [row[key] for row in results]
        print("INPUT MS", key, statistics.median(series), max(series))
