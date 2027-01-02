"""Measure four states in disposable windows loaded from the verified Windows archive."""
import base64
from io import BytesIO
import json
import tkinter as tk

from PIL import Image, ImageGrab

from keyboard_navigation import settle, u, visible


def bounds(w):
    return (w.winfo_rootx(), w.winfo_rooty(), w.winfo_width(), w.winfo_height())


def tips(image):
    """Capture just the four corners, without field contents or other windows."""
    width, height = image.size
    assert min(width, height) >= 16
    tile = Image.new("RGB", (32, 8))
    for i, (x, y) in enumerate(((0, 0), (width-8, 0), (0, height-8), (width-8, height-8))):
        tile.paste(image.crop((x, y, x+8, y+8)), (8*i, 0))
    return tile


def geometry(widget, canvas, target):
    # An editable combo places its native entry above the canvas. They
    # share a parent, which must own all nine points, including the text.
    visible(widget)
    x, y, width, height = bounds(canvas)
    hits = []
    for dx in (0, width//2, width-1):
        for dy in (0, height//2, height-1):
            w = widget.winfo_containing(x+dx, y+dy)
            assert w is widget or str(w).startswith(str(widget)+"."), (widget, dx, dy, w)
            hits.append(str(w))
    return (bounds(widget), bounds(canvas), bounds(target)), hits


def check_states(widget, target, label, radius, *, configure=None, neutral=None):
    """Drive native hover and Tk focus, then disable the same widget in isolation."""
    top = widget.winfo_toplevel()
    canvas = widget._canvas
    previous = top.focus_get()
    assert widget.cget("state") == "normal", (label, widget.cget("state"))
    value = widget.get()
    apply = configure or (lambda w, state: w.configure(state=state))
    u.SetCursorPos(2, 2)
    tk.Misc.focus_set(top)
    settle(top, .12)
    initial = geometry(widget, canvas, target)
    x, y, width, height = bounds(canvas)
    capture = Image.new("RGB", (32, 32))
    try:
        for index, state in enumerate(("idle", "hover", "focus", "disabled")):
            if state == "hover":
                assert u.SetCursorPos(x+width-5, y+height//2)
            if state == "focus":
                u.SetCursorPos(2, 2)
                # Tk on Windows may not deliver Leave synchronously when
                # the pointer moves off the application. Confirm the state
                # again over a separate control in the same dialog.
                settle(top, .28)
                if radius == 2:
                    outside = widget._over
                    assert neutral is not None and neutral.winfo_toplevel() is top
                    a, b, w, h = bounds(neutral)
                    assert u.SetCursorPos(a+w//2, b+h//2)
                    settle(top, .12)
                    print("CHECKBOX LEAVE", label, outside, widget._over, flush=True)
                # Enter keyboard mode through an actual traversal before
                # positioning the focus for the isolated geometry capture.
                tk.Misc.focus_force(top)
                settle(top)
                tk.Misc.event_generate(top, "<Tab>")
                settle(top)
                tk.Misc.focus_set(target)
            if state == "disabled":
                tk.Misc.focus_set(top)
                settle(top)
                apply(widget, "disabled")
            settle(top, .09)
            assert (top.focus_get() is target) == (state == "focus"), (label, state, top.focus_get())
            assert widget.cget("state") == ("disabled" if state == "disabled" else "normal")
            assert widget.cget("corner_radius") == radius
            assert geometry(widget, canvas, target) == initial, (label, state, initial, geometry(widget, canvas, target))
            assert widget.get() == value, (label, state)
            if radius == 2:
                assert widget._over == (state == "hover"), (label, state, widget._over)
                if state == "focus":
                    assert widget._focused and (canvas.find_withtag("check_focus") or
                                                canvas.find_withtag("key_edge")), label
            if state == "hover":
                px, py = widget.winfo_pointerxy()
                assert x <= px < x+width and y <= py < y+height, (label, px, py)
            image = ImageGrab.grab(bbox=(x, y, x+width, y+height))
            capture.paste(tips(image), (0, 8*index))
    finally:
        u.SetCursorPos(2, 2)
        apply(widget, "normal")
        settle(top, .05)
        if previous is not None:
            tk.Misc.focus_set(previous)
        settle(top, .05)
    assert widget.get() == value and widget.cget("state") == "normal"
    buffer = BytesIO()
    capture.save(buffer, format="PNG")
    print("CONTROL STATES", label, json.dumps(initial[0], separators=(",", ":")),
          base64.b64encode(buffer.getvalue()).decode("ascii"), flush=True)
