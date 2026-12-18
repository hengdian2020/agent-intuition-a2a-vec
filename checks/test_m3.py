"""Generated properties for S4 provenance, M3 measurements and audit receipts."""
import hashlib
import json
import math
import os
from dataclasses import replace
from itertools import product
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "A2A-VEC" / "scripts"))
import build_eval_records as converter
from a2a_vec.m3 import (IntegrityError, MetricsRefused, ShadowAuditError, ShadowAuditor,
                        compute_metrics, integrity, load_eval_records)
from a2a_vec.m3.pair_provenance import PAIR_CONTENT_FIELDS, compute_pair_sha256
from a2a_vec.m3.router_receipt import _make_seed_packet, build_router_receipt, receipt_sha256
from a2a_vec.anchors import AnchorVerifier
from a2a_vec.router import A2AVecRouter
from a2a_vec.store import EventStore


def sample(i):
    rid = "q-%02d" % i
    pair = dict(request_id=rid, question="题 %d" % i, reference_answer=i,
                domain="math", problem_class="algebra")
    record = dict(request_id=rid, mode="explore" if i % 2 else "exploit", bypass=not (i % 2),
                  packet_id=rid, packet_status="ACTIVE", packet_state_eff=2, packet_conf_eff=0.3,
                  packet_expired=False, s1_conf=(i % 11) / 10, s1_correct=i % 3 == 0,
                  s2_correct=True, tokens_hybrid=1, tokens_sys2_only=3, ood=True,
                  ood_intercepted=True, actual_contradiction=True, lsh_caught=True,
                  latency_hybrid_ms=i + 1, latency_sys2_ms=2 * (i + 1))
    return record, pair


def write(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


class ProvenanceProperties(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.src, self.pairs, self.out = [self.base / s for s in ("input", "pairs.jsonl", "out")]
        self.rng = random.Random(419)
        self.records, self.questions = map(list, zip(*(sample(i) for i in range(60))))

    def load(self, rows, pairs):
        write(self.src, rows)
        write(self.pairs, pairs)
        converter.convert(self.src, self.pairs, self.out)
        return load_eval_records(self.out / "records.jsonl", self.out / "pairs.jsonl")

    def test_cli_loader_has_one_entry_and_rejects_bad_input_without_traceback(self):
        self.load(self.records[:2], self.questions[:2])
        records = self.out / "records.jsonl"
        args = [sys.executable, "-B", "-Werror", "-m", "a2a_vec.m3.record_loader",
                "--records", str(records), "--pairs", str(self.out / "pairs.jsonl")]
        valid = records.read_text()
        for text, rc in ((valid, 0), (valid * 2, 2), (valid.replace('"mode":', '"missing":'), 2)):
            records.write_text(text)
            run = subprocess.run(args, cwd=ROOT, capture_output=True)
            self.assertEqual(run.returncode, rc, run.stderr)
            self.assertEqual(run.stderr, b"")

    def test_permuting_both_inputs_preserves_deterministic_join_and_metrics(self):
        original = self.load(self.records, self.questions)
        report = compute_metrics(original)
        self.assertTrue(report["graduation_eligible"])
        for _ in range(6):
            self.rng.shuffle(self.questions)
            self.rng.shuffle(self.records)
            loaded = self.load(self.records, self.questions)
            self.assertEqual(original, loaded)
            self.rng.shuffle(loaded)
            self.assertEqual(report, compute_metrics(iter(loaded)))

    def test_no_provenance_flags_lost_during_projection(self):
        for side, marker in product((0, 1), ("fixture", "_audit_only", "synthetic")):
            row, pair = sample(0)
            (row, pair)[side][marker] = True
            if marker == "synthetic":
                result = compute_metrics(self.load([row], [pair]))
                self.assertEqual(result["n_records"], 0)
                self.assertFalse(result["graduation_eligible"])
            else:
                with self.assertRaisesRegex(ValueError, "FIXTURE_NOT_EVAL_INPUT"):
                    self.load([row], [pair])

    def test_each_payload_component_is_bound_to_both_hash_declarations(self):
        for side, key in product((0, 1), PAIR_CONTENT_FIELDS):
            row, pair = sample(0)
            (row, pair)[side]["pair_sha256"] = compute_pair_sha256(pair).upper()
            self.assertEqual(len(self.load([row], [pair])), 1)
            pair[key] = "changed"
            with self.assertRaisesRegex(ValueError, "PAIR_SHA_DECLARATION_MISMATCH"):
                self.load([row], [pair])

    def test_wrong_types_and_empty_fields_never_satisfy_pair_contract(self):
        for key, value in product(PAIR_CONTENT_FIELDS, (None, "", "  ")):
            row, pair = sample(0)
            pair[key] = value
            with self.assertRaisesRegex(ValueError, "PAIR_FIELD_EMPTY"):
                self.load([row], [pair])
        for key in ("domain", "problem_class"):
            row, pair = sample(0)
            row[key], pair[key] = True, 1
            with self.assertRaisesRegex(ValueError, "PAIR_DIMENSION_MISMATCH"):
                self.load([row], [pair])
            loaded = self.load(self.records[:2], self.questions[:2])
            with self.assertRaisesRegex(ValueError, "DIMENSION_KEY_COLLISION"):
                compute_metrics([replace(x, **{key: v}) for x, v in zip(loaded, ("1", 1))])

    def test_duplicate_json_keys_and_nonfinite_numbers_rejected_in_both_inputs(self):
        for side, fragment in product((0, 1), (
            '"x":1,"x":2', '"a":{"b":0,"b":1}', '"z":NaN', '"z":Infinity', '"z":1e999'
        )):
            write(self.src, self.records[:1])
            write(self.pairs, self.questions[:1])
            path = (self.src, self.pairs)[side]
            path.write_text('{' + fragment + ',' + path.read_text()[1:])
            with self.assertRaisesRegex(ValueError, "JSON_INVALID"):
                converter.convert(self.src, self.pairs, self.out)

    def test_rejects_orphans_duplicate_or_incomplete_records(self):
        for indices, expected in (([1, 1], "DUPLICATE_REQUEST_ID"), ([0], "PAIR_EXTRA"),
                                  ([0, 1, 2], "PAIR_MISSING")):
            with self.assertRaisesRegex(ValueError, expected):
                self.load([self.records[i] for i in indices], self.questions[:2])
        for field, code in (("mode", "NO_SOURCE_MODE"), ("request_id", "REQUEST_ID_MISSING")):
            row, pair = sample(0)
            del row[field]
            with self.assertRaisesRegex(ValueError, code):
                self.load([row], [pair])
        for key in ("a2a_vec.eval_record/2", "", None):
            with self.assertRaisesRegex(ValueError, "RECORD_SCHEMA_UNSUPPORTED"):
                self.load([dict(self.records[0], record_schema=key)], self.questions[:1])

    def test_validate_before_publish_and_never_overwrite_sources(self):
        self.load(self.records[:2], self.questions[:2])
        before = {p: p.read_bytes() for p in self.out.iterdir()}
        for bad in ({"s1_conf": 1.2}, {"bypass": "false"}, {"tokens_hybrid": -1}):
            with self.assertRaises(ValueError):
                self.load([dict(self.records[0], **bad)], self.questions[:1])
            self.assertEqual(before, {p: p.read_bytes() for p in self.out.iterdir()})
        for path in (self.src, self.pairs):
            raw = path.read_bytes()
            with self.assertRaisesRegex(ValueError, "OUTPUT_PATH_CONFLICT"):
                converter.convert(self.src, self.pairs, self.base)
            self.assertEqual(path.read_bytes(), raw)

    def test_injected_publish_failure_restores_prior_output(self):
        real = os.replace
        def fail_second(src, dest):
            if dest == self.out / "pairs.jsonl":
                raise OSError("injected")
            real(src, dest)
        for existing in (False, True):
            if existing:
                self.load(self.records[:2], self.questions[:2])
            before = {p: p.read_bytes() for p in self.out.glob("*")}
            with patch.object(os, "replace", fail_second), self.assertRaisesRegex(OSError, "injected"):
                self.load(self.records[:1], self.questions[:1])
            self.assertEqual(before, {p: p.read_bytes() for p in self.out.glob("*")})

    def test_unknown_observations_never_count_as_hit_or_miss(self):
        for key, metric in (("bypass", "IHR"), ("ood_intercepted", "OOD_IR"), ("lsh_caught", "ICR")):
            for i in (0, 1):
                rows = [dict(r) for r in self.records[:2]]
                del rows[i][key]
                loaded = self.load(rows, self.questions[:2])
                self.assertIsNone(getattr(loaded[i], key))
                result = compute_metrics(loaded)
                self.assertIsNone(result["metrics"][metric])
                self.assertNotIn(metric, result["zero_denominator"]["overall"])
                self.assertEqual(result["missing_measurements"][key], 1)
                self.assertFalse(result["graduation_eligible"])

    def test_disjoint_latency_never_creates_paired_measurements(self):
        for n in range(2, 10):
            rows = [dict(r) for r in self.records[:n]]
            for i, row in enumerate(rows):
                del row[("latency_sys2_ms", "latency_hybrid_ms")[i % 2]]
            data = self.load(rows, self.questions[:n])
            self.assertIsNone(compute_metrics(data)["metrics"]["P95_LATENCY_REDUCTION"])
            complete = replace(data[0], latency_hybrid_ms=n, latency_sys2_ms=2*n)
            self.assertEqual(compute_metrics([complete, *data[1:]])["metrics"]["P95_LATENCY_REDUCTION"], 0.5)

    def test_duplicate_requests_and_relabelled_pairs_cannot_inflate_eligibility(self):
        original = self.load(self.records[:2], self.questions[:2])
        for n in (2, 30, 60):
            with self.assertRaisesRegex(ValueError, "DUPLICATE_REQUEST_ID"):
                compute_metrics(original * n)
            renamed = [replace(r, request_id=str(i)) for i, r in enumerate(original * n)]
            result = compute_metrics(renamed)
            for field, name in (("domain_strata", "math"), ("class_strata", "algebra")):
                self.assertEqual(result[field][name]["n"], 2*n)
                self.assertEqual(result[field][name]["n_pairs"], 2)
            self.assertFalse(result["graduation_eligible"])

    def test_boolean_count_and_probability_domains_are_strict(self):
        row = self.load(self.records[:1], self.questions[:1])[0]
        for keys, bad in (
            (("bypass", "s1_correct", "s2_correct", "ood", "ood_intercepted", "lsh_caught",
              "actual_contradiction", "packet_expired", "synthetic"), (0, 1, "false", [], {})),
            (("tokens_hybrid", "tokens_sys2_only", "packet_state_eff"), (-0.1, 1.5, True, "2", -1)),
            (("latency_hybrid_ms", "latency_sys2_ms", "s1_conf", "packet_conf_eff"),
             (-0.1, math.nan, math.inf, "1", False)),
        ):
            for key, value in product(keys, bad):
                with self.assertRaises(ValueError):
                    replace(row, **{key: value})
        for sha in ("0", "g" * 64, 1, ["fake"]):
            with self.assertRaisesRegex(ValueError, "PAIR_SHA_FORMAT_INVALID"):
                compute_metrics([replace(row, pair_sha256=sha)])
        for key in ("ece_bins", "min_samples_per_class", "min_samples_per_domain", "min_samples_per_stratum"):
            for bad in (1.1, -0.1, "1", True):
                with self.assertRaises(ValueError):
                    compute_metrics([row], **{key: bad})

    def test_explore_ineligible_never_enters_clean_pool(self):
        row = self.load(self.records[1:2], self.questions[1:2])[0]
        for field, invalid in (("packet_state_eff", 1), ("packet_conf_eff", 0.299),
                               ("packet_status", "FROZEN"), ("packet_expired", True)):
            for v in (invalid, None):
                bad = replace(row, **{field: v})
                with self.assertRaises(MetricsRefused):
                    compute_metrics([bad])
                report = compute_metrics([bad], strict_explore=False)
                self.assertEqual(report["n_records"], 0)
                self.assertFalse(report["graduation_eligible"])


class AuditProperties(unittest.TestCase):
    def test_sampling_is_exactly_once_and_packet_binding_is_immutable(self):
        packet = _make_seed_packet(100, "x")
        packet.vec_header.epi.state_eff = 2
        for seed in range(12):
            replay, clean = ShadowAuditor(seed), ShadowAuditor(seed)
            for i in range(5):
                rid = str(i)
                value = clean.observe(rid, packet, 100)
                for retry in range(4):
                    self.assertEqual(value, replay.observe(rid, packet, 100 + retry))
                with self.assertRaisesRegex(ShadowAuditError, "REQUEST_PACKET_MISMATCH"):
                    replay.observe(rid, None, 100)
            self.assertEqual(replay.decisions, clean.decisions)

    def test_review_replay_must_match_original_input(self):
        for seed in range(4):
            router = A2AVecRouter(EventStore(), AnchorVerifier())
            packet = _make_seed_packet(100, "x")
            router.ingest(packet, 100)
            audit = ShadowAuditor(seed, 1.0, router)
            audit.observe("r", packet, 100)
            audit.record_review("r", "ok", "ok", 101)
            for answer, agree in (("bad", None), ("ok", False), ("ok", "false")):
                with self.assertRaises(ShadowAuditError):
                    audit.record_review("r", "ok", answer, 102, agree)
            self.assertEqual(len(audit.reviews), 1)
            self.assertEqual(packet.vec_header.epi.conf, 0.95)

    def test_receipt_retains_rng_seed_and_original_packet_state(self):
        for seed in range(5):
            receipt = build_router_receipt(seed=seed)
            self.assertEqual(receipt["rng_seed"], seed)
            self.assertTrue(receipt["simulated_anchors"])
            self.assertTrue(receipt["conflict_receipt"]["simulated_anchor"])
            self.assertTrue(receipt["all_checks_ok"])
            for k in ("r_lsh", "conf_base", "state_eff"):
                self.assertEqual(receipt["seed"][k], receipt["conflict_receipt"]["before"][k])
            self.assertEqual(receipt.pop("receipt_sha256"), receipt_sha256(receipt))

    def test_lock_rejects_direct_relative_and_symlink_escapes(self):
        with tempfile.TemporaryDirectory() as td:
            outside, root = Path(td) / "spec", Path(td) / "package"
            root.mkdir()
            outside.write_bytes(b"spec")
            (root / "link").symlink_to(outside)
            lock = root / "BASELINE.lock"
            for path in (outside, "../spec", "link"):
                lock.write_text("spec_file: %s\nspec_sha256: %s\n" %
                                (path, hashlib.sha256(outside.read_bytes()).hexdigest()))
                with self.assertRaisesRegex(IntegrityError, "BASELINE_PATH_ESCAPE"):
                    integrity.verify_baseline_registry(lock, root)

    def test_pinned_manifest_cannot_silently_drop_a_dependency(self):
        manifest = json.loads(integrity.DEFAULT_MANIFEST_PATH.read_text())
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "manifest"
            with patch.object(integrity, "DEFAULT_MANIFEST_PATH", path):
                for i in range(len(manifest["files"])):
                    rows = manifest["files"][:]
                    rows.pop(i)
                    path.write_text(json.dumps(dict(manifest, files=rows)))
                    with self.assertRaisesRegex(IntegrityError, "MANIFEST_SHA256_MISMATCH"):
                        integrity.verify_dependencies()


if __name__ == "__main__":
    unittest.main()
