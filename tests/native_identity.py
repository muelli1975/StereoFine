"""Cross-check existing inventories against their actual native package jobs.

Only inspect JSON. Do not launch either archive or trust the current branch
as evidence for a previous package. An unrelated job in the same run can
have its own outcome, so match the packaging jobs explicitly.
"""
import gzip
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import PurePosixPath
import re
import subprocess
from zipfile import ZipFile


def gh(*args):
    return subprocess.check_output(["gh", "api", *args])


def read_inventory(data, claimed, wanted, run, commit):
    assert claimed == "sha256:" + sha256(data).hexdigest(), "artifact hash"
    with ZipFile(BytesIO(data)) as z:
        item, = z.infolist()
        assert item.filename == "inventory.json.gz" and item.file_size < 8_000_000
        with gzip.GzipFile(fileobj=z.open(item)) as f:
            doc = json.loads(f.read(64_000_000))
            assert not f.read(1)
    spec = doc["spec"]
    candidate = spec["candidate"]
    assert (spec["app"], spec["platform"]) == wanted
    assert (candidate["run"], candidate["commit"]) == (run, commit)
    path, = candidate["files"]
    package, = doc["candidate"]["archives"]
    assert len(path) == 2 and path[1] == package["sha256"]
    assert PurePosixPath(path[0]).name == package["name"]
    assert re.fullmatch("[a-f0-9]{64}", package["sha256"])
    totals = doc["candidate"]["totals"]
    assert not totals["duplicate_paths"] and not totals["parse_errors"]
    entries = {}
    for item in doc["candidate"]["files"]:
        name = PurePosixPath(item["path"])
        if name.name in (wanted[0], "Start.sh") and item["role"] != "link":
            assert item["archive"] == package["name"] and item["size"] > 0
            assert re.fullmatch("[a-f0-9]{64}", item["sha256"])
            assert str(name) not in entries
            entries[str(name)] = item["sha256"]
    assert entries, "missing entry point"
    return dict(app=wanted[0], platform=wanted[1], run=run, commit=commit,
                archive=package["name"], archive_sha256=package["sha256"],
                entries=entries, bytes=totals["bytes"], files=totals["files"])


def main():
    if not __debug__:
        raise RuntimeError("Assertions are required")
    repo = os.environ["GITHUB_REPOSITORY"]
    owner, app = repo.split("/")
    assert owner == "muelli1975"
    run, = re.findall(r"\[identity-test\] (\d+)\b", os.environ["NOTE"])
    root = f"repos/{repo}/actions"
    url = f"{root}/runs/{run}"
    info = json.loads(gh(url))
    assert info["head_repository"]["full_name"] == repo and info["event"] == "push"
    assert info["head_branch"] == os.environ["GITHUB_REF_NAME"]
    commit = info["head_sha"]
    jobs = json.loads(gh(url+"/jobs?per_page=100"))
    archives = json.loads(gh(url+"/artifacts?per_page=100"))
    assert len(jobs["jobs"]) == jobs["total_count"]
    assert len(archives["artifacts"]) == archives["total_count"]
    for platform, pattern in (("Linux_x64", "ubuntu-"), ("macOS_Intel", "macos-15-intel"),
                              ("macOS_AppleSilicon", r"macos-(15|26)(?!-intel)")):
        job, = [j for j in jobs["jobs"] if re.search(pattern, j["name"])]
        assert job["head_sha"] == commit and job["conclusion"] == "success", job["name"]
        entry, = [a for a in archives["artifacts"] if a["name"] == f"{app}-{platform}-contents"]
        assert not entry["expired"] and entry["size_in_bytes"] < 10_000_000
        data = gh(f"{root}/artifacts/{entry['id']}/zip")
        obj = read_inventory(data, entry["digest"], (app,platform), run, commit)
        obj.update(job=job["id"], attempt=job["run_attempt"], inventory=entry["id"],
                   version=info["head_branch"].split("/")[-1], mode="regular", status="success")
        print("NATIVE_IDENTITY", json.dumps(obj), flush=True)


if __name__ == "__main__":
    main()
