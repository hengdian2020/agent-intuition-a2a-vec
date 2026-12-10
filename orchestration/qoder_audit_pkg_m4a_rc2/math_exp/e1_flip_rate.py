#!/usr/bin/env python3
"""E1 翻转率聚合工具（何工 2026-12-04 裁定：E1 改为同条件重复 k 轮的 E1 翻转率作前置）

用途：
  把「单轮 E1 布尔判定」升级为「同条件重复 k 轮的翻转率」前置门，
  并把 E1 拆成两个子条件分别统计，以定位翻转的根因。

E1 定义（来自 eval/validators/derive_metrics.py）：
  E1 通过 ⟺ (p_c_ge_p_a AND s_c_le_s_a)
    p_c_ge_p_a : C 臂 Q3（采纳率） ≥ A 臂 Q3
    s_c_le_s_a : C 臂平均步数 ≤ A 臂平均步数
  代码中 E1 = not (p_c_ge_p_a and s_c_le_s_a)，即 E1「不通过」表示该轮命中问题。

两种翻转率口径（同时输出，供何工裁定阈值口径）：
  A. 相邻翻转率 = 相邻两轮 E1 结果不同的次数 / (k-1)
  B. 不一致率   = min(通过数, 失败数) / k        （与多数派不一致的轮占比）

用法：
  python3 e1_flip_rate.py <eval_report.json> [<eval_report.json> ...]
  python3 e1_flip_rate.py --from-dir <metrics 目录>     # 自动收集 eval_report.json
  python3 e1_flip_rate.py --ledger <pilot_skill_events*.jsonl>   # 从台账重算 E1（需备 claim 对照）
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List


def _load_report(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def extract_q3_and_steps(report: Dict[str, Any]) -> Dict[str, Any]:
    """从 eval_report.json 抽出 A/C 两臂的 Q3 与平均步数。"""
    metrics = report.get("metrics") or {}
    arms = report.get("arms") or {}

    # 实测字段名：arms[arm]["q3_value"] / arms[arm]["q4_steps"]
    # 注意：arms 是「以 arm 名为键」但同一 arm 可能有多个 condition 变体
    #   （如 C 有 condition=retrieval_on 与 condition=retrieval_on+retrieval_off 两条）
    #   ⇒ E1 取「主变体」：condition == "retrieval_on"（retrieval_off 是消融臂，不参与 E1）
    MAIN_COND = "retrieval_on"

    def _pick(arm_name: str, field: str):
        """取该臂主变体（condition==retrieval_on）的字段值；无 condition 字段的视为主变体。"""
        cands = []
        for key, v in arms.items():
            if not isinstance(v, dict):
                continue
            if v.get("arm") != arm_name and key != arm_name:
                continue
            cond = v.get("condition")
            val = v.get(field)
            if not isinstance(val, (int, float)):
                continue
            cands.append((0 if cond == MAIN_COND else (1 if cond is None else 2), float(val)))
        if not cands:
            return None
        cands.sort(key=lambda x: x[0])
        return cands[0][1]

    q3_by_arm: Dict[str, float] = {}
    steps_by_arm: Dict[str, float] = {}
    for arm_name in ("A", "B", "C", "C'"):
        v3 = _pick(arm_name, "q3_value")
        vst = _pick(arm_name, "q4_steps")
        if v3 is not None:
            q3_by_arm[arm_name] = v3
        if vst is not None:
            steps_by_arm[arm_name] = vst

    # 回退：metrics.Q3.by_arm
    if "A" not in q3_by_arm:
        q3 = metrics.get("Q3") or {}
        by = q3.get("by_arm") or {}
        if isinstance(by, dict):
            for arm, v in by.items():
                if isinstance(v, (int, float)):
                    q3_by_arm[arm] = float(v)

    def _num(x: Any) -> float | None:
        if isinstance(x, (int, float)):
            return float(x)
        if isinstance(x, dict):
            for k in ("value", "mean", "avg"):
                if isinstance(x.get(k), (int, float)):
                    return float(x[k])
        return None

    q3_a = _num(q3_by_arm.get("A"))
    q3_c = _num(q3_by_arm.get("C"))
    steps_a = _num(steps_by_arm.get("A"))
    steps_c = _num(steps_by_arm.get("C"))
    return {
        "q3_a": q3_a, "q3_c": q3_c,
        "steps_a": steps_a, "steps_c": steps_c,
    }


def judge_e1(report: Dict[str, Any]) -> Dict[str, Any]:
    v = extract_q3_and_steps(report)
    p_c_ge_p_a = None
    s_c_le_s_a = None
    if v["q3_c"] is not None and v["q3_a"] is not None:
        p_c_ge_p_a = v["q3_c"] >= v["q3_a"]
    if v["steps_c"] is not None and v["steps_a"] is not None:
        s_c_le_s_a = v["steps_c"] <= v["steps_a"]
    e1_pass = None
    if p_c_ge_p_a is not None and s_c_le_s_a is not None:
        e1_pass = bool(p_c_ge_p_a and s_c_le_s_a)
    return {
        "e1_pass": e1_pass,
        "p_c_ge_p_a": p_c_ge_p_a,
        "s_c_le_s_a": s_c_le_s_a,
        "detail": v,
    }


def flip_rates(results: List[bool]) -> Dict[str, Any]:
    k = len(results)
    if k == 0:
        return {"k": 0}
    passed = sum(1 for x in results if x)
    failed = k - passed
    adjacent = None
    if k >= 2:
        flips = sum(1 for i in range(1, k) if results[i] != results[i - 1])
        adjacent = flips / (k - 1)
    inconsistent = (min(passed, failed) / k) if k else None
    # 稳定度：全部一致时为 1.0
    stability = 1.0 if min(passed, failed) == 0 else (max(passed, failed) / k)
    return {
        "k": k,
        "results": results,
        "passed": passed,
        "failed": failed,
        "adjacent_flip_rate": adjacent,
        "inconsistent_rate": inconsistent,
        "stability": stability,
        "verdict": ("STABLE" if min(passed, failed) == 0 else "UNSTABLE"),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("reports", nargs="*", help="eval_report.json 路径")
    ap.add_argument("--from-dir", help="目录（递归找 eval_report.json）")
    ap.add_argument("--label", default="", help="本组标签")
    ap.add_argument("--warn-rate", type=float, default=1 / 3, help="警告阈值（翻转率）")
    ap.add_argument("--fail-rate", type=float, default=1 / 3, help="不通过阈值（翻转率）")
    args = ap.parse_args()

    paths: List[Path] = [Path(p) for p in args.reports]
    if args.from_dir:
        paths += sorted(Path(args.from_dir).rglob("eval_report.json"))
    if not paths:
        print("用法：e1_flip_rate.py <report.json> ... | --from-dir <dir>", file=sys.stderr)
        return 2

    rows = []
    for p in paths:
        try:
            rep = _load_report(p)
        except Exception as e:
            print(f"  [skip] {p}: {e}", file=sys.stderr)
            continue
        j = judge_e1(rep)
        rows.append((p, j))

    print(f"=== E1 逐轮明细（label={args.label or '默认'}）===")
    for p, j in rows:
        d = j["detail"]
        print(f"  {p.parent.name}/{p.name}:")
        print(f"      E1通过={j['e1_pass']}  q3: C={d['q3_c']} vs A={d['q3_a']} → p_c_ge_p_a={j['p_c_ge_p_a']}"
              f"  |  steps: C={d['steps_c']} vs A={d['steps_a']} → s_c_le_s_a={j['s_c_le_s_a']}")

    known = [(p, j) for p, j in rows if j["e1_pass"] is not None]
    if not known:
        print("  [无可判定的轮次：缺 Q3 或步数]")
        return 3

    results = [j["e1_pass"] for _, j in known]
    st = flip_rates(results)

    # 子条件各自的翻转率（根因定位）
    def sub_rate(key: str) -> Dict[str, Any]:
        vals = [j[key] for _, j in known if j[key] is not None]
        return flip_rates(vals) if vals else {"k": 0}

    sub_p = sub_rate("p_c_ge_p_a")
    sub_s = sub_rate("s_c_le_s_a")

    print()
    print("=== E1 翻转率（k 轮同条件重复）===")
    print(f"  轮数 k = {st['k']}   E1 逐轮 = {st['results']}")
    print(f"  通过 {st['passed']} / 未通过 {st['failed']}")
    print(f"  口径A 相邻翻转率 = {st['adjacent_flip_rate']}")
    print(f"  口径B 不一致率   = {st['inconsistent_rate']}")
    print(f"  稳定度 = {st['stability']}   判定 = {st['verdict']}")
    print()
    print("=== 子条件各自稳定性（根因定位）===")
    for name, s, key in (("p_c_ge_p_a（采纳率 C≥A）", sub_p, "p_c_ge_p_a"),
                         ("s_c_le_s_a（步数 C≤A）", sub_s, "s_c_le_s_a")):
        if s.get("k"):
            print(f"  {name}: 逐轮={s['results']} 翻转率(A)={s['adjacent_flip_rate']} "
                  f"不一致率(B)={s['inconsistent_rate']} → {s['verdict']}")
        else:
            print(f"  {name}: 无数据")

    print()
    worst = max(
        [x for x in (st["adjacent_flip_rate"], st["inconsistent_rate"]) if x is not None] or [0.0]
    )
    print(f"=== 前置门判定（阈值：警告 >{args.warn_rate}，不通过 >{args.fail_rate}）===")
    if worst > args.fail_rate:
        print(f"  ❌ 前置不通过：翻转率 {worst:.3f} > {args.fail_rate}")
        print("  ⇒ 按何工裁定「E1 翻转率作前置」，本轮设计不可靠，**不进入正式跑批**；")
        print("    建议：①提高 k 轮数以稳定估计 ②拆分子条件分别设阈值 ③按第五波 §四「停下来谈难度」处理")
        return 1
    if worst > args.warn_rate:
        print(f"  ⚠ 有条件通过（结论降级）：翻转率 {worst:.3f}，超过警告阈值 {args.warn_rate}")
        return 0
    print(f"  ✅ 前置通过：翻转率 {worst:.3f} ≤ {args.fail_rate}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
