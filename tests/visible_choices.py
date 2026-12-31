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
    print("CHOICES OK",prefix,total,flush=True)
