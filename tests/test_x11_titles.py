"""Check the title reader used by the native Linux package measurement."""
import os
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

DRIVER = Path(__file__).resolve().parents[1] / '.github/actions/release-desktop/unix.py'


@unittest.skipUnless(sys.platform.startswith('linux'), 'Linux package title reader')
class TitleTests(unittest.TestCase):
    def setUp(self):
        self.win = Mock()
        xlib = Mock()
        xlib.display.Display.return_value.intern_atom.side_effect = {'_NET_WM_NAME': 24, 'UTF8_STRING': 58}.__getitem__
        with patch.dict(os.environ, APP='StereoFine'), \
                patch.dict('sys.modules', Xlib=xlib, psutil=Mock()):
            self.read = runpy.run_path(str(DRIVER))['window_title']

    def test_native_utf8(self):
        label = 'RestoRenate – 1.8'
        self.win.get_wm_name.return_value = label.encode().decode('latin-1')
        self.win.get_full_property.return_value = SimpleNamespace(property_type=58, format=8, value=label.encode())
        self.assertEqual(self.read(self.win), label)
        self.win.get_full_property.assert_called_once_with(24, 58)
        self.win.get_wm_name.assert_not_called()

    def test_legacy_or_invalid_property(self):
        self.win.get_wm_name.return_value = 'Größe'
        for prop in (None, SimpleNamespace(property_type=31, format=8, value=b'abc'),
                     SimpleNamespace(property_type=58, format=32, value=b'abc'),
                     SimpleNamespace(property_type=58, format=8, value=b'\xff')):
            with self.subTest(prop=prop):
                self.win.get_full_property.return_value = prop
                self.assertEqual(self.read(self.win), 'Größe')


if __name__ == '__main__':
    unittest.main()
