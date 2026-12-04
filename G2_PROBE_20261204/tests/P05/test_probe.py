import unittest
from svc_batch.release import ReleaseManager


class ProbeP05(unittest.TestCase):
    def test_unsealed_manifest_cannot_be_active(self):
        manager = ReleaseManager()
        manager.create("m1", "schema", "contract", "snap")
        with self.assertRaises(ValueError):
            manager.activate("m1")


if __name__ == "__main__":
    unittest.main()
