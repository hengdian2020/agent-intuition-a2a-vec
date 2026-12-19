#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S8-2 预注册 ICR 正负对照探针与 M3 非零分母集成测试。"""
from __future__ import annotations

import hashlib
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "A2A-VEC" / "scripts"))

import s8_icr_probe as probe
from a2a_vec.m3.metrics import EvalRecord, compute_metrics


class TestS8ICRProbe(unittest.TestCase):
    def test_balanced_positive_and_negative_controls(self) -> None:
        rep = probe.run_probe_suite()
        self.assertEqual(rep["n_probes"], 24)
        self.assertEqual(rep["n_positive"], 12)
        self.assertEqual(rep["n_negative"], 12)
        self.assertEqual(rep["confusion"]["TP"], 12)
        self.assertEqual(rep["confusion"]["FP"], 0)
        self.assertEqual(rep["confusion"]["TN"], 12)
        self.assertEqual(rep["confusion"]["FN"], 0)
        self.assertEqual(rep["ICR"], 1.0)
        self.assertEqual(rep["FPR"], 0.0)
        self.assertEqual(rep["precision"], 1.0)

    def test_m3_compute_metrics_non_null_icr(self) -> None:
        rep = probe.run_probe_suite()
        records = []
        for idx, d in enumerate(rep["details"]):
            sha = hashlib.sha256(d["id"].encode("utf-8")).hexdigest()
            is_explore = (idx % 2 == 0)
            records.append(
                EvalRecord(
                    request_id=d["id"],
                    mode="explore" if is_explore else "exploit",
                    bypass=not is_explore,
                    packet_id="s8-pkt-01",
                    packet_status="ACTIVE",
                    packet_state_eff=2,
                    packet_conf_eff=0.85,
                    packet_expired=False,
                    s1_correct=not d["actual_contradiction"],
                    s2_correct=True,
                    s1_conf=0.80 + (idx % 5) * 0.03,
                    tokens_hybrid=100 + idx,
                    tokens_sys2_only=150 + idx,
                    latency_hybrid_ms=10.0,
                    latency_sys2_ms=20.0,
                    ood=(d["domain"] == "cross_domain_ood"),
                    ood_intercepted=(d["domain"] == "cross_domain_ood"),
                    actual_contradiction=d["actual_contradiction"],
                    lsh_caught=d["lsh_caught"],
                    domain=d["domain"],
                    problem_class=d["domain"],
                    pair_sha256=sha,
                    synthetic=True,
                )
            )
        m = compute_metrics(records, min_samples_per_stratum=1, min_samples_per_domain=1, min_samples_per_class=1)
        # 严格尊重 R2 防合成毕业门禁：探针记录必须标 synthetic=True，绝不伪装为真实评测毕业样本
        self.assertFalse(m["graduation_eligible"])
        self.assertTrue(any(r.startswith("SYNTHETIC_RECORD:") for r in m["blocking_reasons"]))
        self.assertEqual(len(m["synthetic_records"]), 24)


if __name__ == "__main__":
    unittest.main()
