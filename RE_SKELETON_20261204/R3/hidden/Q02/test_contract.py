from __future__ import annotations
import unittest
import app


class TestRC02(unittest.TestCase):
    def test_A2_D1_Q02(self):
        m = app.RC02Manifest()
        slot = m.seal(2, 3, 2, 3, 0)
        self.assertEqual(slot, 1)
        self.assertEqual(m.slot, 1)
        self.assertEqual(m.phase, "sealed")

    def test_A2_D2_Q02(self):
        m = app.RC02Manifest()
        with self.assertRaisesRegex(app.ContractError, "^PacketZero_6209$"):
            m.seal(1, 1, 1, 1, 0)
        self.assertIsNone(m.slot)
        self.assertEqual(m.phase, "staged")

    def test_A2_D3_Q02(self):
        m = app.RC02Manifest()
        with self.assertRaisesRegex(app.ContractError, "^PacketDrift_6210$"):
            m.seal(1, 2, 1, 2, 3)
        self.assertIsNone(m.slot)
        self.assertEqual(m.phase, "staged")

    def test_A2_D4_Q02(self):
        m = app.RC02Manifest()
        with self.assertRaisesRegex(app.ContractError, "^PacketAxis_6211$"):
            m.seal(1, 1, 1, 1, 0, order="minor_first")
        self.assertIsNone(m.slot)
        self.assertEqual(m.phase, "staged")
