#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""G3 回归：recon_report.json 的机读容忍字段。

口径（EPG v2.2）：
  applied_tolerance    实际生效的默认容忍（float）
  exempted_accounts    按账户豁免的 account_id（升序 string[]）
  tolerance_by_account 豁免账户 → 适用容忍（float map）
  tolerance_source     meta / cli / default

这些字段必须与判定码同生共死：判定失败的证据文件里也要有，
否则事后复核无法回答“当时按什么容忍判的”。
"""
import json
from pathlib import Path

import check_claim

REPO = Path(__file__).resolve().parents[3]
FIX = REPO / "eval" / "v2_2_fixtures"


def run(tmp_path, case, claim_name, extra=()):
    out = tmp_path / ("%s.report.json" % claim_name.replace(".json", ""))
    argv = ["--input", str(FIX / case / "input"),
            "--claim", str(FIX / case / claim_name),
            "--case-id", case, "--expect", "rc0",
            "--json-out", str(out)] + list(extra)
    rc = check_claim.main(argv)
    return rc, json.loads(out.read_text(encoding="utf-8"))


def test_fields_present_without_meta(tmp_path):
    rc, rep = run(tmp_path, "V22-D5", "claim_pass.json")
    assert rc == 0 and rep["verdict_rc"] == 0
    assert rep["applied_tolerance"] == 0.01
    assert rep["exempted_accounts"] == []
    assert rep["tolerance_by_account"] == {}
    assert rep["tolerance_source"] == "default"


def test_fields_are_machine_readable_types(tmp_path):
    _, rep = run(tmp_path, "V22-D4", "claim_exempt.json",
                 ["--fixtures-root", str(FIX)])
    assert isinstance(rep["applied_tolerance"], float)
    assert isinstance(rep["exempted_accounts"], list)
    assert all(isinstance(k, str) for k in rep["exempted_accounts"])
    assert isinstance(rep["tolerance_by_account"], dict)
    assert all(isinstance(v, float) for v in rep["tolerance_by_account"].values())


def test_meta_exemption_is_reflected(tmp_path):
    _, rep = run(tmp_path, "V22-D4", "claim_exempt.json",
                 ["--fixtures-root", str(FIX)])
    assert rep["verdict_rc"] == 0
    assert rep["tolerance_source"] == "meta"
    assert rep["applied_tolerance"] == 0.01
    assert rep["exempted_accounts"] == ["6603"]
    assert rep["tolerance_by_account"] == {"6603": 0.05}


def test_cli_tolerance_is_applied_and_labelled(tmp_path):
    _, rep = run(tmp_path, "V22-D5", "claim_pass.json", ["--tolerance", "0.02"])
    assert rep["applied_tolerance"] == 0.02
    assert rep["tolerance_source"] == "cli"
    assert rep["exempted_accounts"] == []


def test_failure_report_still_carries_tolerance_evidence(tmp_path):
    rc, rep = run(tmp_path, "V22-D4", "claim_wrong_value.json",
                  ["--fixtures-root", str(FIX)])
    assert rc == 1
    assert rep["verdict_rc"] == 4
    assert rep["applied_tolerance"] == 0.01
    assert rep["exempted_accounts"] == ["6603"]
    assert rep["tolerance_by_account"] == {"6603": 0.05}


def test_contract_failure_report_still_carries_evidence(tmp_path):
    rc, rep = run(tmp_path, "V22-D1", "claim_fail.json",
                  ["--fixtures-root", str(FIX)])
    assert rc == 1 and rep["verdict_rc"] == 2
    assert rep["applied_tolerance"] == 0.01
    assert rep["exempted_accounts"] == []