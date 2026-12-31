"""Exercise the unmodified EXE after measuring Start in its packaged controls."""
import ctypes as c
from ctypes import wintypes as W
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic, sleep

from PIL import Image, ImageChops, ImageGrab

from navigation_scales import app, build, exe, run
from ui_display import info, u


def check(dpi, lang):
    prefix = f"{app}-{dpi}-{lang}"
    layout = json.loads(Path(prefix+"-layout.json").read_text(encoding="utf8"))
    os.environ["UI05_REUSE"] = "1"
    sys.argv[1:] = [app, build["version"]]
    from ui_windows import windows, monitor, sha
    from ui_regular import focused, wait_for
    assert sha == build["exe_sha256"] and not os.getenv("UI04_TEST_EXE")
    expected = {"de":"Keine Eingabe", "en":"No input"}[lang]
    (exe.parent/"settings.json").write_text(json.dumps({"language":lang}),encoding="utf8")
    u.SetCursorPos(4,4)
    proc = subprocess.Popen([str(exe)],cwd=exe.parent)
    try:
        h, _, frame = wait_for(lambda: next((w for w in windows(proc.pid) if app in w[1]),None),25)
        sleep(.8)
        size, origin = W.RECT(), W.POINT()
        assert focused(h) and monitor(h) == u.GetDpiForWindow(h) == dpi
        assert u.GetClientRect(h,c.byref(size)) and u.ClientToScreen(h,c.byref(origin))
        assert [size.right,size.bottom] == layout["client"], (size.right,size.bottom,layout)
        x,y,w,t = layout["button"]
        assert 0 <= x < x+w <= size.right and 0 <= y < y+t <= size.bottom
        x += origin.x
        y += origin.y
        assert 0 <= x < x+w <= info()[0] and 0 <= y < y+t <= info()[1]
        region = (x,y,x+w,y+t)

        def other():
            views = [v for v in windows(proc.pid) if v[0]!=h and v[1]]
            assert len(views)<=1, views
            if views and focused(views[0][0]):
                return views[0]

        for index in (1,2):
            assert u.SetCursorPos(4,4)
            sleep(.25)
            before = ImageGrab.grab(bbox=region)
            assert u.SetCursorPos(x+w//2,y+t//2)
            sleep(.3)
            hot = ImageGrab.grab(bbox=region)
            hit = ImageChops.difference(before,hot).getbbox()
            assert hit and hit[2]-hit[0] >= .8*w and hit[3]-hit[1] >= .8*t, (region,hit)
            gold = sum(n for n,rgb in hot.getcolors(w*t) if rgb[:3]==(198,169,94))
            assert gold > w*t*.5 and focused(h) and not other(), (region,gold)
            start = monotonic()
            u.mouse_event(2,0,0,0,0)
            try:
                sleep(.055)
            finally:
                u.mouse_event(4,0,0,0,0)
            dh,title,_ = wait_for(other,5)
            opening = monotonic()-start
            sleep(.35)
            assert title == expected and other()[0] == dh, (title,expected)
            start = monotonic()
            u.keybd_event(27,0,0,0)
            u.keybd_event(27,0,2,0)
            wait_for(lambda: not u.IsWindowVisible(dh) and focused(h))
            closing = monotonic()-start
            sleep(.22)
            assert not other() and focused(h) and windows(proc.pid)[0][2] == frame
            print("EXE WARNING MS",prefix,index,title,round(opening*1000,1),
                  round(closing*1000,1),region,flush=True)
            assert opening <= 2 and closing <= 2
        # Drive the first selector before sending any Tab or mouse input
        # inside Output options. A focused text label cannot open this list.
        x,y,w,t = layout["photos"]
        assert 0 <= x < x+w <= size.right and 0 <= y < y+t <= size.bottom
        assert focused(h) and not other()
        # Verify the actual button against the caption and edges from the
        # packaged controls at the opening scroll position, before clicking.
        assert u.SetCursorPos(4,4)
        sleep(.2)
        rect = (origin.x+x,origin.y+y,origin.x+x+w,origin.y+y+t)
        with Image.open(prefix+"-photos.png") as target:
            before = ImageGrab.grab(bbox=rect).convert("RGB")
            delta = ImageChops.difference(before,target.convert("RGB"))
            changed = sum(count for count,rgb in delta.getcolors(w*t) if max(rgb)>8)
        print("PHOTOS TARGET",prefix,rect,changed,w*t,flush=True)
        assert changed < w*t*.01, (prefix,rect,changed)
        assert u.SetCursorPos(origin.x+x+w//2,origin.y+y+t//2)
        sleep(.25)
        hit = ImageChops.difference(before, ImageGrab.grab(bbox=rect).convert("RGB")).getbbox()
        assert hit and hit[2]-hit[0] >= .8*w and hit[3]-hit[1] >= .8*t, (prefix,rect,hit)
        u.mouse_event(2,0,0,0,0)
        try:
            sleep(.06)
        finally:
            u.mouse_event(4,0,0,0,0)
        dh,title,_ = wait_for(other,5)
        assert title == ("Ausgabeoptionen" if lang=="de" else "Output options")
        sleep(.35)
        def send(vk):
            u.keybd_event(vk,0,0,0)
            u.keybd_event(vk,0,2,0)
        assert focused(dh)
        send(40)
        u.FindWindowW.restype=W.HWND
        def own_popup():
            popup = u.FindWindowW("#32768",None)
            pid = W.DWORD()
            if (popup and u.GetWindowThreadProcessId(popup,c.byref(pid))
                    and pid.value==proc.pid and u.IsWindowVisible(popup)):
                return popup
        popup = wait_for(own_popup)
        u.SendMessageW.restype=c.c_ssize_t
        menu = W.HMENU(u.SendMessageW(W.HWND(popup),0x01E1,0,0))
        count = u.GetMenuItemCount(menu)
        assert count >= 3, (prefix,count)
        send(27)
        wait_for(lambda: not own_popup() and focused(dh))
        sleep(.15)
        assert other()[0]==dh
        send(27)
        wait_for(lambda: not u.IsWindowVisible(dh) and focused(h))
        assert not other() and windows(proc.pid)[0][2]==frame
        print("EXE OUTPUT DOWN",prefix,count,flush=True)
        if app == "DepthTricia":
            # Use the real native dropdown. The two final menu items create
            # and edit profiles. Neither path should save on Escape.
            x,y,w,t = layout["preset"]
            assert 0 <= x < x+w <= size.right and 0 <= y < y+t <= size.bottom

            def menu_row(from_end):
                # Read the real Win32 popup belonging to the test process.
                # End is not a reliable way to select the last Tk menu item.
                u.FindWindowW.restype = W.HWND
                popup = u.FindWindowW("#32768",None)
                pid = W.DWORD()
                assert popup and u.GetWindowThreadProcessId(popup,c.byref(pid))
                assert pid.value==proc.pid and u.IsWindowVisible(popup)
                u.SendMessageW.restype = c.c_ssize_t
                menu = W.HMENU(u.SendMessageW(W.HWND(popup),0x01E1,0,0))
                count = u.GetMenuItemCount(menu)
                assert count>=3, count
                rect = W.RECT()
                assert u.GetMenuItemRect(None,menu,count-from_end,c.byref(rect))
                px,py = (rect.left+rect.right)//2,(rect.top+rect.bottom)//2
                print("PRESET MENU",prefix,count,from_end,px,py,flush=True)
                assert 0 < px < info()[0] and 0 < py < info()[1]
                assert u.SetCursorPos(px,py)
                sleep(.16)
                assert u.IsWindowVisible(popup)
                u.mouse_event(2,0,0,0,0)
                try:
                    sleep(.065)
                finally:
                    u.mouse_event(4,0,0,0,0)

            for title,from_end in zip(layout["titles"], (2,1)):
                for index in (1,2):
                    assert focused(h) and not other()
                    assert u.SetCursorPos(origin.x+x+w-t//2,origin.y+y+t//2)
                    sleep(.18)
                    assert focused(h)
                    u.mouse_event(2,0,0,0,0)
                    try:
                        sleep(.065)
                    finally:
                        u.mouse_event(4,0,0,0,0)
                    sleep(.25)
                    menu_row(from_end)
                    dh,found,_ = wait_for(other,5)
                    assert found == title and focused(dh), (title,found)
                    sleep(.35)
                    assert focused(dh)
                    start = monotonic()
                    u.keybd_event(27,0,0,0)
                    u.keybd_event(27,0,2,0)
                    wait_for(lambda: not u.IsWindowVisible(dh) and focused(h))
                    elapsed = round((monotonic()-start)*1000,1)
                    sleep(.22)
                    assert not other() and focused(h) and windows(proc.pid)[0][2] == frame
                    print("EXE PRESET ESCAPE MS",prefix,index,title,elapsed,flush=True)
        assert u.PostMessageW(h,0x0010,0,0)
        assert proc.wait(8)==0
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()


if __name__=="__main__":
    assert app in ("DepthTricia","SplatTricia")
    run(check)
