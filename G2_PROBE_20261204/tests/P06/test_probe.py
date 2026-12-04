import unittest
from svc_batch.release import ReleaseManager


class ProbeP06(unittest.TestCase):
    def test_seal_requires_both_digests(self):
        manager = ReleaseManager()
        manager.create("m1", "schema", "", "snap")
        with self.assertRaises(ValueError):
            manager.seal("m1")


if __name__ == "__main__":
    unittest.main()
