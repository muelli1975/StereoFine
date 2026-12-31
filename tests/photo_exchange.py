"""Run with the ten repositories side-by-side, using each project's environment.

First execute python tests/photo_exchange.py StereoFine NEW_DIRECTORY to produce
the fixtures. Then run the same script with the consumer name and that directory.
An optional third argument specifies the checkout path for that consumer.
"""
from pathlib import Path
import ast
import sys
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import numpy as np
from PIL import Image, ImageCms
app = sys.argv[1]
photos = Path(sys.argv[2]).resolve()
base = Path(sys.argv[3]).resolve() if len(sys.argv) > 3 else Path(__file__).resolve().parents[2] / app
sys.path[:0] = [str(base), str(base / 'src')]
if app == 'StereoFine':
    photos.mkdir(parents=True)
x = np.arange(65536, dtype=np.uint16).reshape(128, 512)
rgb = np.stack([x, np.flip(x, 1), 65535 - x], axis=-1)
prof = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()

def extensions(path, key):
    for n in ast.parse(Path(path).read_text(encoding='utf-8')).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', None) == key:
            return ast.literal_eval(n.value)
    raise ValueError(key)

def pair(a, b):
    return np.concatenate([np.asarray(a), np.asarray(b)], 1)
if app == 'StereoFine':
    from stereofine import inputs as m, photo_profiles as pp
    for k, (_, ext) in pp.PROFILES.items():
        path = photos / (k + '_sbs' + ext)
        pp.write_photo(path, rgb, k, prof)
        with Image.open(path) as im:
            im.load()

    def read(p):
        r = m.load_stereo_single_file(p)
        return pair(r.left, r.right)
    ok = m.is_stereo_single_file
elif app == 'AnaChroma':
    from anachroma import inputs as m, high_precision as hp, export, matrices

    def ok(p):
        return p in m.discover(p.parent).files

    def read(p):
        a, b = m.load_pair(p)
        assert a.shape == b.shape == (128, 256, 3)
        with TemporaryDirectory() as output:
            export.export_image(p, Path(output) / 'ana.png', matrices.BUILTINS[0], export.SizeSpec())
        return hp.read_rgb(p)[0]
elif app == 'Freeda':
    from freeda import batch, render, inputs as m

    def ok(p):
        return any((i.source == p for i in batch.discover_files([p.parent])))

    def read(p):
        im = m.load_image(p)
        render.split_full_sbs(im)
        return im
elif app == 'TransCora':
    from transcora.core import images as m

    def ok(p):
        return p.suffix.lower() in m.EXTENSIONS

    def read(p):
        m.inspect(p)
        return m.normalized(p)
elif app == 'Dreamhild':
    import results as m
    filt = next((l for l in (base / 'app.py').read_text(encoding='utf-8').splitlines() if 'Bilddateien' in l and 'filetypes' in l))

    def ok(p):
        return '*' + p.suffix.lower() in filt

    def read(p):
        return m.open_image(p).image
elif app == 'RestoRenate':
    import imaging as m

    def ok(p):
        return p in m.collect(p.parent)

    def read(p):
        return m.open_photo(p)[0]
elif app == 'DiaDoris':
    from diadoris import render, model
    EXT = extensions(base / 'diadoris/app.py', 'IMAGE_EXTENSIONS')

    def ok(p):
        return p.suffix.lower() in EXT

    def read(p):
        project = model.Project()
        r = project.add_resource(p)
        return pair(*render.Renderer(project).pair(r.id))
elif app == 'Wigglinde':
    from wigglinde import processor as m, export_options

    def ok(p):
        return p in m.collect_files(p.parent)

    def read(p):
        return pair(*m.read_pair(p, export_options.WiggleOptions())[0])
elif app in ('SplatTricia', 'DepthTricia'):
    import importlib
    m = importlib.import_module(app.lower() + '.image_input')
    pp = importlib.import_module(app.lower() + '.photo_profiles')

    def ok(p):
        return p in m.collect_images(p.parent, False, photos.parent / 'not-in-input')

    def read(p):
        if app == 'SplatTricia':
            return m.load_work_image(p, 0)
        return m.load_render_image(p, SimpleNamespace(target_height=0, photos=pp.Photos(sbs='png16'), save_cross=False))
else:
    raise ValueError(app)
files = sorted(photos.glob('*_sbs.*'))
assert len(files) == 9
for path in files:
    assert ok(path), path
    image = np.asarray(read(path))[:, :, :3]
    assert image.shape == rgb.shape
    if path.stem in ('png16_sbs', 'tif16_sbs'):
        if app in ('StereoFine', 'AnaChroma', 'DepthTricia'):
            assert image.dtype == np.uint16
            np.testing.assert_array_equal(image, rgb)
        else:
            assert image.dtype == np.uint8
            np.testing.assert_allclose(image, rgb >> 8, atol=1)
    print(app, path.name, image.dtype, len(np.unique(image[:, :, 0])))
