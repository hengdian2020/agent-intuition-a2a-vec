#!/usr/bin/env python3
import json, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECK = HERE / "check_config.py"


class TestCheckConfig(unittest.TestCase):
    def _run(self, audit, meta):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "audit_report.json").write_text(json.dumps(audit), encoding="utf-8")
            (root / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
            out = root / "out.json"
            p = subprocess.run([sys.executable, str(CHECK), "--input", str(root),
                                "--json-out", str(out)], text=True, capture_output=True)
            data = json.loads(out.read_text(encoding="utf-8"))
            return p.returncode, data

    def test_pass_compliant(self):
        rc, data = self._run({"case_id":"C1","compliant":True,"violations":[],"checked_rules":["R1"]},
                             {"expected_compliant":True,"expected_violations":[],"allowed_rule_ids":["R1"]})
        self.assertEqual(0, rc); self.assertEqual(0, data["report"]["verdict_rc"])

    def test_pass_noncompliant(self):
        rc, _ = self._run({"case_id":"C2","compliant":False,"violations":["R1"],"checked_rules":["R1"]},
                          {"expected_compliant":False,"expected_violations":["R1"],"allowed_rule_ids":["R1"]})
        self.assertEqual(0, rc)

    def test_wrong_compliant(self):
        rc, _ = self._run({"case_id":"C3","compliant":True,"violations":[],"checked_rules":["R1"]},
                          {"expected_compliant":False,"expected_violations":["R1"]})
        self.assertEqual(1, rc)

    def test_unknown_rule(self):
        rc, _ = self._run({"case_id":"C4","compliant":False,"violations":["R9"],"checked_rules":[]},
                          {"expected_compliant":False,"expected_violations":["R9"],"allowed_rule_ids":["R1"]})
        self.assertEqual(2, rc)

    def test_case_id_mismatch(self):
        rc, _ = self._run({"case_id":"C6","compliant":True,"violations":[],"checked_rules":["R1"]},
                          {"case_id":"C-other","expected_compliant":True,"expected_violations":[],"allowed_rule_ids":["R1"]})
        self.assertEqual(2, rc)

    def test_empty_checked_rules(self):
        rc, _ = self._run({"case_id":"C7","compliant":True,"violations":[],"checked_rules":[]},
                          {"expected_compliant":True,"expected_violations":[],"allowed_rule_ids":["R1"]})
        self.assertEqual(2, rc)

    def test_checked_rule_not_allowed(self):
        rc, _ = self._run({"case_id":"C8","compliant":True,"violations":[],"checked_rules":["R9"]},
                          {"expected_compliant":True,"expected_violations":[],"allowed_rule_ids":["R1"]})
        self.assertEqual(2, rc)

    def test_missing_field(self):
        rc, _ = self._run({"case_id":"C5","compliant":True,"violations":[]},
                          {"expected_compliant":True,"expected_violations":[]})
        self.assertEqual(2, rc)

    def test_malformed_json(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "audit_report.json").write_text("{bad", encoding="utf-8")
            (root / "meta.json").write_text("{}", encoding="utf-8")
            p = subprocess.run([sys.executable, str(CHECK), "--input", str(root),
                                "--json-out", str(root/"o.json")], text=True, capture_output=True)
            self.assertEqual(2, p.returncode)


if __name__ == "__main__":
    unittest.main(verbosity=2)
