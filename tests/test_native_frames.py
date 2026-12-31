"""Prevent startup failures from being dismissed as pre-map desktop frames."""
from importlib.util import module_from_spec,spec_from_file_location
from pathlib import Path
import unittest
from PIL import Image,ImageDraw

module=Path(__file__).resolve().parents[1]/".github/actions/release-desktop/visual.py"
spec=spec_from_file_location("visual",module)
visual=module_from_spec(spec)
spec.loader.exec_module(visual)


class FirstFrames(unittest.TestCase):
    def test_require_the_measured_root_and_two_prompt_visible_samples(self):
        black=Image.new("RGB",(384,224),"black")
        panel=Image.new("RGB",black.size,"#111111")
        painted=panel.copy()
        draw=ImageDraw.Draw(painted)
        for y in range(48,170,15):
            draw.rectangle((8,y,96,y+5),fill="white")
        ready=[(33,painted),(80,painted)]
        sequence=[(0,black)]+ready
        self.assertEqual(visual.visible_samples(sequence,black),ready)
        self.assertEqual(visual.visible_samples(sequence,None),sequence)
        self.assertEqual(visual.visible_samples(sequence,panel),sequence)
        self.assertEqual(visual.visible_samples([(0,painted)]+ready,painted),[(0,painted)]+ready)
        self.assertEqual(len(sequence),3)
        for missing in [[(0,black)],[(0,black),ready[0]],[(0,black),(151,painted),(210,painted)]]:
            with self.assertRaises(AssertionError):
                visual.visible_samples(missing,black)
        bounds=0,0,*black.size
        visual.check_panel(ready,bounds,black.size)
        partial=painted.copy()
        ImageDraw.Draw(partial).rectangle((0,65,112,185),fill="#111111")
        for bad in (panel, partial):
            frames=visual.visible_samples([(0,black),(20,bad)]+ready,black)
            with self.assertRaises(AssertionError):
                visual.check_panel(frames,bounds,black.size)
        with self.assertRaises(AssertionError):
            visual.check_panel(ready+[(110,black)]+ready,bounds,black.size)


if __name__=="__main__":
    unittest.main()
