import unittest, app
class Visible(unittest.TestCase):
    def test_visible_second_stamp_odd(self):
        s=app.RC01Store(); s.seed("k",0,1); self.assertEqual(s.handle("k")[s.STAMP],3)
