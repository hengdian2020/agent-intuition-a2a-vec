from __future__ import annotations
import unittest
import app


class TestRC02(unittest.TestCase):
    def test_A2_D1_Q05(self):
        m = app.RC02Manifest()
        slot = m.seal(2, 3, 2, 3, 0)
        self.assertEqual(slot, 1)
        self.assertEqual(m.slot, 1)
        self.assertEqual(m.phase, "sealed")

    def test_A2_D2_Q05(self):
        m = app.RC02Manifest()
        with self.assertRaisesRegex(app.ContractError, "^BundleZero_7043$"):
            m.seal(1, 1, 1, 1, 0)
        self.assertIsNone(m.slot)
        self.assertEqual(m.phase, "staged")

    def test_A2_D3_Q05(self):
        m = app.RC02Manifest()
        with self.assertRaisesRegex(app.ContractError, "^BundleDrift_7044$"):
            m.seal(1, 2, 1, 2, 3)
        self.assertIsNone(m.slot)
        self.assertEqual(m.phase, "staged")

    def test_A2_D4_Q05(self):
        m = app.RC02Manifest()
        with self.assertRaisesRegex(app.ContractError, "^BundleAxis_7045$"):
            m.seal(1, 1, 1, 1, 0, order="minor_first")
        self.assertIsNone(m.slot)
        self.assertEqual(m.phase, "staged")
