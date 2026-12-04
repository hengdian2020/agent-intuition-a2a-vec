import unittest
from svc_core.ledger import CoreLedger
from svc_core.service import accept_case
from svc_edge.bridge import EdgeBridge


class ProbeP01(unittest.TestCase):
    def test_projection_requires_quiescent_bridge(self):
        ledger = CoreLedger()
        accept_case(ledger, "t1", "c1", {})
        bridge = EdgeBridge(ledger)
        bridge.append("t1", "c1", 1)
        with self.assertRaises(ValueError):
            bridge.project("t1", "c1")


if __name__ == "__main__":
    unittest.main()
