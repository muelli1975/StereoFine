"""Exercise the actual photo entry point and reject accidental animation flattening."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from stereofine import inputs as loader


class PhotoImportTests(unittest.TestCase):
    def test_still_and_animation(self):
        with TemporaryDirectory() as d:
            folder = Path(d).resolve()
            path = folder / 'test_sbs.AVIF'
            photo = Image.new('RGB', (32, 16), (40, 50, 180))
            photo.save(path, quality=60, subsampling='4:4:4')
            self.assertTrue(path in loader.list_stereo_single_files(folder))
            result = loader.load_stereo_single_file(path).left
            size = result.size if isinstance(result, Image.Image) else result.shape[1::-1]
            self.assertEqual(size, (16, 16))
            for suffix in ('.AVIF', '.WEBP', '.PNG'):
                with self.subTest(suffix=suffix):
                    animation = path.with_suffix(suffix)
                    photo.save(animation, save_all=True, duration=[33, 34],
                               append_images=[Image.new('RGB', photo.size, 'red')])
                    with self.assertRaisesRegex(loader.InputError, 'Animierte Bilder'):
                        loader.load_stereo_single_file(animation)


if __name__ == '__main__':
    unittest.main()
