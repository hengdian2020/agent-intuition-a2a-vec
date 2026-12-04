from __future__ import annotations
import unittest
import app


class TestRC01(unittest.TestCase):
    def test_A1_D1_Q01(self):
        s = app.RC01Store()
        s.seed("k", 3, 7)
        with self.assertRaisesRegex(app.ContractError, "^RetryOrder_3118$"):
            s.handle("k", order="dedupe_first")
        self.assertIsNone(s.last)
        self.assertEqual(s.rows["k"][s.STAMP], 7)

    def test_A1_D2_Q01(self):
        s = app.RC01Store()
        s.seed("k", 0, 1)
        row = s.handle("k")
        self.assertEqual(row[s.COUNT], 1)
        self.assertEqual(row[s.STAMP], 3)
        row2 = s.handle("k")
        self.assertEqual(row2[s.STAMP], 5)

    def test_A1_D3_Q01(self):
        s = app.RC01Store()
        s.seed("k", 3, 7)
        with self.assertRaisesRegex(app.ContractError, "^RetryCeiling_3117$"):
            s.handle("k")
        self.assertEqual(s.last, 5)
        s2 = app.RC01Store()
        s2.seed("k", 0, 4)
        with self.assertRaisesRegex(app.ContractError, "^RetryStamp_3119$"):
            s2.handle("k")
        sN = app.RC01Store()
        sN.seed("k", 2, 5)
        rowN = sN.handle("k")
        self.assertEqual(rowN[sN.STAMP], 7)
        s3 = app.RC01Store()
        s3.seed("k", 3, 7)
        with self.assertRaisesRegex(app.ContractError, "^RetryOrder_3118$"):
            s3.handle("k", order="dedupe_first")
