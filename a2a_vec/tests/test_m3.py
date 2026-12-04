"""M3 tests: seven metrics, 5% shadow auditing closed loop, and R1 sha256 gate."""

import hashlib
import json
import os
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from a2a_vec.anchors import AnchorVerifier, DEFAULT_ANCHOR_ENGINES
from a2a_vec.m3.integrity import (
    IntegrityError,
    read_bytes_stable,
    verify_baseline_anchor,
    verify_baseline_registry,
    verify_dependencies,
)
from a2a_vec.m3.metrics import (
    AUX_P95_KEY,
    METRIC_KEYS,
    EvalRecord,
    MetricsRefused,
    compute_metrics,
)
from a2a_vec.m3.pair_provenance import compute_pair_sha256, verify_pair_sha256
from a2a_vec.m3.router_receipt import build_router_receipt, receipt_sha256
from a2a_vec.m3.shadow_audit import ShadowAuditError, ShadowAuditor
from a2a_vec.router import A2AVecRouter
from a2a_vec.schema import (
    A2AVecPacket,
    ActHeader,
    Anchor,
    EpiHeader,
    Payload,
    Receipt,
    RelHeader,
    SemHeader,
    VecHeader,
)
from a2a_vec.simhash import compute_simhash
from a2a_vec.store import EventStore


def make_receipt(claim_key, output_sha, finished_at, principal="runner_seed"):
    return Receipt(
        run_id="run_m3",
        engine_id="check_claim_v1",
        engine_sha256=DEFAULT_ANCHOR_ENGINES["check_claim_v1"],
        argv_sha256="argv_m3",
        exit_code=0,
        output_sha256=output_sha,
        claim_key=claim_key,
        started_at=finished_at - 5,
        finished_at=finished_at,
        principal=principal,
        artifact_root_writable_by_agent=False,
    )


def make_packet(
    pkt_id,
    src,
    assertion,
    now,
    conf=0.95,
    claim_key="recon:7001",
    polarity="POS",
    op="ASSERT",
    anchors=None,
    r_lsh=10,
    target_id=None,
):
    vec = VecHeader(
        sem=SemHeader(domain=(12, 405), lsh=compute_simhash(assertion)),
        epi=EpiHeader(
            conf=conf,
            ttl=86400,
            half_life=21600,
            max_lifetime=604800,
            r_lsh=r_lsh,
            state_eff=1,
        ),
        rel=RelHeader(op=op, refs=[], target_id=target_id),
        act=ActHeader(op_code="CONSTRAINT", prio=8),
    )
    payload = Payload(assertion=assertion, claim_key=claim_key, polarity=polarity)
    return A2AVecPacket(
        id=pkt_id,
        src=src,
        vec_header=vec,
        payload=payload,
        ts=now,
        created_at=now,
        last_verified_at=now,
        anchors=anchors or [],
    )


def seed_valid_packet(router, now, pkt_id="pkt_m3", conf=0.95):
    claim_key = "recon:7001"
    anchor = Anchor(
        kind="TOOL_RUN",
        uri="artifacts/m3/seed.json",
        sha256="sha_m3_seed",
        receipt=make_receipt(claim_key, "sha_m3_seed", now),
    )
    packet = make_packet(
        pkt_id,
        "seed_src",
        "实测：科目7001期末余额为负",
        now,
        conf=conf,
        claim_key=claim_key,
        anchors=[anchor],
    )
    result = router.ingest(packet, now)
    if result["status"] != "INGESTED_OK":
        raise AssertionError("seed packet failed: %s" % result)
    return packet


def good_records(n_exploit=40, n_explore=40, domain="math", problem_class="algebra"):
    records = []
    for i in range(n_exploit):
        is_ood = i % 10 == 0
        records.append(
            EvalRecord(
                request_id="e%d" % i,
                mode="exploit",
                packet_id="p_e%d" % i,
                s1_correct=(i % 2 == 0),
                s2_correct=True,
                s1_conf=0.90,
                tokens_hybrid=100,
                tokens_sys2_only=300,
                latency_hybrid_ms=10.0,
                latency_sys2_ms=100.0,
                ood=is_ood,
                ood_intercepted=True if is_ood else None,
                actual_contradiction=is_ood,
                lsh_caught=True if is_ood else None,
                packet_state_eff=2,
                packet_status="ACTIVE",
                packet_conf_eff=0.80,
                packet_expired=False,
                domain=domain,
                problem_class=problem_class,
                pair_sha256=compute_pair_sha256(
                    {
                        "question": "Q%d" % i,
                        "reference_answer": "A",
                        "domain": domain,
                        "problem_class": problem_class,
                    }
                ),
            )
        )
    for i in range(n_explore):
        records.append(
            EvalRecord(
                request_id="x%d" % i,
                mode="explore",
                packet_id="p_x%d" % i,
                s1_correct=None,
                s2_correct=True,
                tokens_hybrid=300,
                tokens_sys2_only=300,
                latency_hybrid_ms=100.0,
                latency_sys2_ms=100.0,
                ood=False,
                actual_contradiction=False,
                packet_state_eff=2,
                packet_status="ACTIVE",
                packet_conf_eff=0.80,
                packet_expired=False,
                domain=domain,
                problem_class=problem_class,
                pair_sha256=compute_pair_sha256(
                    {
                        "question": "Qx%d" % i,
                        "reference_answer": "A",
                        "domain": domain,
                        "problem_class": problem_class,
                    }
                ),
            )
        )
    return records


class TestM3Metrics(unittest.TestCase):
    def test_seven_metrics_layered(self):
        result = compute_metrics(good_records())
        self.assertEqual(result["n_records"], 80)
        self.assertEqual(result["strata"]["exploit"]["n"], 40)
        self.assertEqual(result["strata"]["explore"]["n"], 40)
        self.assertEqual(result["strata"]["overall"]["n"], 80)
        self.assertEqual(result["domain_strata"]["math"]["n"], 80)
        self.assertEqual(result["class_strata"]["algebra"]["n"], 80)
        self.assertEqual(result["domain_strata"]["math"]["metrics"]["IHR"], 0.5)
        for key in METRIC_KEYS:
            self.assertIn(key, result["metrics"])
        self.assertIn(AUX_P95_KEY, result["metrics"])

        overall = result["metrics"]
        self.assertAlmostEqual(overall["IHR"], 0.5, places=12)
        self.assertAlmostEqual(overall["IA"], 0.5, places=12)
        self.assertAlmostEqual(overall["Regret"], 0.5, places=12)
        self.assertAlmostEqual(overall["TCR"], 1.0 - 16000.0 / 24000.0, places=12)
        self.assertAlmostEqual(overall["ECE"], 0.4, places=12)
        self.assertAlmostEqual(overall["OOD_IR"], 1.0, places=12)
        self.assertAlmostEqual(overall["ICR"], 1.0, places=12)
        # overall P95 hybrid is still 100 ms (the explore tail), so the
        # auxiliary reduction is 0.0 overall; the exploit stratum shows 0.9.
        self.assertAlmostEqual(overall[AUX_P95_KEY], 0.0, places=12)
        self.assertAlmostEqual(
            result["strata"]["exploit"]["metrics"][AUX_P95_KEY], 0.9, places=12
        )

        self.assertEqual(result["strata"]["exploit"]["metrics"]["IHR"], 1.0)
        self.assertEqual(result["strata"]["explore"]["metrics"]["IHR"], 0.0)
        # explore never bypasses, so IA has no denominator in that stratum
        self.assertIsNone(result["strata"]["explore"]["metrics"]["IA"])

    def test_zero_denominator_returns_none(self):
        result = compute_metrics([], min_samples_per_stratum=0)
        for key in METRIC_KEYS:
            self.assertIsNone(result["metrics"][key])
            self.assertIsNone(result["strata"]["overall"]["metrics"][key])
        self.assertIsNone(result["metrics"][AUX_P95_KEY])
        self.assertFalse(result["graduation_eligible"])
        self.assertIn("STRATUM_MISSING:exploit", result["blocking_reasons"])
        self.assertIn("ZERO_DENOMINATOR:overall:IHR", result["blocking_reasons"])
        self.assertIn("IHR", result["zero_denominator"]["overall"])
        self.assertIn("only overall None blocks", result["zero_denominator_policy"])

    def test_ece_bins_configurable(self):
        records = [
            EvalRecord(request_id="a", mode="exploit", s1_conf=0.2, s1_correct=False),
            EvalRecord(request_id="b", mode="exploit", s1_conf=0.8, s1_correct=True),
        ]
        ece2 = compute_metrics(records, ece_bins=2, min_samples_per_stratum=0)
        ece7 = compute_metrics(records, ece_bins=7, min_samples_per_stratum=0)
        self.assertAlmostEqual(ece2["metrics"]["ECE"], 0.2, places=12)
        self.assertAlmostEqual(ece7["metrics"]["ECE"], 0.2, places=12)
        self.assertEqual(ece2["config"]["ece_bins"], 2)
        self.assertEqual(ece7["config"]["ece_bins"], 7)
        with self.assertRaises(ValueError):
            compute_metrics(records, ece_bins=0)

    def test_regret_definition(self):
        records = [
            EvalRecord(request_id="1", mode="exploit", s1_correct=False, s2_correct=True),
            EvalRecord(request_id="2", mode="exploit", s1_correct=False, s2_correct=False),
            EvalRecord(request_id="3", mode="exploit", s1_correct=True, s2_correct=True),
            EvalRecord(request_id="4", mode="exploit", s1_correct=None, s2_correct=True),
        ]
        result = compute_metrics(records, min_samples_per_stratum=0)
        self.assertAlmostEqual(result["metrics"]["Regret"], 1.0 / 3.0, places=12)

    def test_refuses_explore_from_ineligible_packet(self):
        base = EvalRecord(
            request_id="x",
            mode="explore",
            packet_state_eff=2,
            packet_status="ACTIVE",
            packet_conf_eff=0.80,
            packet_expired=False,
        )
        cases = [
            (replace(base, packet_status="FROZEN"), "PACKET_NOT_ACTIVE"),
            (replace(base, packet_status="SUSPENDED"), "PACKET_NOT_ACTIVE"),
            (replace(base, packet_expired=True), "PACKET_EXPIRED"),
            (replace(base, packet_state_eff=1), "STATE_LT_2"),
            (replace(base, packet_conf_eff=0.10), "CONF_BELOW_0.30"),
            (replace(base, packet_status=None), "PROVENANCE_MISSING"),
        ]
        for record, expected in cases:
            with self.assertRaises(MetricsRefused) as cm:
                compute_metrics([record], min_samples_per_stratum=0)
            self.assertEqual(cm.exception.code, "EXPLORE_SOURCE_VIOLATION")
            self.assertIn(expected, cm.exception.violations[0]["reason"])

    def test_non_strict_marks_contamination(self):
        good = EvalRecord(
            request_id="ok",
            mode="explore",
            packet_state_eff=2,
            packet_status="ACTIVE",
            packet_conf_eff=0.80,
            packet_expired=False,
        )
        bad = replace(good, request_id="bad", packet_expired=True)
        result = compute_metrics(
            [good, bad], min_samples_per_stratum=0, strict_explore=False
        )
        self.assertEqual(result["n_records"], 1)
        self.assertEqual(result["explore_guard"]["contaminated_records"], 1)
        self.assertIn("STRATUM_CONTAMINATION:1", result["blocking_reasons"])
        self.assertFalse(result["graduation_eligible"])

    def test_r2_synthetic_forces_ineligible(self):
        result = compute_metrics(good_records(), synthetic=True)
        self.assertFalse(result["graduation_eligible"])
        self.assertIn("SYNTHETIC_DATA", result["blocking_reasons"])
        self.assertFalse(result["acceptance_thresholds_applied"])

    def test_r2_insufficient_samples(self):
        result = compute_metrics(good_records(n_exploit=5, n_explore=5))
        self.assertFalse(result["graduation_eligible"])
        self.assertTrue(
            any(r.startswith("INSUFFICIENT_SAMPLES:exploit") for r in result["blocking_reasons"])
        )
        self.assertTrue(
            any(r.startswith("INSUFFICIENT_SAMPLES:explore") for r in result["blocking_reasons"])
        )

    def test_r2_no_quality_threshold_hardcoded(self):
        # A perfectly valid sample with terrible quality still returns eligible:
        # the calculator never decides "graduated" and never applies 60/55/98.5%.
        records = good_records()
        poor = []
        for record in records:
            if record.mode == "exploit":
                poor.append(replace(record, s1_correct=False, s1_conf=0.99))
            else:
                poor.append(record)
        result = compute_metrics(poor)
        self.assertTrue(result["graduation_eligible"])
        self.assertEqual(result["blocking_reasons"], [])
        self.assertEqual(result["policy"], "R2_NO_GRADUATION_JUDGEMENT")
        self.assertFalse(result["acceptance_thresholds_applied"])
        self.assertEqual(result["metrics"]["IA"], 0.0)
        self.assertEqual(result["metrics"]["Regret"], 1.0)

    def test_r2_domain_class_29_still_blocks(self):
        # C2: 29 records in one domain/class is below the 30-pair floor,
        # even when the per-mode stratum floor is disabled.
        result = compute_metrics(
            good_records(n_exploit=15, n_explore=14),
            min_samples_per_stratum=0,
        )
        self.assertEqual(result["domain_strata"]["math"]["n"], 29)
        self.assertEqual(result["class_strata"]["algebra"]["n"], 29)
        self.assertFalse(result["graduation_eligible"])
        self.assertIn(
            "INSUFFICIENT_DOMAIN_SAMPLES:math(29<30)",
            result["blocking_reasons"],
        )
        self.assertIn(
            "INSUFFICIENT_CLASS_SAMPLES:algebra(29<30)",
            result["blocking_reasons"],
        )

    def test_r2_domain_class_30_passes(self):
        # Exactly 30 pairs in the domain/class clears that sub-gate; the
        # calculator still does not judge quality or graduation.
        result = compute_metrics(
            good_records(n_exploit=15, n_explore=15),
            min_samples_per_stratum=0,
        )
        self.assertEqual(result["domain_strata"]["math"]["n"], 30)
        self.assertEqual(result["class_strata"]["algebra"]["n"], 30)
        self.assertTrue(result["graduation_eligible"])
        self.assertFalse(
            any("DOMAIN_SAMPLES" in r or "CLASS_SAMPLES" in r for r in result["blocking_reasons"])
        )

    def test_domain_class_missing_is_not_imputed(self):
        # A record without provenance cannot silently become an UNKNOWN
        # stratum that satisfies the floor.
        record = EvalRecord(
            request_id="nodim",
            mode="exploit",
            s1_correct=True,
            s2_correct=True,
            s1_conf=0.9,
            tokens_hybrid=100,
            tokens_sys2_only=300,
        )
        result = compute_metrics([record], min_samples_per_stratum=0)
        self.assertEqual(result["domain_strata"], {})
        self.assertEqual(result["class_strata"], {})
        self.assertIn("DOMAIN_STRATUM_MISSING:1", result["blocking_reasons"])
        self.assertIn("CLASS_STRATUM_MISSING:1", result["blocking_reasons"])

    def test_tampered_pair_sha_detected(self):
        # R-A: the execution side computes the source-pair hash; metrics only
        # consumes it.  Changing a source field must be detectable.
        pair = {
            "question": "求 2+2",
            "reference_answer": "4",
            "domain": "math",
            "problem_class": "arithmetic",
        }
        recorded = compute_pair_sha256(pair)
        tampered = dict(pair, reference_answer="5")
        self.assertNotEqual(recorded, compute_pair_sha256(tampered))
        with self.assertRaises(ValueError) as cm:
            verify_pair_sha256(tampered, recorded)
        self.assertIn("PAIR_SHA256_MISMATCH", str(cm.exception))

    def test_mixed_batch_synthetic_blocks(self):
        # R-B: 30 real + 5 synthetic, batch flag False.  Synthetic records
        # must be excluded from every domain/class n and block graduation.
        real = good_records(n_exploit=15, n_explore=15)
        synthetic = [
            replace(real[i], request_id="synthetic_%d" % i, synthetic=True)
            for i in range(5)
        ]
        result = compute_metrics(real + synthetic, min_samples_per_stratum=0)
        self.assertEqual(result["n_records"], 30)
        self.assertEqual(result["domain_strata"]["math"]["n"], 30)
        self.assertEqual(result["class_strata"]["algebra"]["n"], 30)
        self.assertEqual(len(result["synthetic_records"]), 5)
        self.assertFalse(result["graduation_eligible"])
        self.assertIn("SYNTHETIC_RECORD:synthetic_0", result["blocking_reasons"])
        self.assertIn("SYNTHETIC_RECORD:synthetic_4", result["blocking_reasons"])

    def test_explore_record_cannot_claim_bypass(self):
        with self.assertRaises(ValueError):
            EvalRecord(request_id="x", mode="explore", bypass=True)


class TestM3ShadowAudit(unittest.TestCase):
    def test_shadow_rate_reproducible_evidence(self):
        now = 1000000
        packet = make_packet("p_rate", "src", "可复现抽样包", now)
        packet.vec_header.epi.state_eff = 2
        a1 = ShadowAuditor(seed=20261202)
        a2 = ShadowAuditor(seed=20261202)
        self.assertEqual(a1.p_shadow, 0.05)

        sampled = 0
        for i in range(20000):
            rid = "req_%d" % i
            d1 = a1.observe(rid, packet, now)
            d2 = a2.observe(rid, packet, now)
            self.assertEqual(d1["rand_val"], d2["rand_val"])
            self.assertEqual(d1["sampled"], d2["sampled"])
            for key in (
                "request_id",
                "packet_id",
                "p_shadow",
                "rand_val",
                "sampled",
                "mode",
            ):
                self.assertIn(key, d1)
            if d1["sampled"]:
                sampled += 1
                self.assertEqual(d1["mode"], "SHADOW_SYSTEM2")
            else:
                self.assertEqual(d1["mode"], "SYSTEM1_ONLY")

        rate = sampled / 20000.0
        self.assertGreater(rate, 0.045)
        self.assertLess(rate, 0.055)

    def test_frozen_unverified_expired_never_sampled(self):
        now = 2000000
        eligible = make_packet("p_ok", "src", "合格包", now)
        eligible.vec_header.epi.state_eff = 2

        frozen = replace_packet(eligible, "p_frozen", status="FROZEN")
        suspended = replace_packet(eligible, "p_susp", status="SUSPENDED")
        unverified = replace_packet(eligible, "p_unv")
        unverified.vec_header.epi.state_eff = 1
        expired = make_packet("p_exp", "src", "过期包", now - 100000)
        expired.vec_header.epi.state_eff = 2
        expired.last_verified_at = now - 100000

        auditor = ShadowAuditor(seed=7, p_shadow=1.0)
        for name, packet in (
            ("frozen", frozen),
            ("suspended", suspended),
            ("unverified", unverified),
            ("expired", expired),
        ):
            for i in range(100):
                decision = auditor.observe("%s_%d" % (name, i), packet, now)
                self.assertFalse(decision["sampled"])
                self.assertEqual(decision["mode"], "NOT_ELIGIBLE")
                self.assertIsNone(decision["rand_val"])
                self.assertIsNotNone(decision["reason"])

    def test_agreement_does_not_raise_conf_or_refresh_time(self):
        now = 3000000
        router = A2AVecRouter(EventStore(), AnchorVerifier())
        packet = seed_valid_packet(router, now)
        auditor = ShadowAuditor(seed=1, p_shadow=1.0, router=router)
        auditor.observe("req_agree", packet, now)
        before = (
            packet.vec_header.epi.conf,
            packet.last_verified_at,
            packet.vec_header.epi.r_lsh,
        )
        evidence = auditor.record_review(
            "req_agree", "余额为负", "余额为负", now + 10
        )
        self.assertEqual(evidence["mode"], "AGREE_NO_MUTATION")
        self.assertFalse(evidence["conf_raised"])
        self.assertFalse(evidence["last_verified_at_refreshed"])
        self.assertEqual(
            (
                packet.vec_header.epi.conf,
                packet.last_verified_at,
                packet.vec_header.epi.r_lsh,
            ),
            before,
        )

    def test_conflict_penalty_and_radius_tightening(self):
        now = 4000000
        store = EventStore()
        router = A2AVecRouter(store, AnchorVerifier())
        packet = seed_valid_packet(router, now, conf=0.95)
        self.assertEqual(packet.vec_header.epi.r_lsh, 10)
        auditor = ShadowAuditor(seed=1, p_shadow=1.0, router=router)
        auditor.observe("req_conflict", packet, now)

        evidence = auditor.record_review(
            "req_conflict", "余额为负", "余额为正", now + 10
        )
        self.assertEqual(evidence["mode"], "CONFLICT_CLOSED_LOOP")
        self.assertEqual(evidence["router_status"], "CONTRADICT_DOWNGRADED")
        self.assertEqual(evidence["alpha"], 0.5)
        self.assertAlmostEqual(evidence["factor"], 0.525, places=12)
        self.assertAlmostEqual(evidence["before"]["conf_base"], 0.95, places=12)
        self.assertAlmostEqual(evidence["after"]["conf_base"], 0.49875, places=12)
        self.assertAlmostEqual(evidence["delta_conf_base"], 0.49875 - 0.95, places=12)
        self.assertEqual(evidence["before"]["r_lsh"], 10)
        self.assertEqual(evidence["after"]["r_lsh"], 8)
        self.assertEqual(evidence["delta_r_lsh"], -2)
        self.assertFalse(evidence["conf_raised"])
        self.assertEqual(len(evidence["ledger_entry_sha256"]), 64)
        self.assertIn("alpha=0.5", evidence["formula_version"])

        self.assertAlmostEqual(packet.vec_header.epi.conf, 0.49875, places=12)
        self.assertEqual(packet.vec_header.epi.r_lsh, 8)

        # The refuter really landed in the store as a high-priority,
        # machine-anchored CONTRADICT (state_eff=2, prio=10).
        refuter = store.packets[evidence["contradict_packet_id"]]
        self.assertEqual(refuter.vec_header.epi.state_eff, 2)
        self.assertEqual(refuter.vec_header.act.prio, 10)
        self.assertEqual(refuter.vec_header.rel.op, "CONTRADICT")
        self.assertEqual(refuter.vec_header.rel.target_id, packet.id)

    def test_conflict_replay_is_idempotent(self):
        now = 5000000
        router = A2AVecRouter(EventStore(), AnchorVerifier())
        packet = seed_valid_packet(router, now, conf=0.90)
        auditor = ShadowAuditor(seed=2, p_shadow=1.0, router=router)
        auditor.observe("req_idem", packet, now)

        first = auditor.record_review("req_idem", "A", "B", now + 1)
        self.assertEqual(first["router_status"], "CONTRADICT_DOWNGRADED")
        conf_after_first = packet.vec_header.epi.conf
        r_after_first = packet.vec_header.epi.r_lsh

        second = auditor.record_review("req_idem", "A", "B", now + 2)
        self.assertTrue(second["idempotent"])
        self.assertEqual(second["router_status"], "IDEMPOTENT_OK")
        self.assertEqual(packet.vec_header.epi.conf, conf_after_first)
        self.assertEqual(packet.vec_header.epi.r_lsh, r_after_first)
        self.assertEqual(second["delta_r_lsh"], 0)

    def test_review_requires_sampled_request(self):
        now = 6000000
        router = A2AVecRouter(EventStore(), AnchorVerifier())
        packet = seed_valid_packet(router, now)
        auditor = ShadowAuditor(seed=3, p_shadow=0.0, router=router)
        auditor.observe("req_not_sampled", packet, now)
        with self.assertRaises(ShadowAuditError) as cm:
            auditor.record_review("req_not_sampled", "A", "B", now)
        self.assertEqual(cm.exception.code, "REVIEW_WITHOUT_SHADOW_SAMPLE")

    def test_p_shadow_configurable(self):
        now = 7000000
        packet = make_packet("p_zero", "src", "零概率", now)
        packet.vec_header.epi.state_eff = 2
        auditor = ShadowAuditor(seed=4, p_shadow=0.0)
        for i in range(100):
            self.assertFalse(auditor.observe("z%d" % i, packet, now)["sampled"])
        with self.assertRaises(ValueError):
            ShadowAuditor(p_shadow=1.5)


class TestM3RouterReceipt(unittest.TestCase):
    def test_real_router_receipt_is_machine_readable(self):
        receipt = build_router_receipt()
        self.assertEqual(receipt["schema"], "a2a_vec.m3.router_receipt/1")
        self.assertTrue(receipt["all_checks_ok"])
        self.assertEqual(
            receipt["conflict_receipt"]["router_status"], "CONTRADICT_DOWNGRADED"
        )
        self.assertEqual(receipt["replay_receipt"]["router_status"], "IDEMPOTENT_OK")
        self.assertEqual(receipt["replay_receipt"]["delta_conf_base"], 0)
        self.assertEqual(receipt["replay_receipt"]["delta_r_lsh"], 0)
        self.assertTrue(receipt["ledger"]["chain_ok"])
        self.assertTrue(receipt["checks"]["dedup_never_wider_than_min"])
        self.assertTrue(receipt["checks"]["router_dedup_cap_uses_min"])
        self.assertTrue(receipt["router_dedup_cap"]["uses_min"])
        self.assertEqual(receipt["router_dedup_cap"]["effective"], 10)
        self.assertEqual(receipt["router_dedup_cap"]["status"], "INGESTED_OK")
        self.assertFalse(receipt["router_dedup_cap"]["freeze_triggered"])
        for row in receipt["dedup_cap"]["cases"]:
            self.assertLessEqual(
                row["actual"], min(row["candidate_recall_r"], row["dedup_merge_r"])
            )
        body = {k: v for k, v in receipt.items() if k != "receipt_sha256"}
        self.assertEqual(receipt["receipt_sha256"], receipt_sha256(body))


class TestM3Integrity(unittest.TestCase):
    def test_real_dependencies_verify(self):
        result = verify_dependencies()
        self.assertTrue(result["ok"])
        paths = [item["path"] for item in result["verified"]]
        self.assertIn("a2a_vec/calibration/calibration.json", paths)
        self.assertIn("a2a_vec/BASELINE.lock", paths)
        self.assertIn("a2a_vec_v1_0_2_final.md", paths)
        self.assertTrue(result["baseline"]["ok"])
        self.assertEqual(result["policy"], "R1_FAIL_CLOSED")
        self.assertEqual(
            result["baseline"]["anchor"]["lock_sha256"],
            result["baseline"]["lock_sha256"],
        )

    def test_baseline_lock_tamper_detected_by_out_of_lock_anchor(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec = root / "spec.md"
            spec.write_text("spec-v1", encoding="utf-8")
            lock = root / "BASELINE.lock"
            lock.write_text(
                "spec_file: spec.md\nspec_sha256: %s\npython_version: 3.9.6\n"
                % hashlib.sha256(b"spec-v1").hexdigest(),
                encoding="utf-8",
            )
            anchor = root / "BASELINE_ANCHOR.json"
            anchor.write_text(
                json.dumps(
                    {
                        "lock_sha256": hashlib.sha256(lock.read_bytes()).hexdigest(),
                        "spec_sha256": hashlib.sha256(spec.read_bytes()).hexdigest(),
                    }
                ),
                encoding="utf-8",
            )
            anchor_sha = hashlib.sha256(anchor.read_bytes()).hexdigest()
            manifest = root / "manifest.json"
            manifest.write_text(
                json.dumps(
                    {
                        "version": "test",
                        "files": [
                            {"path": "spec.md", "role": "spec", "sha256": hashlib.sha256(spec.read_bytes()).hexdigest()},
                            {"path": "BASELINE.lock", "role": "baseline_lock", "sha256": hashlib.sha256(lock.read_bytes()).hexdigest()},
                            {"path": "BASELINE_ANCHOR.json", "role": "baseline_anchor", "sha256": anchor_sha},
                        ],
                    }
                ),
                encoding="utf-8",
            )

            # Attacker edits the lock and updates the manifest entry, but
            # cannot update the code-pinned anchor without a code change.
            tampered = lock.read_text(encoding="utf-8") + "python_version: 3.11\n"
            lock.write_text(tampered, encoding="utf-8")
            data = json.loads(manifest.read_text(encoding="utf-8"))
            for entry in data["files"]:
                if entry["path"] == "BASELINE.lock":
                    entry["sha256"] = hashlib.sha256(lock.read_bytes()).hexdigest()
            manifest.write_text(json.dumps(data), encoding="utf-8")

            with self.assertRaises(IntegrityError) as cm:
                verify_dependencies(
                    manifest,
                    root,
                    anchor_path=anchor,
                    expected_anchor_sha256=anchor_sha,
                )
            self.assertEqual(cm.exception.code, "BASELINE_LOCK_SHA256_MISMATCH")

    def test_baseline_anchor_tamper_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec = root / "spec.md"
            spec.write_text("spec-v1", encoding="utf-8")
            lock = root / "BASELINE.lock"
            lock.write_text(
                "spec_file: spec.md\nspec_sha256: %s\n"
                % hashlib.sha256(b"spec-v1").hexdigest(),
                encoding="utf-8",
            )
            anchor = root / "BASELINE_ANCHOR.json"
            anchor.write_text(
                json.dumps(
                    {
                        "lock_sha256": hashlib.sha256(lock.read_bytes()).hexdigest(),
                        "spec_sha256": hashlib.sha256(spec.read_bytes()).hexdigest(),
                    }
                ),
                encoding="utf-8",
            )
            expected = hashlib.sha256(anchor.read_bytes()).hexdigest()
            # Tamper after the expected hash was pinned; no manifest is needed
            # for this direct anchor test.
            anchor.write_text(anchor.read_text(encoding="utf-8") + "\n", encoding="utf-8")
            with self.assertRaises(IntegrityError) as cm:
                verify_baseline_anchor(anchor, expected)
            self.assertEqual(cm.exception.code, "BASELINE_ANCHOR_SHA256_MISMATCH")

    def test_read_rejects_file_changed_during_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "changing.bin"
            target.write_bytes(b"one version")
            before = SimpleNamespace(st_dev=1, st_ino=2, st_size=11, st_mtime_ns=100)
            after = SimpleNamespace(st_dev=1, st_ino=2, st_size=11, st_mtime_ns=101)
            calls = {"n": 0}

            def stat_effect(_path):
                # R-C: shims may inject extra os.stat calls.  First call is
                # "before"; every later call is "after", so the test does not
                # depend on exactly two calls.
                calls["n"] += 1
                return before if calls["n"] == 1 else after

            with mock.patch(
                "a2a_vec.m3.integrity.os.stat", side_effect=stat_effect
            ):
                with self.assertRaises(IntegrityError) as cm:
                    read_bytes_stable(target)
            self.assertEqual(cm.exception.code, "FILE_CHANGED_DURING_READ")

    def test_tampered_calibration_copy_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "calibration.json").write_text(
                '{"tampered": true}', encoding="utf-8"
            )
            declared = hashlib.sha256(b'{"original": true}').hexdigest()
            manifest = {
                "version": "test",
                "files": [
                    {
                        "path": "calibration.json",
                        "role": "calibration",
                        "sha256": declared,
                    }
                ],
            }
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaises(IntegrityError) as cm:
                verify_dependencies(
                    manifest_path, root, verify_baseline_lock=False
                )
            self.assertEqual(cm.exception.code, "SHA256_MISMATCH")

    def test_missing_dependency_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = {
                "version": "test",
                "files": [
                    {"path": "nope.json", "role": "x", "sha256": "0" * 64}
                ],
            }
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaises(IntegrityError) as cm:
                verify_dependencies(
                    manifest_path, root, verify_baseline_lock=False
                )
            self.assertEqual(cm.exception.code, "MISSING_DEPENDENCY")

    def test_empty_manifest_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path = root / "manifest.json"
            manifest_path.write_text(
                json.dumps({"version": "test", "files": []}), encoding="utf-8"
            )
            with self.assertRaises(IntegrityError) as cm:
                verify_dependencies(
                    manifest_path, root, verify_baseline_lock=False
                )
            self.assertEqual(cm.exception.code, "MANIFEST_EMPTY")

    def test_baseline_registered_spec_tamper_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec = root / "spec.md"
            spec.write_text("tampered spec", encoding="utf-8")
            lock = root / "BASELINE.lock"
            lock.write_text(
                "spec_file: spec.md\nspec_sha256: %s\n"
                % hashlib.sha256(b"original spec").hexdigest(),
                encoding="utf-8",
            )
            with self.assertRaises(IntegrityError) as cm:
                verify_baseline_registry(lock, root)
            self.assertEqual(cm.exception.code, "BASELINE_SPEC_SHA256_MISMATCH")

    def test_baseline_incomplete_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            lock = root / "BASELINE.lock"
            lock.write_text("spec_file: spec.md\n", encoding="utf-8")
            with self.assertRaises(IntegrityError) as cm:
                verify_baseline_registry(lock, root)
            self.assertEqual(cm.exception.code, "BASELINE_LOCK_INCOMPLETE")

    def test_manifest_must_declare_baseline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dep = root / "dep.json"
            dep.write_bytes(b"dep")
            manifest = {
                "version": "test",
                "files": [
                    {
                        "path": "dep.json",
                        "role": "calibration",
                        "sha256": hashlib.sha256(b"dep").hexdigest(),
                    }
                ],
            }
            manifest_path = root / "manifest.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaises(IntegrityError) as cm:
                verify_dependencies(manifest_path, root, verify_baseline_lock=True)
            self.assertEqual(cm.exception.code, "BASELINE_LOCK_NOT_DECLARED")


def replace_packet(packet, new_id, status=None):
    """Clone a packet for negative eligibility cases (avoid shared mutation)."""
    import copy

    clone = copy.deepcopy(packet)
    clone.id = new_id
    if status is not None:
        clone.status = status
    return clone


if __name__ == "__main__":
    unittest.main(verbosity=2)
