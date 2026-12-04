#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""G4 回归：离线 oracle selftest（D1–D5 正反例自证）。

判据不是“selftest 自己说 ok”，而是：
  1) 五组规则都同时存在正例与反例（否则“全过”可能是空过）；
  2) 反例的预期判定码与实现实际判定码逐条对齐；
  3) D4 豁免是承重的：同一 claim 换严格 meta 必须由 0 翻成 3；
  4) 全程不写台账、不触生产证据。
"""
import json
from pathlib import Path

import v2_2_selftest

REPO = Path(__file__).resolve().parents[3]
LOG = REPO / "logs" / "skill_events.jsonl"
PILOT = REPO / "logs" / "pilot_skill_events.jsonl"


def _cases(report, rule):
    return report["rules"][rule]["cases"]


def test_selftest_all_rules_pass():
    report, ok = v2_2_selftest.run_selftest()
    assert ok, report
    assert report["schema"] == "v2.2-selftest-1"
    assert report["total"] == len(v2_2_selftest.CASES)
    assert report["passed"] == report["total"]
    assert set(report["rules"]) == {"D1", "D2", "D3", "D4", "D5"}


def test_every_rule_has_positive_and_negative_direction():
    report, _ = v2_2_selftest.run_selftest()
    for rid in ("D1", "D2", "D3", "D4", "D5"):
        expected = {c["expected_verdict"] for c in _cases(report, rid)}
        assert 0 in expected, "%s 缺正例" % rid
        assert any(v not in (0, None) for v in expected), "%s 缺反例" % rid
        assert all(c["ok"] for c in _cases(report, rid)), rid


def test_d4_exemption_is_load_bearing():
    report, _ = v2_2_selftest.run_selftest()
    by_id = {c["id"]: c for c in _cases(report, "D4")}
    assert by_id["d4_exempt_pass"]["expected_verdict"] == 0
    assert by_id["d4_exempt_pass"]["actual_verdict"] == 0
    assert by_id["d4_strict_flip"]["expected_verdict"] == 3
    assert by_id["d4_strict_flip"]["actual_verdict"] == 3
    assert by_id["d4_wrong_value"]["actual_verdict"] == 4


def test_selftest_writes_no_ledger(tmp_path):
    before = {p: (p.read_bytes() if p.is_file() else None) for p in (LOG, PILOT)}
    report, ok = v2_2_selftest.run_selftest()
    assert ok
    after = {p: (p.read_bytes() if p.is_file() else None) for p in (LOG, PILOT)}
    assert before == after, "离线 selftest 不得写任何台账"


def test_selftest_cli_emits_machine_receipt(tmp_path, capsys):
    out = tmp_path / "receipt.json"
    rc = v2_2_selftest.main(["--json-out", str(out)])
    assert rc == 0
    doc = json.loads(out.read_text(encoding="utf-8"))
    assert doc["ok"] is True
    assert doc["failed"] == 0
    assert "合计" in capsys.readouterr().out


def test_usage_error_case_proves_no_report(tmp_path):
    report, _ = v2_2_selftest.run_selftest()
    case = [c for c in _cases(report, "D5") if c["id"] == "d5_usage_error_no_report"][0]
    assert case["expected_verdict"] is None
    assert case["process_rc"] == 2
    assert case["ok"] is True