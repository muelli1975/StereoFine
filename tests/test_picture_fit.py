import unittest
from stereofine.theme import preview_size


class PictureFit(unittest.TestCase):
    def test_fitted_surround(self):
        for size, expected in (((1920, 1080), ((1150, 647), 36)),
                               ((1080, 1920), ((387, 688), 16)),
                               ((1024, 1024), ((676, 676), 22))):
            self.assertEqual(preview_size(size, (1280, 720)), expected)
