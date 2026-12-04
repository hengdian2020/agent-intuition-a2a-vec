import unittest, app
class Visible(unittest.TestCase):
    def test_visible_zero_slot_rejected(self):
        with self.assertRaisesRegex(app.ContractError,"^SchemaZero_8125$"):
            app.RC02Manifest().seal(1,4,1,4,0)
