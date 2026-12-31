"""Exercise identity, notices, file versions, duplicates and links without extraction."""
import io
from pathlib import Path
import tempfile
import tarfile
import unittest
import zipfile

from package_manifest import compare, digest, scan


class Inventory(unittest.TestCase):
    def test_mode_is_not_a_file_change(self):
        item=dict(path="App/LICENSE",sha256="aa",size=5,mode=0,role="notice")
        other=dict(item,mode=420)
        result=compare(dict(files=[item],packages={}),dict(files=[other],packages={}))
        self.assertEqual(result["mode_only"],["App/LICENSE"])
        self.assertFalse(result["notices"] or result["changed"])

    def test_inventory(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            (root/"app.py").write_text("import sample\nimportlib.import_module('other')\nasset='example.dat'\n")
            old=root/"previous.zip"
            with zipfile.ZipFile(old,"w") as archive:
                archive.writestr("App/sample/__init__.py","pass")
                archive.writestr("App/LICENSE.txt","original")
                archive.writestr("App/sample.dist-info/METADATA","Name: Example\nVersion: 1\nLicense: MIT\n")
            new=root/"current.tar.gz"
            with tarfile.open(new,"w:gz") as archive:
                for name,data in [("App/sample/__init__.py",b"new"),("App/example.dat",b"ok")]:
                    item=tarfile.TarInfo(name)
                    item.size=len(data)
                    archive.addfile(item, io.BytesIO(data))
                link=tarfile.TarInfo("App/alias")
                link.type=tarfile.SYMTYPE
                link.linkname="../absent"
                archive.addfile(link)
            with self.assertRaises(ValueError):
                scan("App",[(old,"0"*64)],root)
            def item(path):
                with path.open("rb") as f:
                    return path,digest(f)
            a=scan("App",[item(old)],root)
            b=scan("App",[item(new)],root)
            self.assertEqual(a["packages"]["App/sample.dist-info/METADATA"]["License"],"MIT")
            self.assertEqual(a["files"][0]["imports"],["sample"])
            self.assertEqual(b["files"][1]["literal"],"example.dat")
            self.assertEqual(b["files"][2]["target"],"../absent")
            self.assertEqual(a["totals"]["dynamic_calls"],1)
            diff=compare(a,b)
            self.assertEqual(diff["notices"],["App/LICENSE.txt"])
            self.assertEqual(diff["changed"],["App/sample/__init__.py"])
            self.assertEqual(diff["added"],["App/alias","App/example.dat"])
            self.assertFalse((root/"App").exists())
            both=scan("App",[item(new),item(old)],root)
            self.assertEqual(both["totals"]["duplicate_paths"],["App/sample/__init__.py"])
            self.assertEqual(both["totals"]["files"],6)


if __name__=="__main__":
    unittest.main()
