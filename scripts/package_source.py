"""Package and verify canonical release sources without local user state."""
from __future__ import annotations

import io
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_FILES = set(json.loads((ROOT / "scripts/package_files.json").read_text(encoding="utf-8"))["source"])


def included(name: str) -> bool:
    return name in SOURCE_FILES


def committed_sources() -> tuple[str, dict[str, bytes]]:
    repository_root = subprocess.check_output(
        ["git", "rev-parse", "--show-toplevel"], cwd=ROOT, text=True).strip()
    if Path(repository_root).resolve() != ROOT:
        raise subprocess.CalledProcessError(1, "source directory is not the repository root")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    # Read raw blobs: unlike git archive, cat-file never applies checkout
    # conversion rules (including core.autocrlf on Windows).
    tree = subprocess.check_output(["git", "ls-tree", "-rz", "--full-tree", "HEAD"], cwd=ROOT)
    entries = []
    for record in tree.split(b"\0"):
        if not record:
            continue
        metadata, name_bytes = record.split(b"\t", 1)
        _, kind, sha = metadata.split()
        name = name_bytes.decode("utf-8")
        if kind == b"blob" and included(name):
            entries.append((name, sha))
    data = subprocess.check_output(
        ["git", "cat-file", "--batch"], cwd=ROOT,
        input=b"".join(sha + b"\n" for _, sha in entries),
    )
    stream = io.BytesIO(data)
    files = {}
    for name, sha in entries:
        actual_sha, kind, length = stream.readline().split()
        content = stream.read(int(length))
        if actual_sha != sha or kind != b"blob" or len(content) != int(length) or stream.read(1) != b"\n":
            raise RuntimeError("Invalid Git source blob response.")
        files[name] = content
    if "StereoFine.py" not in files:
        raise subprocess.CalledProcessError(1, "git archive")
    if missing := SOURCE_FILES.difference(files):
        raise RuntimeError(f'Missing committed release sources: {sorted(missing)}')
    return commit, files


def unpacked_sources() -> tuple[str, dict[str, bytes]]:
    files = {p.relative_to(ROOT).as_posix(): p.read_bytes()
             for p in ROOT.rglob("*") if p.is_file() and included(p.relative_to(ROOT).as_posix())}
    source_commit = ROOT / "SOURCE_COMMIT.txt"
    basis = source_commit.read_text().strip() if source_commit.exists() else "unknown"
    commit = basis if basis.startswith("source snapshot") else "source snapshot based on " + basis
    return commit, files


def verify(destination: Path) -> None:
    try:
        commit, expected = committed_sources()
    except (OSError, subprocess.CalledProcessError):
        commit, expected = unpacked_sources()
    expected["SOURCE_COMMIT.txt"] = (commit + "\n").encode()
    actual = {p.relative_to(destination).as_posix(): p for p in destination.rglob("*") if p.is_file()}
    if actual.keys() != expected.keys():
        raise RuntimeError("Source snapshot file inventory differs from the release commit.")
    for name, content in expected.items():
        if actual[name].read_bytes() != content:
            raise RuntimeError(f"Source snapshot differs from release commit: {name}")
    print(f"Verified {len(expected)} canonical source files for {commit}")


def main(destination: Path) -> None:
    try:
        commit, files = committed_sources()
        dirty = subprocess.check_output(
            ["git", "status", "--porcelain", "--", *sorted(SOURCE_FILES)],
            cwd=ROOT, text=True,
        )
        if dirty.strip():
            raise RuntimeError("Release sources have local changes; commit them before packaging:\n" + dirty.strip())
    except (OSError, subprocess.CalledProcessError):
        # Rebuilding an unpacked source distribution without a Git repository.
        commit, files = unpacked_sources()
    destination.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        # Raw Git blobs preserve canonical bytes even on Windows EOL checkouts.
        target.write_bytes(content)
    (destination / "SOURCE_COMMIT.txt").write_bytes((commit + "\n").encode())


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--verify":
        verify(Path(sys.argv[2]).resolve())
    else:
        main(Path(sys.argv[1]).resolve())

