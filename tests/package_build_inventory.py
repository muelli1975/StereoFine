"""Build-time archive comparison. Static references are hints, not proof of disuse."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

from package_manifest import digest


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("platform")
    parser.add_argument("archive")
    parser.add_argument("--licenses",action="store_true")
    args=parser.parse_args()
    repository=os.environ["GITHUB_REPOSITORY"]
    app=repository.split("/")[1]
    here=Path(__file__).resolve().parent
    table=json.loads((here/"package_references.json").read_text(encoding="utf-8"))
    assert app in table and repository=="muelli1975/"+app
    ref=table[app]
    name,checksum,run,variant=ref["packages"][args.platform]
    work=Path(".inventory")
    work.mkdir(exist_ok=True)
    package,=[p for p in Path.cwd().glob(args.archive) if p.is_file()]
    with package.open("rb") as f:
        sha=digest(f)
    cfg=dict(source=str(work/"candidate"),commit=os.environ["GITHUB_SHA"],run=os.environ["GITHUB_RUN_ID"],
             files=[[str(package.relative_to(Path.cwd())),sha]])
    if args.platform=="Windows_x64":
        build=json.loads((package.parent/"build.json").read_text(encoding="utf-8-sig"))
        for k,v in dict(app=app,repository=repository,version=os.environ["GITHUB_REF_NAME"].split("/")[1],
                        mode="regular",platform=args.platform,archive_sha256=sha,archive=package.name,
                        commit=cfg["commit"],run=cfg["run"]).items():
            assert build[k]==v,(k,build[k],v)
        cfg.update(executable=build["executable"],exe_sha256=build["exe_sha256"])
    print("PACKAGE",args.platform,package.name,sha,flush=True)
    base=work/"previous"
    assert subprocess.check_output(["git","-C",str(base),"rev-parse","HEAD"],text=True).strip()==ref["commit"]
    assert subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()==cfg["commit"]
    # Preserve the exact committed candidate, even if a build edits its checkout.
    subprocess.run(["git","archive","--format=zip","-o",str(work/"source.zip"),"HEAD","--","*.py"],check=True)
    with zipfile.ZipFile(work/"source.zip") as z:
        for member in z.infolist():
            if member.filename.endswith(".py"):
                z.extract(member,cfg["source"])
    subprocess.run(["gh","release","download","v"+ref["version"],"--repo",repository,
                    "--pattern",name,"--dir",str(work)],check=True)
    previous=dict(source=str(base),commit=ref["commit"],version=ref["version"],run=run,
                  platform_variant=variant,files=[[str(work/name),checksum]])
    spec=dict(app=app,platform=args.platform,previous=previous,candidate=cfg,check_license_cache=args.licenses)
    path=work/"spec.json"
    path.write_text(json.dumps(spec),encoding="utf-8")
    subprocess.run([sys.executable,str(here/"package_manifest.py"),str(path)],check=True)


if __name__=="__main__":
    main()
