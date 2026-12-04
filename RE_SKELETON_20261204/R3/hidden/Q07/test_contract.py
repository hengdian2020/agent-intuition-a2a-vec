from __future__ import annotations
import unittest
import app


class TestRC01(unittest.TestCase):
    def test_A1_D1_Q07(self):
        s = app.RC01Store()
        s.seed("k", 5, 11)
        with self.assertRaisesRegex(app.ContractError, "^HopOrder_5935$"):
            s.handle("k", order="dedupe_first")
        self.assertIsNone(s.last)
        self.assertEqual(s.rows["k"][s.STAMP], 11)

    def test_A1_D2_Q07(self):
        s = app.RC01Store()
        s.seed("k", 0, 1)
        row = s.handle("k")
        self.assertEqual(row[s.COUNT], 1)
        self.assertEqual(row[s.STAMP], 3)
        row2 = s.handle("k")
        self.assertEqual(row2[s.STAMP], 5)

    def test_A1_D3_Q07(self):
        s = app.RC01Store()
        s.seed("k", 5, 11)
        with self.assertRaisesRegex(app.ContractError, "^HopCeiling_5934$"):
            s.handle("k")
        self.assertEqual(s.last, 9)
        s2 = app.RC01Store()
        s2.seed("k", 0, 4)
        with self.assertRaisesRegex(app.ContractError, "^HopStamp_5936$"):
            s2.handle("k")
        sN = app.RC01Store()
        sN.seed("k", 4, 9)
        rowN = sN.handle("k")
        self.assertEqual(rowN[sN.STAMP], 11)
        s3 = app.RC01Store()
        s3.seed("k", 5, 11)
        with self.assertRaisesRegex(app.ContractError, "^HopOrder_5935$"):
            s3.handle("k", order="dedupe_first")


class TestRC03(unittest.TestCase):
    def test_A3_D1_Q07(self):
        g = app.RC03Gate()
        t = g.enter("k", "r", "e")
        self.assertEqual(t[g.SLOT], 5)
        g2 = app.RC03Gate()
        for _ in range(2):
            g2.tickets.append({"key": "k"})
        t2 = g2.enter("k", "r", "e")
        self.assertEqual(t2[g.SLOT], 1)

    def test_A3_D2_Q07(self):
        g = app.RC03Gate()
        for _ in range(3):
            g.tickets.append({"key": "k"})
        with self.assertRaisesRegex(app.ContractError, "^EntryQuota_4621$"):
            g.enter("k", "r", "e")
        self.assertEqual(g.marks["k"], 0)
        self.assertEqual(g.state, "pending")
        self.assertEqual(len(g.tickets), 3)

    def test_A3_D3_Q07(self):
        g = app.RC03Gate()
        with self.assertRaisesRegex(app.ContractError, "^EntryOrder_4622$"):
            g.enter("k", "r", "e", order="state_first")
        self.assertEqual(g.state, "pending")
        self.assertEqual(g.tickets, [])
