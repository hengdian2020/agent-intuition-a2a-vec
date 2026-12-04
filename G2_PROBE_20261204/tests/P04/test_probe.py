import unittest
from svc_batch.models import BatchJob, QuarantineTicket
from svc_batch.registry import ReplayRegistry
from svc_batch.runner import BatchRunner
from svc_core.ledger import CoreLedger
from svc_edge.bridge import EdgeBridge


class ProbeP04(unittest.TestCase):
    def test_incomplete_ticket_does_not_hold_job(self):
        ledger = CoreLedger()
        runner = BatchRunner(ledger, EdgeBridge(ledger), ReplayRegistry())
        job = BatchJob("t1", "c1", "key-1")
        ticket = QuarantineTicket("ticket-1", "", "evidence-1")
        with self.assertRaises(ValueError):
            runner.hold_with_ticket(job, ticket)
        self.assertEqual(job.job_state, "ready")


if __name__ == "__main__":
    unittest.main()
