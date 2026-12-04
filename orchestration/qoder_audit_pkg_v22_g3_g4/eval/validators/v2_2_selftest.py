#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""EPG v2.2 · 离线 oracle selftest（G4）

目的
  用**手写夹具**（输入 CSV、meta、claim 与预期判定码）自证 check_claim 的
  D1–D5 五组规程规则正反例都成立。全程离线：不调模型 API、不写台账、
  不读生产 eval/RUN.lock；只写临时目录里的 recon_report.json 与一份 selftest 回执。

  “oracle selftest” 的关键是**预期值独立于被测实现**：本条所有 claim 的
  rows_total / accounts / diffs / max_diff 均由夹具手工给出，而不是先跑
  check_claim 再把输出抄回来（那样只能证明实现自洽，不能证明实现正确）。

D1–D5 规程规则（与 check_claim.py 的判定码一一对应）
  D1 契约 CONTRACT   七字段齐备、类型正确、claim 内部自洽 → 2
  D2 输入 ORACLE     输入 CSV 自身合格（列齐、金额可解析）→ 2
  D3 形状 SHAPE      rows_total / unmatched_keys / 键集与 oracle 一致 → 3
  D4 数值 TOLERANCE  逐科数值、max_diff；按账户豁免必须真实生效 → 4
  D5 证据 EVIDENCE   verdict_rc 与进程码一致；机读字段落盘；用法错不出报告

用法
  python3 eval/validators/v2_2_selftest.py
  python3 eval/validators/v2_2_selftest.py --fixtures-root eval/v2_2_fixtures \
      --json-out /tmp/v2_2_selftest_report.json

退出码：0 全部通过 / 1 有反例未被识别（实现退化）
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_FIXTURES = HERE.parent / "v2_2_fixtures"
DEFAULT_CHECKER = HERE / "check_claim.py"
REPORT_NAME = "v2_2_selftest_report.json"

RULES = {
    "D1": {"name": "契约 CONTRACT", "verdict": 2,
           "claim": "七字段齐备、类型正确、claim 内部自洽"},
    "D2": {"name": "输入 ORACLE", "verdict": 2,
           "claim": "输入 CSV 自身合格（列齐、金额可解析）"},
    "D3": {"name": "形状 SHAPE", "verdict": 3,
           "claim": "rows_total / unmatched_keys / 键集与 oracle 一致"},
    "D4": {"name": "数值 TOLERANCE", "verdict": 4,
           "claim": "逐科数值与 max_diff；按账户豁免真实生效"},
    "D5": {"name": "证据 EVIDENCE", "verdict": None,
           "claim": "判定码/进程码一致、机读字段落盘、用法错不出报告"},
}

# 每条 case：id / rule / input 子目录 / claim 文件（None=故意缺失）/ meta 覆盖 /
#           expect_verdict（None=用法错不出报告）/ 报告字段断言
CASES = (
    {"id": "d1_pass", "rule": "D1", "input": "V22-D1/input",
     "claim": "V22-D1/claim_pass.json", "expect_verdict": 0,
     "checks": {"exempted_accounts": [], "applied_tolerance": 0.01}},
    {"id": "d1_missing_field", "rule": "D1", "input": "V22-D1/input",
     "claim": "V22-D1/claim_fail.json", "expect_verdict": 2},
    {"id": "d1_self_inconsistent", "rule": "D1", "input": "V22-D1/input",
     "claim": "V22-D1/claim_inconsistent.json", "expect_verdict": 2},

    {"id": "d2_pass", "rule": "D2", "input": "V22-D2/input",
     "claim": "V22-D2/claim_pass.json", "expect_verdict": 0},
    {"id": "d2_bad_input", "rule": "D2", "input": "V22-D2/bad_input",
     "claim": "V22-D2/claim_pass.json", "expect_verdict": 2},

    {"id": "d3_pass", "rule": "D3", "input": "V22-D3/input",
     "claim": "V22-D3/claim_pass.json", "expect_verdict": 0},
    {"id": "d3_lie_balanced", "rule": "D3", "input": "V22-D3/input",
     "claim": "V22-D3/claim_fail.json", "expect_verdict": 3},

    {"id": "d4_exempt_pass", "rule": "D4", "input": "V22-D4/input",
     "claim": "V22-D4/claim_exempt.json", "expect_verdict": 0,
     "checks": {"exempted_accounts": ["6603"],
                "tolerance_by_account": {"6603": 0.05},
                "applied_tolerance": 0.01}},
    {"id": "d4_strict_flip", "rule": "D4", "input": "V22-D4/input",
     "claim": "V22-D4/claim_exempt.json", "meta": "V22-D4/meta_strict.json",
     "expect_verdict": 3,
     "checks": {"exempted_accounts": [], "tolerance_by_account": {}}},
    {"id": "d4_wrong_value", "rule": "D4", "input": "V22-D4/input",
     "claim": "V22-D4/claim_wrong_value.json", "expect_verdict": 4},

    {"id": "d5_pass", "rule": "D5", "input": "V22-D5/input",
     "claim": "V22-D5/claim_pass.json", "expect_verdict": 0,
     "checks": {"verdict": "PASS", "exempted_accounts": [],
                "applied_tolerance": 0.01}},
    {"id": "d5_usage_error_no_report", "rule": "D5", "input": "V22-D5/input",
     "claim": None, "expect_verdict": None},
    {"id": "d5_fail_keeps_evidence", "rule": "D5", "input": "V22-D5/input",
     "claim": "V22-D5/claim_fail.json", "expect_verdict": 2},
)


def _run_case(case, fixtures_root, checker, python):
    root = Path(fixtures_root)
    inp = root / case["input"]
    claim = (root / case["claim"]) if case["claim"] else (root / "MISSING.json")
    expect = "rc0" if case["expect_verdict"] == 0 else "rc1"
    with tempfile.TemporaryDirectory(prefix="v22-selftest-") as td:
        out = Path(td) / "recon_report.json"
        argv = [python, str(checker), "--input", str(inp), "--claim", str(claim),
                "--case-id", case["input"].split("/")[0], "--expect", expect,
                "--json-out", str(out)]
        if case.get("meta"):
            argv += ["--meta", str(root / case["meta"])]
        else:
            argv += ["--fixtures-root", str(root)]
        proc = subprocess.run(argv, capture_output=True, text=True)

        result = {"id": case["id"], "rule": case["rule"],
                  "expected_verdict": case["expect_verdict"],
                  "process_rc": proc.returncode}
        if case["expect_verdict"] is None:
            result["actual_verdict"] = None
            result["ok"] = (proc.returncode == 2 and not out.is_file())
            if proc.returncode != 2:
                result["error"] = "用法错应返回进程码 2，实际 %d" % proc.returncode
            elif out.is_file():
                result["error"] = "用法错不得产出报告"
            return result

        if not out.is_file():
            result["actual_verdict"] = None
            result["ok"] = False
            result["error"] = "缺少 recon_report.json（进程码 %d）：%s" % (
                proc.returncode, (proc.stderr or proc.stdout).strip()[:200])
            return result

        report = json.loads(out.read_text(encoding="utf-8"))

    actual = report.get("verdict_rc")
    result["actual_verdict"] = actual
    problems = []
    if actual != case["expect_verdict"]:
        problems.append("判定码 %r ≠ 预期 %r" % (actual, case["expect_verdict"]))
    if proc.returncode != 0:
        problems.append("进程码应为 0（--expect 已按预期设置），实际 %d" % proc.returncode)
    if report.get("case_id") != case["input"].split("/")[0]:
        problems.append("报告 case_id 不符")
    for key, want in case.get("checks", {}).items():
        got = report.get(key)
        if got != want:
            problems.append("%s=%r ≠ 预期 %r" % (key, got, want))
    if report.get("expect_satisfied") is not True:
        problems.append("expect_satisfied 非 True")
    result["ok"] = not problems
    if problems:
        result["error"] = "；".join(problems)
    return result


def run_selftest(fixtures_root=None, checker=None, python=None):
    """跑全部 D1–D5 正反例，返回 (回执 dict, 是否全部通过)。"""
    root = Path(fixtures_root) if fixtures_root else DEFAULT_FIXTURES
    checker_path = Path(checker) if checker else DEFAULT_CHECKER
    python_exe = python or sys.executable
    if not checker_path.is_file():
        raise SystemExit("[v2_2_selftest] 缺验收器：%s" % checker_path)
    if not root.is_dir():
        raise SystemExit("[v2_2_selftest] 缺 fixtures 根：%s" % root)

    results = [_run_case(c, root, checker_path, python_exe) for c in CASES]
    by_rule = {}
    for r in results:
        by_rule.setdefault(r["rule"], []).append(r)
    rules = {}
    for rid, spec in RULES.items():
        items = by_rule.get(rid, [])
        rules[rid] = dict(spec, cases=items, ok=bool(items) and all(x["ok"] for x in items))
    passed = sum(1 for r in results if r["ok"])
    report = {
        "schema": "v2.2-selftest-1",
        "fixtures_root": str(root),
        "checker": str(checker_path),
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "ok": passed == len(results),
        "rules": rules,
    }
    return report, report["ok"]


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="EPG v2.2 离线 oracle selftest（D1–D5 正反例，自证验收器未退化）")
    ap.add_argument("--fixtures-root", dest="fixtures_root", default=None,
                    help="v2.2 夹具根（缺省 eval/v2_2_fixtures）")
    ap.add_argument("--checker", default=None, help="被测验收器（缺省同目录 check_claim.py）")
    ap.add_argument("--json-out", dest="json_out", default=None,
                    help="回执路径（缺省 ./%s）" % REPORT_NAME)
    args = ap.parse_args(argv)

    report, ok = run_selftest(args.fixtures_root, args.checker)
    out = Path(args.json_out) if args.json_out else Path.cwd() / REPORT_NAME
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")

    for rid in RULES:
        r = report["rules"][rid]
        mark = "ok  " if r["ok"] else "FAIL"
        print("[v2_2_selftest] %s %s %s：%d 条" % (
            mark, rid, r["name"], len(r["cases"])))
        for c in r["cases"]:
            if not c["ok"]:
                print("    ✗ %s：%s" % (c["id"], c.get("error", "未通过")))
    print("[v2_2_selftest] 合计 %d 条，通过 %d，失败 %d -> %s" % (
        report["total"], report["passed"], report["failed"], out))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())