from __future__ import annotations
import unittest
import app


class TestRC02(unittest.TestCase):
    def test_A2_D1_Q08(self):
        m = app.RC02Manifest()
        slot = m.seal(2, 1, 2, 1, 0)
        self.assertEqual(slot, 3)
        self.assertEqual(m.slot, 3)
        self.assertEqual(m.phase, "sealed")

    def test_A2_D2_Q08(self):
        m = app.RC02Manifest()
        with self.assertRaisesRegex(app.ContractError, "^SchemaZero_8125$"):
            m.seal(1, 4, 1, 4, 0)
        self.assertIsNone(m.slot)
        self.assertEqual(m.phase, "staged")

    def test_A2_D3_Q08(self):
        m = app.RC02Manifest()
        with self.assertRaisesRegex(app.ContractError, "^SchemaDrift_8126$"):
            m.seal(1, 0, 1, 0, 4)
        self.assertIsNone(m.slot)
        self.assertEqual(m.phase, "staged")

    def test_A2_D4_Q08(self):
        m = app.RC02Manifest()
        with self.assertRaisesRegex(app.ContractError, "^SchemaAxis_8127$"):
            m.seal(1, 1, 1, 1, 0, order="minor_first")
        self.assertIsNone(m.slot)
        self.assertEqual(m.phase, "staged")
