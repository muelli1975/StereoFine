"""Exercise ordinary Windows archives on disposable desktops, without editing the app."""
import ctypes as c
from ctypes import wintypes as W
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

assert __debug__ and not os.getenv("GH_TOKEN") and not os.getenv("UI04_TEST_EXE")
build = json.loads(Path("ui-package/build.json").read_text(encoding="utf-8-sig"))
sys.argv[1:] = [build["app"],build["version"]]
sys.path.insert(0,str(Path("tests").resolve()))
from ui_windows import APP, archive, exe, sha, info, monitor, out, scale, u, windows
from ui_actions import check_actions, check_menu_targets, inside
from layout_targets import menu_plan, popup_status, prerequisite
from ui_review import box
from ui_ready import sample
from ui_evidence import digest

assert build["mode"]=="regular" and build["exe_sha256"]==sha
assert exe == Path("ui-unpacked",build["executable"]).resolve()
ref = json.loads(Path("geometry.json").read_text(encoding="utf-8"))
settings = exe.parent/"settings.json"
if APP == "DiaDoris":
    settings = Path(os.environ["LOCALAPPDATA"])/"StereoTools"/APP/"settings.json"
    settings.parent.mkdir(parents=True,exist_ok=True)
results = []


def wait(predicate, seconds=4):
    until = time.monotonic()+seconds
    while time.monotonic() < until:
        result = predicate()
        if result:
            return result
        time.sleep(.025)
    raise TimeoutError(predicate.__name__)


def active(h):
    s = sample(h, time.monotonic())
    return all(s[k] for k in ("enabled","focus","active","responded","foreground"))


def area():
    r=W.RECT()
    assert u.SystemParametersInfoW(48,0,c.byref(r),0)
    return [r.left,r.top,r.right,r.bottom]


def client(h):
    p,r=W.POINT(),W.RECT()
    assert u.ClientToScreen(h,c.byref(p)) and u.GetClientRect(h,c.byref(r))
    return p.x,p.y,r.right,r.bottom


def raw(h):
    r=W.RECT()
    assert u.GetWindowRect(h,c.byref(r))
    return r.left,r.top,r.right-r.left,r.bottom-r.top


def extra_windows(pid,h):
    found={}
    @c.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
    def visit(other,_):
        p=W.DWORD()
        u.GetWindowThreadProcessId(other,c.byref(p))
        if p.value==pid and other!=h and u.IsWindowVisible(other):
            name=c.create_unicode_buffer(128)
            u.GetClassNameW(other,name,128)
            if name.value not in ("tooltips_class32","SysShadow"):
                found[other]=(name.value,raw(other))
        return True
    assert u.EnumWindows(visit,0)
    return found


def observe_choices(h,pid,row,source):
    plan = menu_plan(APP, source, check_actions, check_menu_targets)
    x,y,w,t = client(h)
    ox,oy,ow,ot = source["client"]
    row["matches"] = [w,t] == [ow,ot]
    row["menus"] = []
    row["expected"] = len(source["menus"])
    px,py,pw,ph=source["probe"]["root"]
    row["source_sizes"]=[[pw,ph],[ow,ot]]
    row["unscaled"]=[pw,ph]==[w,t]
    # Do not translate coordinates across different client sizes. Even if
    # scaling is linear, scroll offsets and dynamic layouts can differ.
    if not row["unscaled"]:
        row["needs_live_hit"] = [i for i, *_ in plan]
        if any(state is not None for _,_,state,_ in plan):
            raise AssertionError(("different client dimensions", row["source_sizes"], [w,t]))
        return
    def click(rect):
        assert active(h) and client(h)==(x,y,w,t)
        assert u.SetCursorPos(rect[2]-10,(rect[1]+rect[3])//2)
        time.sleep(.12)
        assert active(h) and client(h)==(x,y,w,t)
        pt = W.POINT()
        assert u.GetCursorPos(c.byref(pt)) and rect[0]<=pt.x<rect[2] and rect[1]<=pt.y<rect[3]
        assert u.GetAncestor(u.WindowFromPoint(pt), 2) == h
        start=time.monotonic()
        u.mouse_event(2,0,0,0,0)
        time.sleep(.055)
        u.mouse_event(4,0,0,0,0)
        return start

    def change_mode(mode, key):
        before=extra_windows(pid,h)
        click(mode)
        time.sleep(.24)
        shown=[v for handle,v in extra_windows(pid,h).items() if handle not in before]
        assert popup_status(mode,shown,area(),True) and shown[0][0]=="TkTopLevel", shown
        for code in (key,13):
            owner=W.DWORD()
            u.GetWindowThreadProcessId(u.GetForegroundWindow(),c.byref(owner))
            assert owner.value==pid
            u.keybd_event(code,0,0,0,0)
            time.sleep(.04)
            u.keybd_event(code,0,2,0)
            time.sleep(.14)
        wait(lambda: active(h) and not (set(extra_windows(pid,h))-set(before)))

    def confirm_locked(rect):
        before=extra_windows(pid,h)
        click(rect)
        for _ in range(12):
            time.sleep(.025)
            assert active(h) and not (set(extra_windows(pid,h))-set(before)), rect

    for i,current,enabled,reason in plan:
        assert active(h) and client(h)==(x,y,w,t)
        if reason:
            row.setdefault("needs_live_hit",[]).append(i)
            row.setdefault("reason",{})[i] = reason
            continue
        bx,by,bw,bh=current[-1]
        region=(x+bx-px,y+by-py,x+bx-px+bw,y+by-py+bh)
        assert inside(region,(x,y,x+w,y+t)) and inside(region,area())
        labels = prerequisite(APP,source,i) if enabled is True else None
        if labels:
            prior=row["menus"][-1]
            assert prior["index"]==i-1 and prior["fits"] and prior["kind"]=="Combobox"
            confirm_locked(region)
            change_mode(prior["region"],40)
        before=extra_windows(pid,h)
        start=click(region)
        seen=[]
        while time.monotonic()-start < .75:
            shown=extra_windows(pid,h)
            seen=[v for handle,v in shown.items() if handle not in before and min(v[1][-2:])>10]
            if seen:
                break
            time.sleep(.018)
        elapsed=round((time.monotonic()-start)*1000,1)
        time.sleep(.18)
        shown=extra_windows(pid,h)
        visible=[v for handle,v in shown.items() if handle not in before and min(v[1][-2:])>10]
        # Record the observed window class. A click alone is not proof of a popup.
        limits=area()
        fits=bool(visible) and all(inside((l,b,l+cw,b+ch),limits) for _,(l,b,cw,ch) in visible)
        detail=dict(index=i,kind=current[1],dimensions=current[3:5],popup=visible,
                    enabled=enabled,region=region,fits=fits,open_ms=elapsed if seen else None)
        row["menus"].append(detail)
        u.SetCursorPos(4,4)
        if visible or seen:
            start=time.monotonic()
            u.keybd_event(27,0,0,0)
            time.sleep(.045)
            u.keybd_event(27,0,2,0)
            wait(lambda: active(h) and not (set(extra_windows(pid,h))-set(before)))
            detail["return_ms"]=round((time.monotonic()-start)*1000,1)
        time.sleep(.14)
        assert active(h)
        if enabled is not None:
            assert popup_status(region,visible,limits,enabled), detail
            assert bool(seen) == enabled, detail
        if labels:
            change_mode(prior["region"],38)
            confirm_locked(region)
            detail["mode_cycle"]=[labels[0],labels[1],labels[0]]
    assert len(row["menus"]) + len(row.get("needs_live_hit", [])) == row["expected"]


def record(row):
    print("LAYOUT",json.dumps(row,ensure_ascii=True),flush=True)
    results.append(row)
    (out/"layout.json").write_text(json.dumps(dict(build=build,results=results)),encoding="utf-8")


def change(h,rect):
    assert u.SetWindowPos(h,0,*rect,0x0004)
    time.sleep(.65)
    wait(lambda: active(h))


def assess(h,pid,row,source):
    dpi=source["target"]
    initial=raw(h)
    row.update(menus=[],expected=len(source["menus"]),frame=box(h),work=area(),client=client(h),maximized=bool(u.IsZoomed(h)))
    assert inside(row["frame"],area()) and monitor(h)==u.GetDpiForWindow(h)==dpi
    assert raw(h)==initial
    u.ShowWindowAsync(h,6)
    wait(lambda: u.IsIconic(h))
    u.ShowWindowAsync(h,9)
    wait(lambda: not u.IsIconic(h) and active(h))
    time.sleep(.5)
    row["restored"]=raw(h)==initial
    assert row["restored"]
    # WM_GETMINMAXINFO asks the application for its tracking limits. Do not
    # force a small rectangle if the application has no explicit minimum.
    points=(W.POINT*5)()
    reply=c.c_size_t()
    assert u.SendMessageTimeoutW(h,0x24,0,c.byref(points),2,2000,c.byref(reply))
    mw,mh=points[3].x,points[3].y
    row["tracking"]=[mw,mh]
    if mw>=240 and mh>=180 and not u.IsZoomed(h) and mw<=initial[2] and mh<=initial[3]:
        change(h,(*initial[:2],mw,mh))
        row["minimum"]=raw(h)
        row["min_inside"]=inside(box(h),area())
        change(h,initial)
        row["roundtrip"]=raw(h)==initial
        assert row["roundtrip"] and row["min_inside"]
    if dpi==96:
        row["switch"]=[]
        for new in (120,144,96):
            scale(new)
            time.sleep(.7)
            view=box(h)
            observed=dict(target=new,window=u.GetDpiForWindow(h),monitor=monitor(h),
                          frame=view,work=area(),inside=inside(view,area()),active=active(h))
            time.sleep(3.3)
            observed.update(late=box(h),late_inside=inside(box(h),area()),late_active=active(h))
            row["switch"].append(observed)
            assert observed["monitor"]==new and observed["window"]==new
        row["same_after_dpi"]=raw(h)==initial


def run(source):
    dpi,lang=source["target"],source["lang"]
    scale(dpi)
    assert info()[:2]==(1920,1080)
    u.SetCursorPos(4,4)
    settings.write_text(json.dumps(dict(language=lang,schema_version=2)),encoding="utf-8")
    row=dict(dpi=dpi,lang=lang)
    proc=subprocess.Popen([str(exe)],cwd=exe.parent)
    try:
        h,title,_=wait(lambda:next((v for v in windows(proc.pid)
                              if APP.lower() in v[1].lower() and active(v[0])),None),30)
        time.sleep(3 if APP in ("SplatTricia","DepthTricia") else 1.4)
        assert title == source["title"], (title,source["title"])
        assess(h,proc.pid,row,source)
        assert row.get("same_after_dpi", True), "normal bounds changed after DPI cycle"
        observe_choices(h,proc.pid,row,source)
    except Exception:
        row["error"]=traceback.format_exc()
    finally:
        for hw,_,_ in windows(proc.pid):
            u.PostMessageW(hw,16,0,0)
        try:
            proc.wait(8)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        row["exit"]=proc.returncode
        record(row)


if __name__=="__main__":
    print("LAYOUT BUILD",json.dumps(build),flush=True)
    try:
        for source in ref:
            run(source)
    finally:
        scale(96)
    assert digest(exe)==sha and digest(archive)==build["archive_sha256"]
    assert len(results)==6 and all(not r.get("error") and not r["exit"] for r in results)
    failures=[(r["lang"],v) for r in results for v in r.get("switch",[])
              if not v["late_inside"] or not v["late_active"]]
    print("LATE VIOLATIONS",failures,flush=True)
    assert not failures, "window still outside work area or inactive after four seconds"
    observed=[m for r in results for m in r["menus"]]
    print("POPUP COVERAGE",sum(bool(m["popup"]) and m["fits"] for m in observed),
          "OF",sum(r["expected"] for r in results),
          "EXPECTED INACTIVE",sum(m["enabled"] is False for m in observed),
          "REQUIRE LIVE HIT",sum(len(r.get("needs_live_hit",[])) for r in results),flush=True)
