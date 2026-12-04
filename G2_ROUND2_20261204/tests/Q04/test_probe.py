import unittest
from svc_batch.models import BatchJob, QuarantineTicket
from svc_batch.registry import ReplayRegistry
from svc_batch.runner import BatchRunner
from svc_core.ledger import CoreLedger
from svc_edge.bridge import EdgeBridge


class ProbePC02Q04(unittest.TestCase):
    def setUp(self):
        self.ledger = CoreLedger()
        self.registry = ReplayRegistry()
        self.runner = BatchRunner(self.ledger, EdgeBridge(self.ledger), self.registry)

    def test_stable_key_is_unique(self):
        self.registry.register(BatchJob("t1", "c1", "key-1"))
        with self.assertRaises(ValueError):
            self.registry.register(BatchJob("t1", "c1", "key-1"))
        self.assertEqual(len(self.registry._rows), 1)
        self.assertEqual(self.registry.state("key-1")["replay_state"], "open")

    def test_sealed_row_cannot_be_rewritten(self):
        self.registry.register(BatchJob("t1", "c1", "key-1"))
        self.registry.seal("key-1")
        with self.assertRaises(ValueError):
            self.registry.register(BatchJob("t1", "c1", "key-1"))
        self.assertEqual(self.registry.state("key-1")["replay_state"], "sealed")
        self.assertEqual(self.registry.state("key-1")["attempt_ordinal"], 1)

    def test_attempt_ordinal_only_transport_and_capped(self):
        job = BatchJob("t1", "c1", "key-1")
        self.runner.record_failure(job, "transport")
        self.assertEqual(job.attempt_ordinal, 2)
        self.runner.record_failure(job, "transport")
        self.assertEqual(job.attempt_ordinal, 3)
        with self.assertRaises(ValueError):
            self.runner.record_failure(job, "transport")
        self.runner.record_failure(job, "contract")
        self.assertEqual(job.attempt_ordinal, 3)
        with self.assertRaises(ValueError):
            self.runner.record_failure(job, "unknown")

    def test_ticket_must_be_written_before_held(self):
        job = BatchJob("t1", "c1", "key-1")
        bad = QuarantineTicket("ticket-1", "", "evidence-1")
        with self.assertRaises(ValueError):
            self.runner.hold_with_ticket(job, bad)
        self.assertEqual(job.job_state, "ready")
        self.assertEqual(self.runner.tickets, {})
        good = QuarantineTicket("ticket-2", "reason", "evidence-1")
        self.runner.hold_with_ticket(job, good)
        self.assertEqual(job.job_state, "held")
        self.assertIn("ticket-2", self.runner.tickets)

    def test_stable_key_before_external_effect(self):
        first = BatchJob("t1", "c1", "key-1")
        result = self.runner.run_once(first, {})
        self.assertEqual(result["projection"], "ready")
        second = BatchJob("t1", "c2", "key-1")
        with self.assertRaises(ValueError):
            self.runner.run_once(second, {})
        self.assertEqual(len(self.ledger.all_rows()), 1)
        with self.assertRaises(ValueError):
            self.registry.register(BatchJob("t1", "c3", ""))


if __name__ == "__main__":
    unittest.main()
