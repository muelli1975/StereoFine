"""Exercise focus traversal and normal exit in an already measured desktop window."""
import json
import os
import sys
import time

import numpy as np
from PIL import ImageGrab


def exercise(proc, pid, bounds, windows, out):
    x, y, width, height = bounds
    mac = sys.platform == "darwin"

    def visible():
        return any(owner == pid and rect == bounds for owner, _, _, rect in windows())

    if mac:
        import Quartz as q
        assert pid and q.CGPreflightPostEventAccess(), "Cannot post events to the app"

        def tab(reverse):
            for down in (True, False):
                event = q.CGEventCreateKeyboardEvent(None, 48, down)
                q.CGEventSetFlags(event, q.kCGEventFlagMaskShift if reverse else 0)
                q.CGEventPostToPid(pid, event)
                time.sleep(.06)

        def close():
            point = (x+14, y+14)
            for kind in (q.kCGEventMouseMoved, q.kCGEventLeftMouseDown, q.kCGEventLeftMouseUp):
                front = next(owner for owner, _, _, (a,b,w,h) in windows()
                             if a <= point[0] < a+w and b <= point[1] < b+h)
                assert front == pid
                event = q.CGEventCreateMouseEvent(None, kind, point, q.kCGMouseButtonLeft)
                q.CGEventSetIntegerValueField(event, q.kCGMouseEventClickState, 1)
                q.CGEventPost(q.kCGHIDEventTap, event)
                time.sleep(.12)
    else:
        from Xlib import X, XK, display, protocol
        from Xlib.ext import xtest
        d = display.Display()
        root = d.screen().root

        def active():
            return int(root.get_full_property(d.intern_atom("_NET_ACTIVE_WINDOW"), 0).value[0])

        handle = d.create_resource_object("window", active())
        point = root.translate_coords(handle, 0, 0)
        geom = handle.get_geometry()
        assert (point.x, point.y, geom.width, geom.height) == bounds

        def key(symbol, down):
            code = d.keysym_to_keycode(XK.string_to_keysym(symbol))
            xtest.fake_input(d, X.KeyPress if down else X.KeyRelease, code)
            d.sync()

        def tab(reverse):
            assert active() == handle.id
            if reverse:
                key("Shift_L", True)
            try:
                key("Tab", True)
                time.sleep(.06)
                key("Tab", False)
            finally:
                if reverse:
                    key("Shift_L", False)

        def close():
            handle.send_event(protocol.event.ClientMessage(
                window=handle, client_type=d.intern_atom("WM_PROTOCOLS"),
                data=(32, [d.intern_atom("WM_DELETE_WINDOW"), X.CurrentTime, 0, 0, 0])))
            d.sync()

    def frame(name):
        time.sleep(.45)
        assert visible(), "Window changed during focus check"
        screen = ImageGrab.grab().convert("RGB")
        if mac:
            size = q.CGDisplayBounds(q.CGMainDisplayID()).size
            screen = screen.resize((int(size.width), int(size.height)))
        panel = screen.crop((x, y, x+width, y+height))
        panel.save(out / (name + ".png"))
        return np.asarray(panel, dtype=np.int16)

    def diff(a, b):
        return np.max(np.abs(a-b), axis=2) > 28

    assert visible()
    if os.getenv("APP") == "AnaChroma":
        # The example anaglyph is computed asynchronously. Measure readiness
        # separately so its appearance cannot count as a Tab highlight.
        start = time.monotonic()
        previous = None
        while True:
            current = frame("preview-before-tab")
            panel = current[height//4:height*4//5, width//2:width*9//10]
            lit = float(np.mean(np.max(panel,axis=2)>28))
            fraction = float(np.mean(diff(previous,current))) if previous is not None else 1.
            elapsed = time.monotonic()-start
            print("PREVIEW BEFORE TAB", round(elapsed,3), round(lit,4), round(fraction,5), flush=True)
            if lit > .20 and fraction < .001:
                break
            assert elapsed < 8, "Example image remained blank or unstable"
            previous = current
    tab(False)
    first = frame("first-control")
    tab(False)
    second = frame("second-control")
    tab(True)
    restored = frame("previous-control")
    moved = diff(first, second)
    returned = moved & ~diff(first, restored) & diff(second, restored)
    rows, cols = np.where(returned)
    proof = dict(changed=int(moved.sum()), restored=len(rows),
                 rows=len(np.unique(rows)), columns=len(np.unique(cols)))
    print("FOCUS TRAVERSAL", proof, flush=True)
    # Ignore blinking carets and isolated pixels. Require a reversible change
    # spanning a control in both dimensions, inside the measured window.
    assert proof["restored"] >= 45 and proof["rows"] >= 8 and proof["columns"] >= 10
    assert proof["restored"] >= .65 * proof["changed"]
    assert visible() and proc.poll() is None
    close()
    proof["exit"] = proc.wait(timeout=12)
    deadline = time.monotonic() + 2
    while visible() and time.monotonic() < deadline:
        time.sleep(.05)
    assert proof["exit"] == 0 and not visible()
    (out / "session.json").write_text(json.dumps(proof), encoding="utf-8")
    print("NATIVE CLOSED", out.name, json.dumps(proof), flush=True)
