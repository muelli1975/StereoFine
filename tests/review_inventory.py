"""Read completed package inventories without unpacking or running any app."""
from collections import Counter
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import zipfile

from package_manifest import compare, module_hints


def fetch(app, number):
    base = f"repos/muelli1975/{app}/actions/artifacts/{number}"
    def read(suffix):
        return subprocess.check_output(["gh", "api", base + suffix])
    info = json.loads(read(""))
    assert str(info["id"]) == number and not info["expired"]
    data = read("/zip")
    assert "sha256:" + hashlib.sha256(data).hexdigest() == info["digest"]
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert z.namelist() == ["inventory.json.gz"]
        with z.open("inventory.json.gz") as member, gzip.open(member) as stream:
            report = json.load(stream)
    assert report["spec"]["app"] == app
    print("ORIGIN", app, number, info["workflow_run"]["id"], info["digest"], flush=True)
    return report


def summarize(section, app):
    files = section["files"]
    assert files and not section["totals"]["duplicate_paths"]
    assert not section["consumers"]["parse_errors"]
    assert sum(r["size"] for r in files) == section["totals"]["bytes"]
    assert len(files) == len({r["path"] for r in files}) == section["totals"]["files"]
    sizes = Counter()
    evidence = Counter()
    for r in files:
        sizes[r["role"]] += r["size"]
        modules = module_hints(PurePosixPath(r["path"]), app, section["consumers"]["imports"])
        how = "import" if modules else "literal" if r["literal"] else "indirect-or-unresolved"
        evidence[how] += 1
    license_paths = {r["path"] for r in files if r["role"] == "notice"}
    names = file_names(files)
    packages = []
    for path, meta in sorted(section["packages"].items()):
        root = str(PurePosixPath(path).parent) + "/"
        notices = sorted(p[len(root):] for p in license_paths if p.startswith(root))
        packages.append([meta["Name"], meta["Version"], meta["License-Expression"] or meta["License"][:60],
                         len(notices), root + "INSTALLER" in names])
    return dict(sizes=sizes, evidence=evidence, packages=packages,
                dynamic_calls=len(section["consumers"]["dynamic"]), notices=len(license_paths))


def file_names(files):
    return {f["path"] for f in files}


def package_name(path):
    # Specs written by a Windows build use backslashes even on the Linux reader.
    return PurePosixPath(path.replace("\\", "/")).name


def inspect(app, number, report):
    a, b = report["previous"], report["candidate"]
    diff = compare(a, b)
    assert diff == report["difference"]
    old, new = summarize(a, app), summarize(b, app)
    prior, current = a["consumers"], b["consumers"]
    before, after = (set(s["imports"]) for s in (prior, current))
    spec = report["spec"]
    package, = b["archives"]
    archive, = spec["candidate"]["files"]
    assert package_name(archive[0]) == package["name"], (archive[0], package["name"])
    assert archive[1] == package["sha256"], "Archive checksum mismatch"
    names = {app, app+".exe", "Start.sh"}
    entries = {item["path"]: item["sha256"] for item in b["files"]
               if PurePosixPath(item["path"]).name in names and item["role"] != "link"
               and item["archive"] == package["name"] and item["size"] > 0}
    assert entries and all(re.fullmatch(r"[a-f0-9]{64}", value) for value in entries.values())
    if spec["candidate"].get("executable"):
        assert entries[spec["candidate"]["executable"]] == spec["candidate"]["exe_sha256"]
    print("ENTRIES", app, number, json.dumps(dict(run=spec["candidate"]["run"],
          commit=spec["candidate"]["commit"], archive=package, entries=entries,
          previous=a["archives"], previous_commit=spec["previous"]["commit"], totals=b["totals"])), flush=True)
    print("PACKAGE", app, number, b["archives"], flush=True)
    print("AUDIT", app, number, json.dumps(dict(
        old=old, new=new, imports_added=sorted(after-before), imports_removed=sorted(before-after)
    )), flush=True)
    for kind, side in (("added", b), ("removed", a), ("changed", b)):
        index = {r["path"]: r for r in side["files"]}
        groups = Counter()
        for name in diff[kind]:
            row = index[name]
            groups[(row["role"], PurePosixPath(name).suffix.lower()[:14])] += 1
        print("GROUPS", app, number, kind, sorted(groups.items()), flush=True)
    if app == "Freeda" and any(p.endswith("libuuid.so.1") for p in diff["removed"]):
        for section in (a, b):
            print("UUID", [r["path"] for r in section["files"] if "uuid" in r["path"].lower()])
    if diff["notices"]:
        for part in (a,b):
            for r in part["files"]:
                if r["path"] in diff["notices"]:
                    print("NOTICE", app, number, r["path"], r["size"], r["sha256"], flush=True)


def main():
    assert __debug__
    assert package_name(r"ui-package\app.zip") == package_name("dist/app.zip") == "app.zip"
    assert package_name(r"ui-package\wrong.zip") != "app.zip"
    # Guard against treating an app-named archive root as an import of every file.
    imports = {"demo": ["main.py:1"], "numpy": ["main.py:2"]}
    for name in ("Demo/random.py", "Demo/Source/demo.py", "Demo/numpy.txt", "Demo/licenses/numpy.py"):
        assert not module_hints(PurePosixPath(name), "Demo", imports)
    assert module_hints(PurePosixPath("Demo/_internal/numpy/core.py"), "Demo", imports) == ["numpy"]
    assert module_hints(PurePosixPath("Demo/demo.py"), "Demo", imports) == ["demo"]
    allowed = json.loads(Path(__file__).with_name("package_references.json").read_text())
    # The three Windows-only inventories come from their dedicated packaging jobs.
    allowed = set(allowed) | {"SplatTricia", "DepthTricia", "DiaDoris"}
    entries = re.findall(r"\b([A-Za-z]+)=([0-9]+(?:,[0-9]+)*)\b", os.environ["NOTE"])
    assert entries and all(app in allowed for app, numbers in entries)
    failures = []
    checked = set()
    platforms = set()
    entry_count = files = 0
    for app, numbers in entries:
        for number in numbers.split(","):
            try:
                report = fetch(app, number)
                assert number not in checked
                inspect(app, number, report)
                platform = report["spec"]["platform"]
                assert (app,platform) not in platforms, (app,platform)
                platforms.add((app,platform))
                archives = report["candidate"]["archives"]
                assert len(archives)==1
                files += report["candidate"]["totals"]["files"]
                entry_count += sum(PurePosixPath(item["path"]).name in {app,app+".exe","Start.sh"}
                                   and item["role"] != "link" and item["size"] > 0
                                   for item in report["candidate"]["files"])
                checked.add(number)
            except Exception as exc:
                print("INCOMPLETE", app, number, repr(exc), flush=True)
                failures.append((app, number))
                if isinstance(exc, subprocess.CalledProcessError):
                    break
    print("COVERAGE", len({name for name,_ in platforms}), len(platforms), entry_count, files)
    print("CHECKED", len(checked), "INCOMPLETE", failures)
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
