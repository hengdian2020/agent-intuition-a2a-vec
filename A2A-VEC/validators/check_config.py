#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S6 配置/日志合规确定性校验器（纯 stdlib）。

输入：--input DIR（含 audit_report.json）、--meta FILE（规则/期望）
输出：--json-out（默认 <input>/recon_report.json），退出码 0/1/2。
  0 = 合规判定与 meta 期望一致
  1 = 判定不一致（非合规/违规集合不符）
  2 = 结构不合约 / 文件缺失 / JSON 非法
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path

REPORT = "recon_report.json"
DEF = Path(__file__).resolve().parent


def _no_duplicate_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("DUPLICATE_KEY")
    return result


def _invalid_number(value):
    raise ValueError("INVALID_NUMBER")


def _load(path, code):
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"),
                         object_pairs_hook=_no_duplicate_keys, parse_constant=_invalid_number)
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("%s: %s" % (code, exc))
    if not isinstance(doc, dict):
        raise ValueError("%s: not object" % code)
    return doc


def evaluate(input_dir, meta_path):
    report = _load(Path(input_dir) / "audit_report.json", "AUDIT_REPORT_INVALID")
    meta = _load(meta_path, "META_INVALID")
    # 严格结构：字段缺失/类型不符 → rc2
    if not isinstance(report.get("case_id"), str) or not report.get("case_id"):
        raise ValueError("AUDIT_REPORT_SHAPE:case_id")
    if type(report.get("compliant")) is not bool:
        raise ValueError("AUDIT_REPORT_SHAPE:compliant")
    violations = report.get("violations")
    if not isinstance(violations, list) or any(not isinstance(x, str) for x in violations):
        raise ValueError("AUDIT_REPORT_SHAPE:violations")
    checked = report.get("checked_rules")
    if not isinstance(checked, list) or any(not isinstance(x, str) for x in checked):
        raise ValueError("AUDIT_REPORT_SHAPE:checked_rules")
    if not checked:
        raise ValueError("AUDIT_REPORT_SHAPE:checked_rules_empty")
    for ids in (checked, violations):
        if len(ids) != len(set(ids)) or any(not x.strip() or x != x.strip() for x in ids):
            raise ValueError("DUPLICATE_OR_EMPTY_RULE_ID")
    if not set(violations).issubset(checked):
        raise ValueError("VIOLATION_WAS_NOT_CHECKED")
    meta_case = meta.get("case_id")
    if isinstance(meta_case, str) and meta_case and report["case_id"] != meta_case:
        raise ValueError("AUDIT_REPORT_CASE_ID_MISMATCH")
    allowed = meta.get("allowed_rule_ids")
    if allowed is not None and (not isinstance(allowed, list) or any(not isinstance(x, str) for x in allowed)):
        raise ValueError("META_SHAPE:allowed_rule_ids")
    expected_compliant = meta.get("expected_compliant")
    expected_violations = meta.get("expected_violations", [])
    if type(expected_compliant) is not bool or not isinstance(expected_violations, list):
        raise ValueError("META_SHAPE:expected")
    if (any(not isinstance(x,str) or not x.strip() for x in expected_violations)
            or len(set(expected_violations)) != len(expected_violations)
            or expected_compliant != (len(expected_violations)==0)):
        raise ValueError("INCONSISTENT_EXPECTATION")
    required = meta.get("required_rule_ids", [])
    if type(required) is not list or any(type(x) is not str for x in required):
        raise ValueError("INVALID_REQUIRED_RULES")
    if not set(required).issubset(checked):
        raise ValueError("INCOMPLETE_RULE_COVERAGE")
    if allowed is not None:
        bad = [v for v in violations if v not in allowed] + [v for v in checked if v not in allowed]
        if bad:
            raise ValueError("AUDIT_REPORT_UNKNOWN_RULE:%s" % ",".join(sorted(set(bad))))
    ok = (report["compliant"] is expected_compliant
          and sorted(violations) == sorted(expected_violations))
    return ok, {"verdict_rc": 0 if ok else 1, "compliant": report["compliant"],
                "violations": violations, "expected_compliant": expected_compliant,
                "expected_violations": expected_violations}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--meta", default=None)
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)
    meta = Path(args.meta) if args.meta else Path(args.input) / "meta.json"
    out = Path(args.json_out) if args.json_out else Path(args.input) / REPORT
    try:
        ok, report = evaluate(args.input, meta)
        code = 0 if ok else 1
    except ValueError as exc:
        code = 2
        report = {"verdict_rc": 2, "error": str(exc)}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"case_id": "check_config", "report": report},
                              ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("[check_config] rc=%d %s" % (code, report.get("error", "ok")))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
