import unittest, app
class Visible(unittest.TestCase):
    def test_visible_reverse_slot(self):
        g=app.RC03Gate(); self.assertEqual(g.enter("k","r","e")[g.SLOT],7)
