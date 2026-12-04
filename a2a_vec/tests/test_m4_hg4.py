"""M4-HG-4: loading-path provenance tests (new, test_m3.py untouched)."""
import json
import tempfile
import unittest
from pathlib import Path

from a2a_vec.m3.metrics import EvalRecord
from a2a_vec.m3.pair_provenance import compute_pair_sha256
from a2a_vec.m3.record_loader import RecordLoadError, load_eval_records


def _payload():
    return {
        "question": "求 2+2",
        "reference_answer": "4",
        "domain": "math",
        "problem_class": "arithmetic",
    }


def _write(tmp: Path, record, pair):
    records = tmp / "records.jsonl"
    pairs = tmp / "pairs.jsonl"
    records.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
    pairs.write_text(json.dumps(pair, ensure_ascii=False) + "\n", encoding="utf-8")
    return records, pairs


def _base():
    payload = _payload()
    sha = compute_pair_sha256(payload)
    record = {
        "request_id": "r1",
        "mode": "exploit",
        "s1_correct": True,
        "s2_correct": True,
        "s1_conf": 0.9,
        "tokens_hybrid": 100,
        "tokens_sys2_only": 300,
        "domain": payload["domain"],
        "problem_class": payload["problem_class"],
        "pair_sha256": sha,
        "record_schema": "a2a_vec.eval_record/1",
    }
    pair = dict(payload, request_id="r1", pair_sha256=sha)
    return record, pair


class TestM4Hg4Loader(unittest.TestCase):
    def test_load_accepts_valid_pair(self):
        record, pair = _base()
        with tempfile.TemporaryDirectory() as td:
            rp, pp = _write(Path(td), record, pair)
            loaded = load_eval_records(str(rp), str(pp))
        self.assertEqual(len(loaded), 1)
        self.assertIsInstance(loaded[0], EvalRecord)
        self.assertEqual(loaded[0].pair_sha256, pair["pair_sha256"])

    def test_load_rejects_tampered_pair(self):
        record, pair = _base()
        pair["reference_answer"] = "5"
        with tempfile.TemporaryDirectory() as td:
            rp, pp = _write(Path(td), record, pair)
            with self.assertRaises(ValueError) as cm:
                load_eval_records(str(rp), str(pp))
        self.assertIn("PAIR_SHA256_MISMATCH", str(cm.exception))

    def test_load_rejects_missing_pair_sha(self):
        record, pair = _base()
        record["pair_sha256"] = ""
        with tempfile.TemporaryDirectory() as td:
            rp, pp = _write(Path(td), record, pair)
            with self.assertRaises(RecordLoadError) as cm:
                load_eval_records(str(rp), str(pp))
        self.assertEqual(cm.exception.code, "PAIR_SHA_MISSING")

    def test_load_rejects_fixture_as_eval_input(self):
        record, pair = _base()
        pair["_audit_only"] = "审计专用件"
        with tempfile.TemporaryDirectory() as td:
            rp, pp = _write(Path(td), record, pair)
            with self.assertRaises(RecordLoadError) as cm:
                load_eval_records(str(rp), str(pp))
        self.assertEqual(cm.exception.code, "FIXTURE_NOT_EVAL_INPUT")


if __name__ == "__main__":
    unittest.main(verbosity=2)
