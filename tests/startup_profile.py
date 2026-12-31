"""Profile a disposable onedir build. Never add the probe to the normal executable."""
import cProfile
from pathlib import Path
import pstats
import subprocess
import sys
import time


def measure():
    report=Path(sys.executable).with_name("startup.txt")
    trace=cProfile.Profile()
    started=time.perf_counter()
    trace.enable()
    try:
        from stereofine import gui
        imported=time.perf_counter()
        actual=gui.StereoFineApp.mainloop
        def once(app,*args,**kwargs):
            mapped=time.perf_counter()
            # Test assertions are outside Tk callbacks so exceptions fail the job.
            visible = app._preview_pil is not None and app._preview_ctk_image is not None
            bounds = app._preview_bounds()
            def finish():
                trace.disable()
                app.quit()
            app.after(800,finish)
            actual(app,*args,**kwargs)
            with report.open("w",encoding="utf-8") as f:
                print("STAGES import, create, total",imported-started,mapped-imported,mapped-started,file=f)
                stats=pstats.Stats(trace,stream=f).strip_dirs()
                stats.sort_stats("tottime").print_stats(25)
                stats.sort_stats("cumtime").print_stats(40)
            assert visible and app._preview_bounds()==bounds, ("first frame",visible,bounds,app._preview_bounds())
            loads=sum(count for (_,_,name),(_,count,*_) in stats.stats.items() if name=="_load_start_image")
            assert loads==1, ("startup image renders",loads)
            fallbacks=sum(count for (_,_,name),(_,count,*_) in stats.stats.items() if name=="_build_fitted_preview_base")
            assert fallbacks == 0, ("initial size did not match", bounds, fallbacks)
            refreshes=sum(count for (_,_,name),(_,count,*_) in stats.stats.items() if name=="_refresh_control_states")
            assert refreshes==1, ("startup control refreshes",refreshes)
            # Confirm the concurrent decode has exactly the same image content
            # as a synchronous reload at the identical viewport.
            first=app._preview_pil
            app._load_start_image()
            assert first.size==app._preview_pil.size and first.tobytes()==app._preview_pil.tobytes()
            # Exercise a real resize after startup. The high quality result must
            # match a fresh rendering at the new size, not a stretched proxy.
            original=app._preview_pil
            app.geometry("1120x710")
            app.update()
            until=time.monotonic()+5
            while app._preview_pil is original and time.monotonic()<until:
                app.update()
                time.sleep(.02)
            resized=app._preview_pil
            assert resized is not original and app._preview_bounds()!=bounds
            app._load_start_image()
            assert app._preview_pil.size==resized.size and app._preview_pil.tobytes()==resized.tobytes()
            with report.open("a",encoding="utf-8") as f:
                print("PREVIEW PASS",loads,bounds,app._preview_bounds(),resized.size,file=f)
            app.destroy()
        gui.StereoFineApp.mainloop=once
        gui.run()
    finally:
        trace.disable()


def run():
    spec=Path("StereoFine.spec").read_text(encoding="utf-8")
    assert spec.count('["StereoFine.py"]')==1
    copy=Path("Profile.spec")
    with copy.open("x",encoding="utf-8") as f:
        f.write(spec.replace('["StereoFine.py"]','["tests/startup_profile.py"]').replace(
            'pathex=[str(embedded)]','pathex=[str(root),str(embedded)]'))
    subprocess.run([sys.executable,"-m","PyInstaller","--noconfirm","--clean",
                    "--distpath","profile-only",str(copy)],check=True)
    exe=Path("profile-only/StereoFine/StereoFine.exe").resolve()
    for i in range(2):
        report=exe.with_name("startup.txt")
        if report.exists():
            report.write_text("",encoding="utf-8")
        try:
            result=subprocess.run([str(exe)],cwd=exe.parent,timeout=45)
        except subprocess.TimeoutExpired:
            if report.exists():
                print(report.read_text(encoding="utf-8")[-2600:],flush=True)
            raise
        if result.returncode:
            print(exe.with_name("startup.txt").read_text(encoding="utf-8")[-2600:],flush=True)
            result.check_returncode()
        print("PROFILE",i,exe.with_name("startup.txt").read_text(encoding="utf-8"),flush=True)


if __name__=="__main__":
    if getattr(sys,"frozen",False):
        try:
            measure()
        except Exception:
            import traceback
            with Path(sys.executable).with_name("startup.txt").open("a",encoding="utf-8") as f:
                traceback.print_exc(file=f)
            sys.exit(1)
    else:
        run()
