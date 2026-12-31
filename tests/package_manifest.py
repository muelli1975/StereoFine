"""Read-only inventory of authenticated package bytes. Never import or unpack a package."""
import argparse
import ast
from collections import Counter, defaultdict
from email.parser import BytesParser
import gzip
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import tarfile
import zipfile


def digest(stream):
    return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(path, expected):
    with path.open("rb") as stream:
        if digest(stream) != expected:
            raise ValueError(f"Archive digest mismatch for {path.name}")


def role(path, app):
    p = PurePosixPath(path.lower())
    if "__pycache__" in p.parts and p.suffix in {".pyc",".pyo"}:
        return "bytecode-cache"
    if p.suffix in {".py",".pyc",".pyw"} and "licenses" not in p.parts:
        return "python"
    if re.search(r"licen[sc]e|third.party|copying|notice|copyright|legal", str(p)):
        return "notice"
    if p.name in {app.lower(), app.lower()+".exe", "app.py", "__main__.py"}:
        return "entry"
    if p.suffix in {".gguf",".ckpt",".onnx",".pth",".safetensors",".pt",".bin"}:
        return "model-or-data"
    if p.name.split(".")[0] in {"ffmpeg","ffprobe","exiftool","cwebp","avifenc","gifski","magick","llama-server"}:
        return "tool"
    if p.suffix in {".pyd",".dll",".dylib",".exe",".so"} or ".so." in p.name:
        return "binary"
    if any(x.endswith((".dist-info",".egg-info")) for x in p.parts):
        return "metadata"
    if p.suffix in {".py",".pyc",".pyw"}:
        return "python"
    return "resource"


def consumers(root):
    imports, literals, dynamic, failures = defaultdict(set), defaultdict(set), set(), []
    for path in sorted(root.rglob("*.py")):
        name = path.relative_to(root)
        if set(name.parts) & {"tests","vendor","third_party",".git",".venv","build","dist"} or path.is_symlink():
            continue
        try:
            tree = ast.parse(path.read_bytes(), str(name))
        except (SyntaxError, ValueError) as error:
            failures.append([str(name), str(error)])
            continue
        for node in ast.walk(tree):
            at = f"{name}:{getattr(node,'lineno',0)}"
            if isinstance(node, ast.Import):
                for x in node.names:
                    imports[x.name.split(".")[0].lower()].add(at)
            if isinstance(node, ast.ImportFrom):
                if node.module:
                    imports[node.module.split(".")[0].lower()].add(at)
                if node.level:
                    for x in node.names:
                        imports[x.name.lower()].add(at)
            if isinstance(node, ast.Call) and getattr(node.func,"attr",getattr(node.func,"id","")) in {
                "import_module","__import__","find_spec","CDLL","WinDLL","LoadLibrary","Popen","run",
                "entry_points","load_library","spec_from_file_location","add_dll_directory"
            }:
                dynamic.add(at)
            if isinstance(node, ast.Constant) and isinstance(node.value,str) and 2<len(node.value)<260:
                token = node.value.lower().replace("\\","/").rsplit("/",1)[-1]
                if re.fullmatch(r"[\w.+ -]+", token):
                    literals[token].add(at)
    return dict(imports={k:sorted(v) for k,v in imports.items()},
                literals={k:sorted(v) for k,v in literals.items()},
                dynamic=sorted(dynamic), parse_errors=failures)


def module_hints(path, app, imports):
    """Static hints only. The archive root must never count as a Python package."""
    parts = list(path.parts)
    if parts and parts[0].casefold() == app.casefold():
        parts.pop(0)
    if any(p.lower() in {"source", "licenses", "docs", ".github", "tests", "__pycache__"}
           or p.endswith((".dist-info", ".egg-info")) for p in parts):
        return []
    if path.suffix.lower() not in {".pyd", ".py", ".pyc", ".pyw", ".so", ".dll", ".dylib"}:
        return []
    keys = {p.lower() for p in parts[:-1] if p.isidentifier() and p.lower() not in
            {"_internal", "runtime", "lib", "python", "bin", "contents", "resources", "macos", "frameworks"}}
    if parts:
        keys.add(parts[-1].lower().split(".")[0])
    return sorted(keys.intersection(imports))


def inspect_entry(name, size, mode, stream, app, links, packages, archive, target=None):
    if target is not None:
        sha = hashlib.sha256(target.encode()).hexdigest()
    else:
        sha = digest(stream)
    path = PurePosixPath(name.replace("\\","/"))
    if path.is_absolute() or ".." in path.parts or not path.name:
        raise ValueError(name)
    if target is None and path.name=="METADATA" and path.parent.name.endswith(".dist-info") and size<=4_000_000:
        stream.seek(0)
        meta = BytesParser().parsebytes(stream.read(), headersonly=True)
        packages[str(path)] = {k:str(meta.get(k,""))[:400] for k in ("Name","Version","License","License-Expression")}
        packages[str(path)]["License-File"] = meta.get_all("License-File",[])
    sources = module_hints(path, app, links["imports"])
    literal = path.name.lower() if path.name.lower() in links["literals"] else None
    item = dict(path=str(path), size=size, sha256=sha, mode=mode, archive=archive,
                role="link" if target is not None else role(name,app), imports=sources, literal=literal)
    if target is not None:
        item["target"]=target
    return item


def scan(app, paths, source):
    if not source.is_dir() or not any(source.rglob('*.py')):
        raise ValueError(f'No source for {app}')
    links = consumers(source)
    packages, files, archives = {}, [], []
    for path, expected in paths:
        verify(path,expected)
        archives.append(dict(name=path.name,size=path.stat().st_size,sha256=expected))
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as z:
                for m in z.infolist():
                    if m.is_dir():
                        continue
                    with z.open(m) as stream:
                        mode=m.external_attr >> 16
                        target=stream.read().decode("utf-8","replace") if stat.S_ISLNK(mode) else None
                        files.append(inspect_entry(m.filename,m.file_size,mode,stream,app,links,packages,path.name,target))
        else:
            with tarfile.open(path,"r:*") as tar:
                for m in tar:
                    if m.isdir():
                        continue
                    if m.islnk() or m.issym():
                        files.append(inspect_entry(m.name,m.size,m.mode,None,app,links,packages,path.name,m.linkname))
                    elif m.isfile():
                        with tar.extractfile(m) as stream:
                            files.append(inspect_entry(m.name,m.size,m.mode,stream,app,links,packages,path.name))
                    else:
                        raise ValueError(m.name)
    if not files:
        raise ValueError("Empty inventory")
    counts=Counter(x["path"] for x in files)
    evidence={x["literal"] for x in files if x["literal"]}
    links["literals"]={k:v for k,v in links["literals"].items() if k in evidence}
    totals=dict(files=len(files), bytes=sum(x["size"] for x in files), roles=Counter(x["role"] for x in files),
                duplicate_paths=[k for k,v in counts.items() if v>1], distributions=len(packages),
                dynamic_calls=len(links["dynamic"]), parse_errors=len(links["parse_errors"]))
    return dict(archives=archives, files=files, packages=packages, consumers=links, totals=totals)


def compare(old,new):
    def index(data):
        rows=defaultdict(list)
        for f in data["files"]:
            rows[f["path"]].append((f["sha256"],f["size"],f["mode"],f["role"]))
        return rows
    a,b=index(old),index(new)
    added=sorted(b.keys()-a.keys())
    removed=sorted(a.keys()-b.keys())
    changed=sorted(k for k in a.keys() & b.keys() if [v[:2] for v in a[k]]!=[v[:2] for v in b[k]])
    mode_only=sorted(k for k in (a.keys() & b.keys()) - set(changed) if a[k]!=b[k])
    notices=[k for k in added+removed+changed if any(r[-1]=="notice" for r in a.get(k,[])+b.get(k,[]))]
    packages=[k for k in sorted(old["packages"].keys() | new["packages"].keys())
              if old["packages"].get(k)!=new["packages"].get(k)]
    return dict(added=added,removed=removed,changed=changed,notices=notices,metadata=packages,mode_only=mode_only)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("spec",type=Path)
    parser.add_argument("--out",type=Path,default=Path("inventory.json.gz"))
    args=parser.parse_args()
    spec=json.loads(args.spec.read_text(encoding="utf-8"))
    report={"spec":spec}
    for side in ("previous","candidate"):
        cfg=spec[side]
        report[side]=scan(spec["app"],[(Path(path),sha) for path,sha in cfg["files"]],Path(cfg["source"]))
        if cfg.get("executable"):
            matches=[x for x in report[side]["files"] if x["path"]==cfg["executable"]]
            if len(matches)!=1 or matches[0]["sha256"]!=cfg["exe_sha256"]:
                raise ValueError("Executable mismatch")
        print("INVENTORY",side,json.dumps(report[side]["totals"],ensure_ascii=True)[:1400],flush=True)
    changes=report["difference"]=compare(report["previous"],report["candidate"])
    for kind,paths in changes.items():
        print("DIFF",kind,len(paths),json.dumps(paths[:12],ensure_ascii=True)[:1500])
    if spec.get("check_license_cache"):
        def notices(side):
            return {f["path"]:f["sha256"] for f in report[side]["files"]
                    if "/licenses/" in f["path"].lower() and f["role"]!="bytecode-cache"}
        a,b = notices("previous"),notices("candidate")
        assert a and b, "Missing license tree"
        cache=[x["path"] for x in report["candidate"]["files"]
               if "/licenses/" in x["path"].lower() and x["role"]=="bytecode-cache"]
        print("LICENSE CHECK",len(a),len(b),"cache",len(cache),"absent",sorted(a.keys()-b.keys())[:12])
        assert not cache and not (a.keys()-b.keys()), "License tree incomplete or polluted by generated caches"
    with gzip.open(args.out,"wt",encoding="utf-8") as f:
        json.dump(report,f,ensure_ascii=False,sort_keys=True)


if __name__=="__main__":
    main()
