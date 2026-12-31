"""Reject ambiguous names, stale commits and mismatched attempt artifacts."""
import unittest
from package_sources import select_artifact


class ArtifactTests(unittest.TestCase):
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
