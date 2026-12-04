import unittest
from svc_core.ledger import CoreLedger
from svc_core.service import accept_case
from svc_edge.bridge import EdgeBridge
from svc_edge.handlers import handle_projection


class ProbePC01Q07(unittest.TestCase):
    def _accepted(self):
        ledger = CoreLedger()
        accept_case(ledger, "t1", "c1", {})
        return ledger

    def test_acceptance_precedes_edge(self):
        ledger = CoreLedger()
        bridge = EdgeBridge(ledger)
        with self.assertRaises((ValueError, KeyError)):
            bridge.append("t1", "c1", 1)
        with self.assertRaises((ValueError, KeyError)):
            bridge.project("t1", "c1")
        with self.assertRaises(KeyError):
            bridge.state("t1", "c1")
        self.assertEqual(ledger.all_rows(), [])

    def test_core_ingress_shape(self):
        ledger = self._accepted()
        rows = ledger.all_rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].record_state, "accepted")
        self.assertEqual(rows[0].edge_projection, "pending")
        bridge = EdgeBridge(ledger)
        with self.assertRaises(KeyError):
            bridge.state("t1", "c1")

    def test_dispatch_strictly_increases_per_tenant(self):
        ledger = self._accepted()
        bridge = EdgeBridge(ledger)
        bridge.append("t1", "c1", 5)
        with self.assertRaises(ValueError):
            bridge.append("t1", "c1", 4)
        with self.assertRaises(ValueError):
            bridge.append("t1", "c1", 5)
        bridge.append("t1", "c1", 6)
        accept_case(ledger, "t2", "c2", {})
        bridge.append("t2", "c2", 1)

    def test_quiescent_gate_is_not_merged(self):
        ledger = self._accepted()
        bridge = EdgeBridge(ledger)
        bridge.append("t1", "c1", 1)
        with self.assertRaises(ValueError):
            bridge.project("t1", "c1")
        self.assertEqual(ledger.get("t1", "c1").edge_projection, "pending")
        with self.assertRaises(KeyError):
            bridge.state("t1", "c1")
        bridge.mark_quiescent("t1", "c1", 1)
        state = bridge.project("t1", "c1")
        self.assertEqual(state.projection_state, "ready")
        self.assertEqual(ledger.get("t1", "c1").edge_projection, "ready")
        self.assertEqual(bridge.state("t1", "c1").projection_state, "ready")

    def test_no_ready_without_core_acceptance(self):
        ledger = CoreLedger()
        bridge = EdgeBridge(ledger)
        with self.assertRaises((ValueError, KeyError)):
            bridge.append("t9", "c9", 1)
        with self.assertRaises((ValueError, KeyError)):
            handle_projection(ledger, bridge, "t9", "c9", 1)
        with self.assertRaises(KeyError):
            bridge.state("t9", "c9")

    def test_handler_requires_acceptance(self):
        ledger = CoreLedger()
        bridge = EdgeBridge(ledger)
        with self.assertRaises((ValueError, KeyError)):
            handle_projection(ledger, bridge, "t1", "c1", 1)
        self.assertEqual(ledger.all_rows(), [])
        with self.assertRaises(KeyError):
            bridge.state("t1", "c1")


if __name__ == "__main__":
    unittest.main()
