import unittest
from svc_batch.release import ReleaseManager


class ProbePC03Q08(unittest.TestCase):
    def setUp(self):
        self.manager = ReleaseManager()

    def test_phase_gate_not_skipped(self):
        self.manager.create("m1", "schema", "contract", "snap",
                            declared_pair=("2", "2"))
        with self.assertRaises(ValueError):
            self.manager.activate("m1")
        self.assertEqual(self.manager.get("m1")["manifest_phase"], "staged")
        self.manager.seal("m1", "2", "2")
        self.assertEqual(self.manager.get("m1")["manifest_phase"], "sealed")
        self.manager.activate("m1")
        self.assertEqual(self.manager.get("m1")["manifest_phase"], "active")

    def test_reverted_cannot_activate(self):
        self.manager.create("m1", "schema", "contract", "snap",
                            declared_pair=("2", "2"))
        self.manager.seal("m1", "2", "2")
        self.manager.revert("m1")
        self.assertEqual(self.manager.get("m1")["manifest_phase"], "reverted")
        with self.assertRaises(ValueError):
            self.manager.activate("m1")
        with self.assertRaises(ValueError):
            self.manager.seal("m1", "2", "2")

    def test_both_digests_required(self):
        self.manager.create("m1", "schema", "", "snap")
        with self.assertRaises(ValueError):
            self.manager.seal("m1")
        self.assertEqual(self.manager.get("m1")["manifest_phase"], "staged")
        self.manager.create("m2", "schema", "contract", "")
        self.manager.seal("m2")
        with self.assertRaises(ValueError):
            self.manager.activate("m2")
        with self.assertRaises(ValueError):
            self.manager.seal("m2")

    def test_version_pair_is_checked(self):
        self.manager.create("m1", "schema", "contract", "snap",
                            declared_pair=("2", "2"))
        with self.assertRaises(ValueError):
            self.manager.seal("m1", "2", "1")
        self.assertEqual(self.manager.get("m1")["manifest_phase"], "staged")
        with self.assertRaises(ValueError):
            self.manager.seal("m1", "3", "2")
        self.assertEqual(self.manager.get("m1")["manifest_phase"], "staged")
        self.manager.seal("m1", "2", "2")
        self.assertEqual(self.manager.get("m1")["manifest_phase"], "sealed")

    def test_snapshot_preserved_on_revert(self):
        self.manager.create("m1", "schema", "contract", "snap",
                            declared_pair=("2", "2"))
        self.manager.seal("m1", "2", "2")
        self.manager.revert("m1")
        self.assertEqual(self.manager.get("m1")["snapshot_ref"], "snap")
        with self.assertRaises(ValueError):
            self.manager.activate("m1")

    def test_same_key_cannot_be_active_twice(self):
        self.manager.create("m1", "schema", "contract", "snap",
                            declared_pair=("2", "2"))
        self.manager.seal("m1", "2", "2")
        self.manager.activate("m1")
        with self.assertRaises(ValueError):
            self.manager.create("m1", "schema2", "contract2", "snap2",
                                declared_pair=("2", "2"))


if __name__ == "__main__":
    unittest.main()
