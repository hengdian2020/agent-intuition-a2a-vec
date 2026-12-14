#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T3-7 E1 拆分评估 —— 直接基于两批台账直算（避开 e1_flip_rate.py --from-dir 的 exit=2 缺陷）。

何工 2026-12-14 15:20 要求②：「E1 拆分评估直接基于两批台账直算」。

E1 口径（E1前置判定_口径与阈值定案_T3-2_20261205.md §二/§三）：
  · E1a 效果子条件 p_c_ge_p_a：C 臂 pass 率 ≥ A 臂 pass 率
  · E1b 步数子条件 s_c_le_s_a：C 臂步数均值 ≤ A 臂步数均值
  · 仅 A/C 臂 retrieval_on 主变体；C@retrieval_off 是检索消融臂，不进 E1
  · pass 判定 = 该 (轮,题,臂) 首条 validator 的 validator_rc == 0
  · 步数 = 该 (轮,题,臂) 首条 validator 的 steps
  · 相邻翻转率 = 相邻轮取值不同的对数 / (k-1)
  · 不一致率   = min(通过数, 失败数) / k   ← 以 e1_flip_rate.py:132 定义为准

台账只读，不写回。汇总结果由调用方另出独立文件。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROUND_ORDER = ["R-DEV-PILOT-K%d" % k for k in range(4, 9)]
E1_CONDITION = "retrieval_on"
E1_ARMS = ("A", "C")


def load_ledger(path):
    """只读解析台账，返回 validator 事件列表（保持文件顺序）。"""
    out = []
    with open(path, "r", encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError as e:
                raise SystemExit("台账解析失败 %s:%d %s" % (path, i, e))
            if r.get("event") != "validator":
                continue
            m = r.get("exp_meta")
            if isinstance(m, str):
                try:
                    m = json.loads(m)
                except json.JSONDecodeError:
                    m = {}
            m = m or {}
            out.append({
                "round": m.get("round_id"),
                "case": m.get("case_id"),
                "arm": m.get("arm"),
                "cond": m.get("condition"),
                "rc": r.get("validator_rc"),
                "steps": r.get("steps"),
                "task_id": r.get("task_id"),
                "ts": r.get("ts"),
                "runner": m.get("runner_sha256"),
            })
    return out


def first_per_slot(events):
    """同一 (round, case, arm, cond) 只取首条 —— 对应 Q3/Q4 的「首条 validator」口径。"""
    seen = {}
    for e in events:
        k = (e["round"], e["case"], e["arm"], e["cond"])
        if k not in seen:
            seen[k] = e
    return seen


def e1_by_round(slots):
    """按轮算 E1a / E1b 及步数。"""
    rows = []
    for rd in ROUND_ORDER:
        arms = {}
        for arm in E1_ARMS:
            cells = [v for (r, c, a, cd), v in slots.items()
                     if r == rd and a == arm and cd == E1_CONDITION]
            if not cells:
                continue
            n = len(cells)
            passed = sum(1 for v in cells if v["rc"] == 0)
            steps = [v["steps"] for v in cells if isinstance(v["steps"], (int, float))]
            arms[arm] = {
                "n": n,
                "pass": passed,
                "p": passed / n if n else None,
                "steps_mean": (sum(steps) / len(steps)) if steps else None,
            }
        if "A" in arms and "C" in arms:
            pa, pc = arms["A"]["p"], arms["C"]["p"]
            sa, sc = arms["A"]["steps_mean"], arms["C"]["steps_mean"]
            e1a = (pc is not None and pa is not None and pc >= pa)
            e1b = (sc is not None and sa is not None and sc <= sa)
            rows.append({
                "round": rd, "A": arms["A"], "C": arms["C"],
                "e1a": e1a, "e1b": e1b,
                "delta_steps": (sc - sa) if (sc is not None and sa is not None) else None,
            })
    return rows


def flip_rate(seq):
    """相邻翻转率 = 相邻不同对数 / (k-1)。"""
    if len(seq) < 2:
        return None
    return sum(1 for i in range(1, len(seq)) if seq[i] != seq[i - 1]) / (len(seq) - 1)


def inconsistency(seq):
    """不一致率 = min(通过数, 失败数) / k（以 e1_flip_rate.py:132 为准）。"""
    if not seq:
        return None
    t = sum(1 for x in seq if x)
    return min(t, len(seq) - t) / len(seq)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledgers", nargs="+", required=True, help="台账路径（只读）")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    all_events = []
    per_ledger = []
    for p in args.ledgers:
        ev = load_ledger(p)
        per_ledger.append((p, len(ev)))
        all_events.extend(ev)

    slots = first_per_slot(all_events)
    rows = e1_by_round(slots)

    seq_a = [r["e1a"] for r in rows]
    seq_b = [r["e1b"] for r in rows]
    all_steps = [s for r in rows for s in (r["A"]["steps_mean"], r["C"]["steps_mean"]) if s is not None]

    report = {
        "ledgers": [{"path": p, "validator_events": n} for p, n in per_ledger],
        "total_validator_events": len(all_events),
        "unique_slots": len(slots),
        "rounds": rows,
        "e1a": {
            "per_round": seq_a,
            "flip_rate": flip_rate(seq_a),
            "inconsistency": inconsistency(seq_a),
            "pass_count": sum(1 for x in seq_a if x),
            "k": len(seq_a),
        },
        "e1b": {
            "per_round": seq_b,
            "flip_rate": flip_rate(seq_b),
            "inconsistency": inconsistency(seq_b),
            "pass_count": sum(1 for x in seq_b if x),
            "k": len(seq_b),
        },
        "steps_overall": {
            "A_mean": (sum(r["A"]["steps_mean"] for r in rows) / len(rows)) if rows else None,
            "C_mean": (sum(r["C"]["steps_mean"] for r in rows) / len(rows)) if rows else None,
        },
    }
    # delta 分布
    deltas = [r["delta_steps"] for r in rows if r["delta_steps"] is not None]
    if deltas:
        report["steps_overall"]["delta_mean"] = sum(deltas) / len(deltas)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    print("=== T3-7 E1 拆分评估（两批台账直算）===")
    for d in report["ledgers"]:
        print("  台账 %s : %d 条 validator" % (Path(d["path"]).name, d["validator_events"]))
    print("  合计 validator %d 条 / 唯一格 %d" % (report["total_validator_events"], report["unique_slots"]))
    print()
    print("  轮  ｜ E1a p_c≥p_a ｜ E1b s_c≤s_a ｜ A步数 ｜ C步数 ｜ Δ(C−A)")
    for r in rows:
        print("  %-4s｜ %-11s ｜ %-11s ｜ %5.2f ｜ %5.2f ｜ %+0.2f" % (
            r["round"].replace("R-DEV-PILOT-", ""),
            "✅" if r["e1a"] else "❌",
            "✅" if r["e1b"] else "❌",
            r["A"]["steps_mean"], r["C"]["steps_mean"],
            r["delta_steps"] if r["delta_steps"] is not None else float("nan")))
    print()
    for key, label in (("e1a", "E1a"), ("e1b", "E1b")):
        d = report[key]
        print("  %s 逐轮=%s  翻转率=%.3f  不一致率=%.3f  通过 %d/%d" % (
            label, d["per_round"], d["flip_rate"], d["inconsistency"], d["pass_count"], d["k"]))
    s = report["steps_overall"]
    print("  步数：A 均值 %.2f / C 均值 %.2f / Δ均值 %+.2f" % (
        s["A_mean"], s["C_mean"], s.get("delta_mean", float("nan"))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
