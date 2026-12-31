"""Prepare an authenticated regular Windows artifact and its declared predecessor."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import shutil
import tempfile
import zipfile


def require(value):
    if not value:
        raise ValueError("Missing or inconsistent package evidence")


def gh(*args):
    return subprocess.check_output(["gh",*args],text=True)


def select_artifact(items, run, commit, name, requested=None):
    matches = [item for item in items if item["name"] == name and not item["expired"]
               and (not requested or str(item["id"]) == requested)]
    require(len(matches) == 1)
    item = matches[0]
    require(str(item["workflow_run"]["id"]) == run and item["workflow_run"]["head_sha"] == commit)
    return item["id"]


def check_wrapper(wrapper, expected):
    files = wrapper.namelist()
    archives = [path for path in files if re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*[.]zip", path)]
    require(len(archives) == 1 and len(files) == 3)
    require(set(files) == {"build.json", "SHA256SUMS.txt", archives[0]})
    require(wrapper.getinfo("SHA256SUMS.txt").file_size <= 1024)
    require(wrapper.read("SHA256SUMS.txt").decode("ascii").splitlines() == [f"{expected}  {archives[0]}"])


def fetch_package(repository, run, commit, name, requested, expected):
    listing = json.loads(gh("api", f"repos/{repository}/actions/runs/{run}/artifacts?per_page=100"))
    require(listing["total_count"] == len(listing["artifacts"]))
    number = select_artifact(listing["artifacts"], run, commit, name, requested)
    print("PACKAGE ARTIFACT", number, name, flush=True)
    with tempfile.TemporaryFile() as stream:
        subprocess.run(["gh", "api", f"repos/{repository}/actions/artifacts/{number}/zip"],
                       check=True, stdout=stream)
        stream.seek(0)
        with zipfile.ZipFile(stream) as wrapper:
            check_wrapper(wrapper, expected)
            Path("current").mkdir()
            for member in wrapper.infolist():
                path = member.filename
                with wrapper.open(member) as source, Path("current", path).open("xb") as dest:
                    shutil.copyfileobj(source, dest, 1024 * 1024)


if __name__=="__main__":
    repository=os.environ["GITHUB_REPOSITORY"]
    app=repository.split("/")[1]
    require(repository=="muelli1975/"+app)
    startup=sys.argv[1:]==["--startup"]
    tag="startup" if startup else "(?:inventory|response)"
    m=re.search(r"\["+tag+r"-test\] ([0-9]+) ([0-9a-f]{64})\b",os.environ["NOTE"])
    require(m)
    run,expected=m.groups()
    info=json.loads(gh("api",f"repos/{repository}/actions/runs/{run}"))
    require(info["head_repository"]["full_name"]==repository and info["head_branch"]==os.environ["GITHUB_REF_NAME"])
    require(info["event"]=="push" and re.fullmatch("[0-9a-f]{40}",info["head_sha"]))
    version=info["head_branch"].split("/")[1]
    artifact=f"{app}-{version}-Windows-Test-regular"
    if app=="TransCora":
        artifact=f"{app}-{version}-Windows-regular-{run}-{info['run_attempt']}"
    if app=="SplatTricia":
        artifact=f"{app}-{version}-Windows-Test"
    ids = re.findall(r"\[artifact-id\] ([0-9]+)\b", os.environ["NOTE"])
    require(len(ids) <= 1)
    fetch_package(repository, run, info["head_sha"], artifact, ids[0] if ids else None, expected)
    build=json.loads(Path("current/build.json").read_text(encoding="utf-8-sig"))
    for key,value in dict(app=app,repository=repository,version=version,run=run,platform="Windows_x64",
                          commit=info["head_sha"],mode="regular",archive_sha256=expected).items():
        require(build[key]==value)
    package,=Path("current").glob("*.zip")
    require(package.name==build["archive"])
    if startup:
        with package.open("rb") as stream:
            require(hashlib.file_digest(stream,"sha256").hexdigest()==expected)
        Path("current").rename("ui-package")
        print("VERIFIED",json.dumps(build))
        sys.exit(0)
    ref=json.loads(os.environ["PREDECESSOR"])
    base=[]
    if app=="DiaDoris":
        gh("run","download",ref["run"],"-R",repository,"-n","DiaDoris-Test-Windows","-D","prior")
    for name,sha in ref["files"]:
        if app!="DiaDoris":
            gh("release","download","v"+ref["version"],"-R",repository,"-p",name,"-D","prior")
        path,=Path("prior").rglob(name)
        base.append([str(path),sha])
    spec=dict(app=app, platform="Windows_x64",
              candidate=dict(source="new-code",commit=info["head_sha"],run=run,files=[[str(package),expected]],
                             executable=build["executable"],exe_sha256=build["exe_sha256"]),
              previous=dict(source="old-code",commit=ref["commit"],version=ref["version"],
                            files=base,origin=ref.get("run","v"+ref["version"])))
    Path("inventory-spec.json").write_text(json.dumps(spec),encoding="utf-8")
    with open(os.environ["GITHUB_OUTPUT"],"a") as out:
        print("candidate="+info["head_sha"],file=out)
        print("previous="+ref["commit"],file=out)
