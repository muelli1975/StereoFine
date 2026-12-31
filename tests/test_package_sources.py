"""Reject ambiguous names, stale commits and mismatched attempt artifacts."""
from io import BytesIO
import unittest
from zipfile import ZipFile
from package_sources import check_wrapper, select_artifact


class ArtifactTests(unittest.TestCase):
    def test_regular_wrapper(self):
        name = "DepthTricia_1.1_Windows_x64_regular_52905745989-2_7abfcb6ca6dc.zip"
        sha = "a" * 64
        for archive, checksum, extra in [(name, sha, None), ("../bad.zip", sha, None),
                                         (name, "b" * 64, None), (name, sha, "more.zip"),
                                         (name, sha, "../bad.txt"), (name, sha, "unknown.txt")]:
            with self.subTest(archive=archive, checksum=checksum, extra=extra), ZipFile(BytesIO(), "w") as wrapper:
                wrapper.writestr(archive, b"")
                wrapper.writestr("build.json", "{}")
                wrapper.writestr("SHA256SUMS.txt", f"{checksum}  {archive}\r\n")
                if extra:
                    wrapper.writestr(extra, b"")
                if (archive, checksum, extra) == (name, sha, None):
                    check_wrapper(wrapper, sha)
                else:
                    with self.assertRaises(ValueError):
                        check_wrapper(wrapper, sha)

    def test_repeat_uses_explicit_number(self):
        run = dict(id=42, head_sha="a"*40)
        item = dict(name="app", id=20, expired=False, workflow_run=run)
        again = dict(item, id=10)
        self.assertEqual(select_artifact([item], "42", run["head_sha"], "app"), 20)
        for entries in ([item, again], [again, item]):
            self.assertEqual(select_artifact(entries, "42", run["head_sha"], "app", "10"), 10)
            for number in (None, "99"):
                with self.assertRaises(ValueError):
                    select_artifact(entries, "42", run["head_sha"], "app", number)
        for change in (dict(expired=True), dict(name="other"), dict(workflow_run=dict(run,id=43)),
                       dict(workflow_run=dict(run,head_sha="b"*40))):
            with self.assertRaises(ValueError):
                select_artifact([dict(item, **change)], "42", run["head_sha"], "app", "20")


if __name__ == "__main__":
    unittest.main()
