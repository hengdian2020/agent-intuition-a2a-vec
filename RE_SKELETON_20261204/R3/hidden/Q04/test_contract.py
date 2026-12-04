from __future__ import annotations
import unittest
import app


class TestRC03(unittest.TestCase):
    def test_A3_D1_Q04(self):
        g = app.RC03Gate()
        t = g.enter("k", "r", "e")
        self.assertEqual(t[g.SLOT], 3)
        g2 = app.RC03Gate()
        for _ in range(1):
            g2.tickets.append({"key": "k"})
        t2 = g2.enter("k", "r", "e")
        self.assertEqual(t2[g.SLOT], 1)

    def test_A3_D2_Q04(self):
        g = app.RC03Gate()
        for _ in range(2):
            g.tickets.append({"key": "k"})
        with self.assertRaisesRegex(app.ContractError, "^CustodyQuota_2419$"):
            g.enter("k", "r", "e")
        self.assertEqual(g.marks["k"], 0)
        self.assertEqual(g.state, "pending")
        self.assertEqual(len(g.tickets), 2)

    def test_A3_D3_Q04(self):
        g = app.RC03Gate()
        with self.assertRaisesRegex(app.ContractError, "^CustodyOrder_2420$"):
            g.enter("k", "r", "e", order="state_first")
        self.assertEqual(g.state, "pending")
        self.assertEqual(g.tickets, [])
