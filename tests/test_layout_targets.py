"""Keep old coordinates separate from verified live selector reports."""
import copy
import unittest

from layout_targets import menu_plan, popup_status, prerequisite


class LayoutTargets(unittest.TestCase):
    def setUp(self):
        self.field = [".menu", "Combobox", "Deutsch", 45, 81, [5, 6, 96, 28]]
        self.row = {"probe": {"fields": [self.field]}, "menus": [
            dict(index=0, path=".menu", popup=[5,34,101,110], bounds=[5,6,101,34], enabled=True)]}

    def plan(self):
        return menu_plan("StereoFine",self.row,lambda app,row:None,lambda row:self.fail("legacy"))

    def test_mixed_or_stale(self):
        self.assertEqual(self.plan()[0][2:], (True, None))
        for key,value in (("index",False),("path",".other"),("popup",None),
                          ("enabled",1),("bounds",[5,7,101,35])):
            with self.subTest(key=key):
                old=copy.deepcopy(self.row)
                self.row["menus"][0][key]=value
                with self.assertRaises(ValueError):
                    self.plan()
                self.row=old
        self.row["menus"].append([0,"Deutsch",[5,6,101,34]])
        with self.assertRaises(ValueError):
            self.plan()

    def test_scrolled_or_inactive(self):
        self.field[0]=".!ctkscrollableframe.!menu"
        self.row["menus"][0].update(path=self.field[0],enabled=False,popup=None)
        self.row["probe"]={"fields":[], "covered_fields":[self.field]}
        self.assertEqual(self.plan()[0][2:], (False, "scrollable sidebar"))

    def test_legacy_does_not_assert_state(self):
        self.row["menus"]=[[0,"Deutsch",[5,6,101,34]]]
        calls=[]
        result=menu_plan("StereoFine",self.row,lambda *_:self.fail("modern"),calls.append)
        self.assertEqual(calls,[self.row])
        self.assertIsNone(result[0][2])

    def test_mode_cycle(self):
        labels=["Automatic (source)", "4:3"]
        source={"lang":"en","menus":[{}]*5+[{"options":labels,"value":labels[0]}]}
        self.assertEqual(prerequisite("Scalerina",source,6),labels)
        self.assertIsNone(prerequisite("Scalerina",source,5))
        source["menus"][5]["options"]=labels[::-1]
        with self.assertRaises(ValueError):
            prerequisite("Scalerina",source,6)
        source["menus"].append({"options":["Keep source","Choose frame rate"],"value":"Keep source"})
        self.assertEqual(prerequisite("TransCora",source,7)[1],"Choose frame rate")
        source["menus"][6]["value"]="Choose frame rate"
        with self.assertRaises(ValueError):
            prerequisite("TransCora",source,7)

    def test_wrong_window_outside_or_missing(self):
        def accepts(visible,on=True):
            return popup_status((5,6,101,34),visible,(0,0,500,300),on)
        valid=[("#32768",(5,34,100,50))]
        self.assertTrue(accepts(valid))
        self.assertTrue(accepts([],False))
        self.assertFalse(accepts(valid,False))
        for wrong in ([],valid*2,[("other",valid[0][1])],[("TkTopLevel",(110,34,100,50))],
                      [("#32768",(5,34,100,267))],[("#32768",(5,85,100,60))]):
            self.assertFalse(accepts(wrong))


if __name__=="__main__":
    unittest.main()
