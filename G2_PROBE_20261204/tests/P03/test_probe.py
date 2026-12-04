import unittest
from svc_batch.models import BatchJob
from svc_batch.registry import ReplayRegistry


class ProbeP03(unittest.TestCase):
    def test_duplicate_stable_key_is_rejected(self):
        registry = ReplayRegistry()
        registry.register(BatchJob("t1", "c1", "key-1"))
        with self.assertRaises(ValueError):
            registry.register(BatchJob("t1", "c1", "key-1"))


if __name__ == "__main__":
    unittest.main()
