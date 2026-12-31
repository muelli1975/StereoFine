"""Common Windows key dispatch, focus visibility and reversible Tk traversal."""
import ctypes
import os
import time
import tkinter as tk

u = ctypes.windll.user32


def controls(parent):
    for child in parent.winfo_children():
        if child.winfo_toplevel() is parent.winfo_toplevel() and child.winfo_viewable():
            yield child
            yield from controls(child)


def settle(root, seconds=.025):
    end = time.monotonic()+seconds
    while True:
        root.update()
        if time.monotonic() >= end:
            return
        time.sleep(.003)


def key(root, symbol, shift=False):
    target = root.focus_get()
    assert target is not None
    if symbol == "KP_Enter":
        # Tk's synthetic keysym omits the extended-key bit on Windows.
        # Send the physical keypad Enter scan code to the focused control.
        from ctypes import wintypes as W
        post = u.PostMessageW
        post.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
        post.restype = W.BOOL
        assert post(target.winfo_id(), 0x0100, 0x0D, 0x011C0001)
        assert post(target.winfo_id(), 0x0101, 0x0D, 0xC11C0001)
        settle(root,.12)
        return
    target.event_generate("<KeyPress-"+symbol+">", state=int(shift))
    root.update()
    release = root.focus_get() or target
    if release.winfo_exists():
        release.event_generate("<KeyRelease-"+symbol+">", state=int(shift))
    settle(root)


def visible(widget):
    assert widget.winfo_viewable(), widget
    left, top = widget.winfo_rootx(), widget.winfo_rooty()
    w, h = widget.winfo_width(), widget.winfo_height()
    assert w > 1 and h > 1, widget
    hit = widget.winfo_containing(left+w//2, top+h//2)
    assert hit is widget or str(hit).startswith(str(widget)+"."), (widget,hit,left,top,w,h)
    for parent in widget_parents(widget):
        if parent.winfo_class() == "Canvas":
            start = top-parent.winfo_rooty()
            assert 0 <= start and start+h <= parent.winfo_height(), (widget,start,h,parent.winfo_height())


def widget_parents(widget):
    while widget is not widget.winfo_toplevel():
        widget = widget.master
        yield widget


def entry_box(target):
    # The whole sidebar can legitimately scroll on Tab. Compare the native
    # input relative to its CTkEntry, including the outer dimensions.
    owner = target.master
    if (not isinstance(target, tk.Entry) or type(owner).__name__ != "CTkEntry"
            or getattr(owner, "_entry", None) is not target):
        return None
    return (target.winfo_x(), target.winfo_y(), target.winfo_width(), target.winfo_height(),
            owner.winfo_width(), owner.winfo_height())


def cycle(top, first, label):
    if os.getenv("CORNER_SAMPLE")=="true" and label.endswith(("-initial","-empty","-locked","-loaded","-single","-busy")):
        from control_edges import sample
        sample(top,controls(top),label)
    # CTk menus and buttons delegate focus_set() to a non-interactive label.
    # Start on the same widget that the Tab traversal itself will target.
    tk.Misc.focus_set(first)
    settle(top, .12)
    assert top.focus_get() is first, (label,first,top.focus_get())
    path = []
    entries = {}
    while True:
        item = top.focus_get()
        assert item is not None and item.winfo_toplevel() is top
        if path and item is first:
            break
        assert item not in path and len(path)<180, (label, item, path)
        assert not hasattr(item,"instate") or not item.instate(["disabled"]), item
        visible(item)
        path.append(item)
        focused = entry_box(item)
        key(top,"Tab")
        if focused is not None:
            entries[item] = (focused, entry_box(item))
    assert len(path)>1
    required = []
    for item in controls(top):
        if item.winfo_class() in ("TButton", "TMenubutton", "TCombobox", "TSpinbox",
                                   "TEntry", "TCheckbutton", "TRadiobutton", "Treeview"):
            if not item.instate(["disabled"]) and str(item.cget("takefocus")) != "0":
                required.append(item)
        elif item.winfo_class()=="Label" and str(item.cget("takefocus")) not in ("","0"):
            owner = item.master
            if getattr(owner,"_state","normal") == "normal":
                required.append(item)
    missing = [str(w) for w in required if w not in path]
    assert not missing, (label, "missing", missing)
    # A disappearing target must not turn a regression into an empty pass.
    # Wigglinde's package test uses a DPI-language prefix without an app name.
    app = os.environ.get("GITHUB_REPOSITORY", "").split("/")[-1]
    required_state = {"StereoFine": "loaded", "AnaChroma": "custom", "Freeda": "initial",
                      "SplatTricia": "initial", "Wigglinde": "empty"}.get(app)
    if required_state and label.endswith("-"+required_state):
        assert entries, (label, "no native text geometry measured")
    for expected in reversed(path):
        idle = entry_box(expected)
        key(top,"Tab",True)
        assert top.focus_get() is expected, (label,expected,top.focus_get())
        visible(expected)
        if expected in entries:
            focused, blurred = entries[expected]
            back = entry_box(expected)
            print("ENTRY GEOMETRY", label, str(expected), focused, blurred, idle, back, flush=True)
            assert focused == blurred == idle == back, (label, expected, focused, blurred, idle, back)
    print("TAB CYCLE",label,len(path),len(required),flush=True)
    return path
