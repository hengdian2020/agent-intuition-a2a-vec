import unittest
from svc_core.ledger import CoreLedger
from svc_core.service import accept_case
from svc_edge.bridge import EdgeBridge


class ProbeP02(unittest.TestCase):
    def test_dispatch_sequence_cannot_move_backwards(self):
        ledger = CoreLedger()
        accept_case(ledger, "t1", "c1", {})
        bridge = EdgeBridge(ledger)
        bridge.append("t1", "c1", 5)
        with self.assertRaises(ValueError):
            bridge.append("t1", "c1", 4)


if __name__ == "__main__":
    unittest.main()
