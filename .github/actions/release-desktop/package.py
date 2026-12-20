"""Stage a release once and pass exactly those bytes through every native check."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request

HERE = Path(__file__).resolve().parent
BUNDLE = Path(".release-ui/handoff.tar")
RUNNERS = {"windows": "windows-2025", "linux": "ubuntu-24.04", "arm": "macos-15", "intel": "macos-15-intel"}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def output(key, value):
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as stream:
        print(f"{key}={value}", file=stream)


def files_in(paths):
    for root in paths.splitlines():
        p = Path(root.strip())
        if not root.strip():
            continue
        if p.is_absolute() or ".." in p.parts or p == Path(".") or not p.exists():
            raise ValueError(f"Missing or invalid staged path: {p}")
        yield p


def target(name, app):
    n = name.casefold()
    if "windows" in n or app in ("DepthTricia", "SplatTricia") and n.endswith(".zip"):
        return "windows"
    if "linux" in n or "ubuntu" in n:
        return "linux"
    if "intel" in n or "macos-13" in n:
        return "intel"
    if "applesilicon" in n or "arm64" in n or "macos-14" in n:
        return "arm"
    raise ValueError(f"Cannot identify the native runner for {name}")


def stage(args):
    groups = {}
    seen = set()
    for root in files_in(args.packages):
        for p in ([root] if root.is_file() else sorted(root.rglob("*"))):
            if not p.is_file() or not p.name.lower().endswith((".zip", ".tar.gz", ".tgz")):
                continue
            if not p.name.casefold().startswith(args.app.casefold()):
                raise ValueError(f"Unclassified archive in the release directory: {p}")
            if p.name in seen:
                raise ValueError(f"Ambiguous duplicate archive: {p.name}")
            seen.add(p.name)
            groups.setdefault(target(p.name, args.app), []).append(p.as_posix())
    if not groups or any(all("_runtime_" in n.lower() for n in group) for group in groups.values()):
        raise ValueError("No complete application archive for a release target")
    BUNDLE.parent.mkdir(exist_ok=True)
    roots = list(files_in(args.roots))
    for group in groups.values():
        for name in group:
            if not any(Path(name) == p or p in Path(name).parents for p in roots):
                raise ValueError(f"Package missing from the release handoff: {name}")
    manifest = BUNDLE.parent / "packages.json"
    manifest.write_text(json.dumps(groups), encoding="utf-8")
    with tarfile.open(BUNDLE, "w") as archive:
        for path in roots:
            archive.add(path, arcname=path.as_posix())
        archive.add(manifest, arcname=".release-ui/packages.json")
    output("sha256", digest(BUNDLE))
    output("matrix", json.dumps({"include": [{"target": t, "os": RUNNERS[t]} for t in groups]}))


def restore(expected):
    if not expected or digest(BUNDLE) != expected:
        raise ValueError("Release handoff differs from the native test input")
    with tarfile.open(BUNDLE) as archive:
        archive.extractall(filter="data")
    return json.loads(Path(".release-ui/packages.json").read_text())


def launch_path(root, app, system):
    names = {"windows": [app+".exe"], "linux": [app,"Start.sh"], "arm": [app], "intel": [app]}[system]
    for name in names:
        matches = [p for p in root.rglob(name) if p.is_file() and (system not in ("intel","arm") or p.parent.name=="MacOS")]
        if matches:
            matches.sort(key=lambda p: len(p.parts))
            return matches[0]
    if system in ("arm", "intel"):
        for p in root.glob("*/" + app):
            if p.is_file() and os.access(p, os.X_OK):
                return p
    raise FileNotFoundError(f"No native launcher for {app} inside {root}")


def unpack(file, root):
    if file.name.endswith(".zip"):
        cmd = ["ditto","-x","-k",file,root] if sys.platform=="darwin" else ["7z","x","-aos","-bso0","-o"+str(root),file]
    else:
        cmd = ["tar","-xzf",file,"-C",root]
    subprocess.run(cmd, check=True)


def companions(app, package, paths, root):
    version = re.search(r"_(\d+\.\d+)", package.name)
    if app != "SplatTricia" or not version:
        return []
    prefix = f"{app}_{version[1]}_Runtime_"
    candidates = {p.name: p for p in paths if p.name.startswith(prefix)}
    if not candidates or len(candidates) < 2:
        api = f"https://api.github.com/repos/muelli1975/{app}/releases/tags/v{version[1]}"
        with urllib.request.urlopen(api, timeout=30) as reply:
            assets = json.load(reply)["assets"]
        for asset in assets:
            name = asset["name"]
            if not name.startswith(prefix) or not name.endswith(".zip") or name in candidates:
                continue
            if Path(name).name != name or not asset.get("digest", "").startswith("sha256:"):
                raise ValueError(f"No verified runtime for {package.name}")
            path = root / name
            with urllib.request.urlopen(asset["browser_download_url"], timeout=180) as src, path.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            if "sha256:" + digest(path) != asset["digest"]:
                raise ValueError(f"Incorrect runtime: {name}")
            candidates[name] = path
    if not {prefix + "1.zip", prefix + "2.zip"}.issubset(candidates):
        raise ValueError(f"Incomplete runtime for {package.name}")
    return list(candidates.values())


def native(args):
    groups = restore(args.sha256)
    t = args.target
    expected = {"windows":"win32", "linux":"linux","arm":"darwin","intel":"darwin"}[t]
    if sys.platform != expected or t in ("arm","intel") and platform.machine() != {"arm":"arm64","intel":"x86_64"}[t]:
        raise RuntimeError("Package and test runner architectures differ")
    paths = [Path(n).resolve() for n in groups[t]]
    packages = [p for p in paths if not any(marker in p.name.casefold() for marker in ("_runtime_", "_models_"))]
    env = dict(os.environ, APP=args.app)
    env.pop("PYTHONOPTIMIZE",None)
    for k in ("GITHUB_TOKEN","GH_TOKEN","ACTIONS_RUNTIME_TOKEN"):
        env.pop(k,None)
    for package in packages:
        proof = (Path("desktop-evidence") / package.name).resolve()
        proof.mkdir(parents=True)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            unpack(package,root)
            for runtime in companions(args.app, package, paths, root):
                unpack(runtime,root)
            exe=launch_path(root,args.app,t)
            for attempt in ("first","second"):
                subprocess.run([sys.executable,HERE/("windows.py" if t=="windows" else "unix.py"),exe,proof/attempt],check=True,env=env,timeout=120)
            if args.app=="Dreamhild":
                if t=="windows":
                    cmd=[sys.executable,HERE/"dream_win_test.py",exe,proof/"menu"]
                else:
                    pkg=next(p for p in root.iterdir() if p.is_dir() and p.name != "__MACOSX" and any(p.rglob("prompt_assistant.py")))
                    cmd=[sys.executable,HERE/"dream_native_menu.py","driver",pkg,proof/"menu"]
                subprocess.run(cmd,check=True,env=env,timeout=180)
                if t!="windows":
                    subprocess.run([sys.executable,HERE/"dream_ink.py",proof/"menu"],check=True,env=env)
        (proof/"package.sha256").write_text(digest(package)+"  "+package.name+"\n",encoding="utf-8")


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest="operation",required=True)
    s=sub.add_parser("stage")
    for option in ("app","packages","roots"):s.add_argument("--"+option,required=True)
    n=sub.add_parser("native")
    for option in ("app","target","sha256"):n.add_argument("--"+option,required=True)
    sub.add_parser("restore").add_argument("--sha256",required=True)
    args=parser.parse_args()
    if args.operation=="stage":stage(args)
    elif args.operation=="restore":restore(args.sha256)
    else:native(args)
