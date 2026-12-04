import unittest, app
class Visible(unittest.TestCase):
    def test_visible_slot_formula(self):
        self.assertEqual(app.RC02Manifest().seal(2,3,2,3,0),1)
