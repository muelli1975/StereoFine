"""Exercise each isolated settings window at all three actual desktop scales."""
import json
import os
from pathlib import Path
import subprocess
import sys

from ui_display import info, scale

build = json.loads(Path("ui-package/build.json").read_text(encoding="utf-8-sig"))
app = build["app"]
exe = Path("ui-unpacked",build["executable"]).resolve()


def run(check):
    assert __debug__ and not os.getenv("GH_TOKEN") and build["mode"]=="regular"
    if len(sys.argv)==3:
        check(int(sys.argv[1]),sys.argv[2])
        print("NAVIGATION OK",*sys.argv[1:],build["exe_sha256"],flush=True)
    else:
        failures = []
        try:
            for dpi in (96,120,144):
                scale(dpi)
                assert info()[:2]==(1920,1080)
                for lang in ("de","en"):
                    result=subprocess.run([sys.executable,"-B",sys.argv[0],str(dpi),lang],timeout=70)
                    if result.returncode:
                        failures.append((dpi,lang))
        finally:
            scale(96)
        assert not failures, failures
