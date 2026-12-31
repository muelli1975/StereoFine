"""Read only measured rectangles from a separate authenticated test run."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile

from package_sources import gh, require


def read_reference():
    build = json.loads(Path("ui-package/build.json").read_text(encoding="utf-8-sig"))
    repo = os.environ["GITHUB_REPOSITORY"]
    require(repo == build["repository"] == "muelli1975/" + build["app"])
    match = re.search(r"\[geometry\] (\d+) (\d+) ([0-9a-f]{64})\b", os.environ["NOTE"])
    require(match)
    run, artifact, binary = match.groups()
    ref = json.loads(gh("api", f"repos/{repo}/actions/runs/{run}"))
    require(ref["event"] == "push" and ref["head_branch"] == os.environ["GITHUB_REF_NAME"])
    require(ref["head_repository"]["full_name"] == repo and ref["conclusion"] == "success")
    base = f"repos/{repo}/actions/artifacts/{artifact}"
    meta = json.loads(gh("api", base))
    require(meta["workflow_run"]["head_sha"] == ref["head_sha"] and not meta["expired"])
    require(str(meta["workflow_run"]["id"]) == run and str(meta["id"]) == artifact)
    name = f'{build["app"]}-{build["version"]}-Windows-UI-Checks'
    require(meta["name"] in (name, name+"-probe"))
    with tempfile.TemporaryFile() as tmp:
        subprocess.run(["gh","api",base+"/zip"], stdout=tmp, check=True)
        tmp.seek(0)
        require("sha256:"+hashlib.file_digest(tmp,"sha256").hexdigest() == meta["digest"])
        tmp.seek(0)
        with zipfile.ZipFile(tmp) as z:
            require(z.namelist().count("results.json")==1 and z.getinfo("results.json").file_size < 8000000)
            rows = json.loads(z.read("results.json"))
    require(binary != build["exe_sha256"] and len(rows)==6)
    require({(row["target"],row["lang"]) for row in rows} ==
            {(d,l) for d in (96,120,144) for l in ("de","en")})
    for row in rows:
        require(row["exe_sha256"]==binary and row["target"]==row["window"]==row["monitor"])
        require(row["probe"]["complete"] and not row["probe"]["problems"])
    Path("geometry.json").write_text(json.dumps(rows),encoding="utf-8")
    print("GEOMETRY SOURCE",run,artifact,binary,flush=True)


if __name__ == "__main__":
    read_reference()
