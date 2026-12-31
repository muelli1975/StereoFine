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
        subprocess.run([str(exe)],cwd=exe.parent,timeout=45,check=True)
        print("PROFILE",i,exe.with_name("startup.txt").read_text(encoding="utf-8"),flush=True)


if __name__=="__main__":
    if getattr(sys,"frozen",False):
        measure()
    else:
        run()
