"""Round-trip checks independent of model and graphics hardware."""
import tempfile
import unittest
from pathlib import Path
from stereofine.photo_profiles import Photos, PROFILES, write_photo


class TestOutputs(unittest.TestCase):
    def test_selection(self):
        defaults = Photos()
        self.assertEqual((defaults.sbs, defaults.anaglyph, defaults.cross), ('jpg95', 'jpg90', 'jpg90'))
        self.assertEqual(Photos.load({'sbs_suffix': '../outside'}), defaults)
        self.assertEqual(Photos.load({'sbs': 'bad'}), defaults)
        options = Photos(enabled=False, sbs='png16', sbs_suffix='-lr', cross='lossless')
        self.assertEqual(Photos.load(options.dump()), options)
        self.assertEqual(options.paths(Path('out'), 'img', True),
                         (Path('out/sbs/img-lr.png'), None, Path('out/cross/img_cross.webp')))

    def test_encoders(self):
        import numpy as np
        from PIL import Image, JpegImagePlugin
        from stereofine.anaglyph import make_anaglyph
        ramp = np.repeat((np.arange(4096, dtype=np.uint16) * 16).reshape(64, 64, 1), 3, axis=2)
        for gray in [True, False]:
            result = make_anaglyph(ramp, ramp, gray=gray)
            self.assertEqual(result.dtype, np.uint16)
            self.assertGreater(len(np.unique(result)), 256)
        with tempfile.TemporaryDirectory() as folder:
            for key, (_, ext) in PROFILES.items():
                target = Path(folder) / (key + ext)
                write_photo(target, ramp, key)
                with Image.open(target) as img:
                    img.load()
                    self.assertEqual(img.size, (64, 64))
                    if key.startswith('jpg'):
                        self.assertEqual(JpegImagePlugin.get_sampling(img), 0)
                    if key == 'tif16':
                        self.assertEqual(img.tag_v2[258], (16, 16, 16))
                    if key == 'png16':
                        self.assertEqual(target.read_bytes()[24:26], bytes([16, 2]))

    def test_lossless_pair_and_disabled_anaglyph(self):
        import numpy as np
        import tifffile
        import cv2
        from stereofine.export import save_pair_outputs
        from stereofine.settings import AppSettings
        from unittest.mock import patch
        a = np.arange(48 * 64 * 3, dtype=np.uint16).reshape(48, 64, 3)
        b = a[:, ::-1].copy()
        options = Photos(enabled=False, sbs='tif16', sbs_suffix='_cs', cross='png16')
        prefs = AppSettings.from_dict({'photos': options.dump()})
        self.assertEqual(Photos.load(prefs.to_dict()['photos']), options)
        self.assertIsNone(prefs.restored_defaults().photos)
        with tempfile.TemporaryDirectory() as folder, patch(
                'stereofine.export.copy_metadata_without_preview_or_orientation') as exif:
            result = save_pair_outputs(a, b, Path(folder), 'pair', save_cross=True, photos=options)
            self.assertIsNone(result.anaglyph_path)
            self.assertEqual(result.sbs_path.name, 'pair_cs.tif')
            exif.assert_called_once()
            self.assertEqual(exif.call_args.args[1], result.sbs_path)
            np.testing.assert_array_equal(tifffile.imread(result.sbs_path), np.concatenate((a, b), axis=1))
            png = cv2.imdecode(np.fromfile(result.cross_path, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
            np.testing.assert_array_equal(png[:, :, ::-1], np.concatenate((b, a), axis=1))


class SavedPrecision(unittest.TestCase):
    def test_preference_to_file(self):
        import numpy as np
        import tifffile
        from stereofine.settings import AppSettings
        from stereofine.export import save_pair_outputs
        for key in (None, 'tif', 'tif16'):
            data = {'tiff_sbs': True}
            if key:
                data['photos'] = Photos(sbs=key).dump()
            saved = AppSettings.from_dict(data).to_dict()
            self.assertNotIn('tiff_sbs', saved)
            profile = Photos.load(AppSettings.from_dict(saved).photos)
            self.assertEqual(profile.sbs, key or 'tif16')
            for dtype in (np.uint8, np.uint16):
                left = np.arange(3072).astype(dtype).reshape(32, 32, 3)
                right = left[:, ::-1].copy()
                with tempfile.TemporaryDirectory() as folder:
                    output = save_pair_outputs(left, right, Path(folder), 'sample',
                                               photos=profile, output_mode='sbs')
                    pixels = tifffile.imread(output.sbs_path)
                    self.assertEqual(pixels.dtype, np.uint8 if key == 'tif' else np.uint16)
                    if key != 'tif':
                        expected = np.concatenate((left, right), axis=1).astype(np.uint16)
                        np.testing.assert_array_equal(pixels, expected * (257 if dtype == np.uint8 else 1))

    def test_explicit_choices_win_and_inactive_suffix_survives(self):
        from stereofine.settings import AppSettings
        profile = Photos(sbs='png16', enabled=False, sbs_suffix='_lr')
        prefs = AppSettings.from_dict(dict(photos=profile.dump(), tiff_sbs=True,
            save_anaglyph=True, use_custom_sbs_suffix=False, sbs_suffix='_prior'))
        self.assertFalse(prefs.save_anaglyph)
        self.assertTrue(prefs.use_custom_sbs_suffix)
        self.assertEqual(prefs.sbs_suffix, '_lr')
        prefs.use_custom_sbs_suffix = False
        restored = AppSettings.from_dict(prefs.to_dict())
        self.assertEqual(restored.sbs_suffix, '_lr')
        self.assertFalse(restored.use_custom_sbs_suffix)
        self.assertEqual(Photos.load(restored.photos), Photos(sbs='png16', enabled=False))
        legacy = AppSettings.from_dict(dict(tiff_sbs=True, save_anaglyph=False,
            use_custom_sbs_suffix=True, sbs_suffix='_ll'))
        self.assertEqual(Photos.load(legacy.to_dict()['photos']),
                         Photos(sbs='tif16', enabled=False, sbs_suffix='_ll'))
