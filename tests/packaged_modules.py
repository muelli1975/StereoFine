"""Read application modules directly from a verified PyInstaller executable."""
import importlib.util
import sys


def load_shipped(exe, names=("wigglinde", "diadoris", "transcora"), *, resource_dir=None):
    dist = resource_dir or exe.parent
    from PyInstaller.archive.readers import CArchiveReader
    pyz = CArchiveReader(str(exe)).open_embedded_archive("PYZ.pyz")

    class Modules:
        def find_spec(self, name, path=None, target=None):
            if name.split(".")[0] in names:
                assert name in pyz.toc, name
                return importlib.util.spec_from_loader(name, self, is_package=pyz.toc[name][0] in (1, 3))

        def create_module(self, spec):
            return None

        def exec_module(self, module):
            name = module.__name__
            module.__file__ = str(dist.joinpath(*name.split("."))) + ".py"
            code = pyz.extract(name)
            if code is not None:
                exec(code, module.__dict__)

    loader = Modules()
    sys.meta_path.insert(0, loader)
    return loader
