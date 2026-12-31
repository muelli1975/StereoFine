"""Inspect real popup menus in the packaged, scrollable sidebar modules."""
import ctypes as c
from ctypes import wintypes as W
import json
import os
from threading import Thread
import time
import tkinter as tk
import customtkinter as ctk
from keyboard_navigation import key, settle, visible, u


def menu_windows():
    result = []
    @c.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def visit(h, unused):
        pid = W.DWORD()
        u.GetWindowThreadProcessId(h, c.byref(pid))
        if pid.value == os.getpid() and u.IsWindowVisible(h):
            name = c.create_unicode_buffer(100)
            u.GetClassNameW(h, name, 100)
            if name.value == '#32768':
                r = W.RECT()
                if u.GetWindowRect(h, c.byref(r)) and r.right-r.left>10 and r.bottom-r.top>10:
                    result.append([r.left,r.top,r.right,r.bottom])
        return True
    assert u.EnumWindows(visit, 0)
    return result


def dismiss(observed):
    # A native Tk popup runs its own message loop. Don't call Tk from this thread.
    until = time.monotonic()+2
    while time.monotonic()<until:
        windows = menu_windows()
        if windows:
            time.sleep(.15)
            observed.extend(menu_windows())
            break
        time.sleep(.025)
    u.keybd_event(27,0,0,0)
    time.sleep(.045)
    u.keybd_event(27,0,2,0)


def verify_long_value(root, prefix, menu_type, work):
    # Use an independent instance of the shipped class. Never replace a
    # selected language, preset or user setting to force an overflow.
    value = ("Benutzerdefinierte Vorlage für eine besonders lange Bildserie"
             if "-de-" in prefix else
             "Custom preset for a series with a particularly long description")
    old = root.focus_get()
    assert old is not None and u.SetCursorPos(4, 4)
    field = menu_type(root, width=96, values=[value])
    changes = []
    def record(event):
        changes.append((event.type.name, str(event.widget), root.tk.call("focus")))
    for seq in ("<FocusIn>", "<FocusOut>", "<Unmap>", "<Destroy>"):
        tk.Misc.bind(field, seq, record, add="+")
    try:
        field.place(relx=.5, rely=.5, anchor="center")
        settle(root, .12)
        visible(field)
        hint = field._full_choice
        assert field.get() == value and field._overflow_text() == value
        for action in ("Escape", "Tab"):
            tk.Misc.focus_set(field)
            settle(root, .18)
            assert root.focus_get() is field and hint.timer is not None
            assert hint.window is None
            settle(root, .45)
            window = hint.window
            if window is None or not window.winfo_viewable():
                print("HINT FAILED", prefix, action, str(window), hint.timer, hint.bridge,
                      str(root.focus_get()), changes, field._overflow_text(),
                      str(getattr(root, "_displayed_hint", None)), flush=True)
                raise AssertionError("long-value hint did not stay visible")
            assert root.focus_get() is field and hint.timer is None
            label, = window.winfo_children()
            assert label.cget("text") == value
            left, top = window.winfo_rootx(), window.winfo_rooty()
            right = left + window.winfo_width()
            bottom = top + window.winfo_height()
            assert work.left <= left < right <= work.right
            assert work.top <= top < bottom <= work.bottom
            gap = top - field.winfo_rooty() - field.winfo_height()
            assert abs(gap - 4.5 * float(root.tk.call("tk", "scaling"))) <= 1, gap
            key(root, action)
            assert hint.window is None and hint.timer is None and not window.winfo_exists()
            assert (root.focus_get() is field) == (action == "Escape")
            assert field.get() == value
            print("OVERFLOW", prefix, action, gap, [left, top, right, bottom], flush=True)
            tk.Misc.focus_set(old)
            settle(root, .08)
    finally:
        field.destroy()
        settle(root, .08)


def verify_choices(root, path, prefix):
    work = W.RECT()
    assert u.SystemParametersInfoW(48,0,c.byref(work),0)
    tk.Misc.focus_set(path[0])
    settle(root,.12)
    total = sum(isinstance(w,ctk.CTkOptionMenu) for w in path)
    assert total>=1
    checked=0
    for i, widget in enumerate(path):
        if i:
            key(root,"Tab")
        assert root.focus_get() is widget, (prefix,widget,root.focus_get())
        if not isinstance(widget,ctk.CTkOptionMenu):
            continue
        settle(root,.15)
        visible(widget)
        hint = getattr(widget, "_full_choice", None)
        hint_shown = None
        if hint is not None:
            # Run through the real focus timer before leaving the field.
            # A canvas or label receiving Tab would strand the user here.
            u.SetCursorPos(4,4)
            settle(root,.58)
            assert root.focus_get() is widget and hint.timer is None
            hint_shown = hint.window is not None
            if hint_shown:
                assert hint.window.winfo_viewable()
            expected = path[(i+1) % len(path)]
            assert not str(expected).startswith(str(widget)+".")
            key(root,"Tab")
            assert root.focus_get() is expected, (prefix,widget,expected,root.focus_get())
            assert hint.window is None and hint.timer is None
            key(root,"Tab",True)
            settle(root,.12)
            assert root.focus_get() is widget, (prefix,widget,root.focus_get())
            visible(widget)
        before = widget.get()
        x = widget.winfo_rootx()+widget.winfo_width()-12
        y = widget.winfo_rooty()+widget.winfo_height()//2
        assert u.SetCursorPos(x,y)
        settle(root,.11)
        target = root.winfo_containing(x,y)
        assert target is widget or str(target).startswith(str(widget)+"."), (prefix,widget,target)
        assert not menu_windows()
        left, top = widget.winfo_rootx(), widget.winfo_rooty()
        right, bottom = left + widget.winfo_width(), top + widget.winfo_height()
        assert left <= x < right and top <= y < bottom and widget.cget("state") != "disabled"
        rects=[]
        watcher=Thread(target=dismiss,args=(rects,),daemon=True)
        watcher.start()
        start=time.monotonic()
        u.mouse_event(2,0,0,0,0)
        time.sleep(.05)
        u.mouse_event(4,0,0,0,0)
        while watcher.is_alive() and time.monotonic()-start<3:
            settle(root,.02)
        settle(root,.17)
        u.SetCursorPos(4,4)
        after = widget.get()
        inside=bool(rects) and all(work.left<=l<r<=work.right and work.top<=t<b<=work.bottom for l,t,r,b in rects)
        # Large menus may overlap their control on short displays.
        anchored = len(rects) == 1 and all(l < right and left < r and
                       t <= bottom + 12 and top <= b + 12 for l,t,r,b in rects)
        entry=dict(case=prefix,index=i,at=[x,y],rect=rects,inside=inside,unchanged=after==before,
                   bounds=[left,top,right,bottom],anchored=anchored,hint_shown=hint_shown,
                   focus=root.focus_get() is widget,closed=not menu_windows())
        print("CHOICE",json.dumps(entry),flush=True)
        assert not watcher.is_alive() and len(rects)==1 and all(entry[k] for k in ("unchanged","focus","closed","inside","anchored")),entry
        checked+=1
    assert total==checked
    sample = next(w for w in path if hasattr(w, "_full_choice"))
    verify_long_value(root, prefix, type(sample), work)
    print("CHOICES OK",prefix,total,flush=True)
