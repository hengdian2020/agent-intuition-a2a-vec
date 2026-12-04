#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T1-3 阈值推导：用已有两轮实测数据算 P95 与建议阈值（审计方独立复算）。

数据源：
  · G2（换骨架后）R3/evidence/run/*/run_manifest.json —— 审计方本机读取
  · P4（换载体前）G2_ROUND2_20261204/TOKEN_AND_WALL.md §(e) —— 人工誊录并标注来源

口径与任务卡一致：
  timeout    = ceil(P95(wallclock) × 1.3)
  max_turns  = ceil(P95(turns)     × 1.3)
P95 用 nearest-rank 法（n 小样本的标准做法，避免插值假设）。
"""
import glob
import json
import math
import os
import statistics

R3 = "/Users/apple/Desktop/Agent直觉培养/RE_SKELETON_20261204/R3"

# P4（换载体前基线，誊录自 G2_ROUND2_20261204/TOKEN_AND_WALL.md §(e)）
P4 = [
    # (题, max_turns, 墙钟s, ran_tests)
    ("Q01", 40, 392.483, True),
    ("Q02", 40, 187.239, True),
    ("Q03", 40, 328.607, True),
    ("Q04", 40, 128.606, True),
    ("Q05", 40, 161.870, True),
    ("Q06", 40, 151.437, True),
    ("Q07b", 60, 688.248, True),
    ("Q08", 40, 131.849, True),
]
# P4 首次超时的 Q07：903.392s，ran_tests=false ⇒ 不计入有效槽位（装置限制）


def p95_nearest_rank(values):
    """nearest-rank P95：ceil(0.95 × n) 位（1-based）。"""
    vs = sorted(values)
    if not vs:
        return None
    k = max(1, math.ceil(0.95 * len(vs)))
    return vs[k - 1]


def report(name, walls, turns, note=""):
    print("=" * 74)
    print("%s%s" % (name, ("　" + note) if note else ""))
    print("=" * 74)
    if not walls:
        print("  （无有效样本）")
        return None
    w_p95 = p95_nearest_rank(walls)
    t_p95 = p95_nearest_rank(turns) if turns else None
    print("  样本 n = %d" % len(walls))
    print("  墙钟s : min=%.3f  中位=%.3f  均值=%.3f  max=%.3f  P95(nearest-rank)=%.3f"
          % (min(walls), statistics.median(walls), statistics.mean(walls), max(walls), w_p95))
    if t_p95 is not None:
        print("  轮次  : min=%d  中位=%.1f  均值=%.1f  max=%d  P95(nearest-rank)=%d"
              % (min(turns), statistics.median(turns), statistics.mean(turns), max(turns), t_p95))
    rec = {
        "n": len(walls), "wall_min": min(walls), "wall_median": statistics.median(walls),
        "wall_mean": statistics.mean(walls), "wall_max": max(walls), "wall_p95": w_p95,
        "turn_min": min(turns) if turns else None,
        "turn_median": statistics.median(turns) if turns else None,
        "turn_max": max(turns) if turns else None,
        "turn_p95": t_p95,
        "timeout_rec": math.ceil(w_p95 * 1.3) if w_p95 else None,
        "max_turns_rec": math.ceil(t_p95 * 1.3) if t_p95 else None,
    }
    print("  ⇒ 建议 timeout    = ceil(P95 × 1.3) = ceil(%.3f × 1.3) = **%d s**"
          % (w_p95, rec["timeout_rec"]))
    if t_p95 is not None:
        print("  ⇒ 建议 max_turns  = ceil(P95 × 1.3) = ceil(%d × 1.3) = **%d**"
              % (t_p95, rec["max_turns_rec"]))
        if "P4" in name or "合并" in name:
            print("     ⚠ 轮次口径提示：P4 的 num_turns 实测 **72–133**，"
                  "与传入上限 40/60 不同口径（内层工具调用轮 vs 模型回合上限）⇒ 本行仅供参考，"
                  "轮次阈值以口径 A（G2 同装置同口径）为准")
    return rec


def load_g2():
    """读 G2 换骨架线的槽位 manifest，取 EXECUTED 的墙钟与轮次。"""
    rows = []
    for d in sorted(glob.glob(os.path.join(R3, "evidence", "run", "*"))):
        mp = os.path.join(d, "run_manifest.json")
        if not os.path.isfile(mp):
            continue
        try:
            j = json.load(open(mp, encoding="utf-8"))
        except Exception:
            continue
        st = j.get("slot_status")
        if st != "EXECUTED":
            continue
        el = j.get("elapsed_sec")
        tn = (j.get("parsed") or {}).get("num_turns")
        if el is None:
            continue
        rows.append((os.path.basename(d), el, tn, j.get("max_turns")))
    return rows


def main():
    g2 = load_g2()
    print("【G2 槽位实测（审计方本机读 manifest）】")
    for n, el, tn, mt in g2:
        print("   %-16s elapsed=%8.3fs  turns=%-5s manifest.max_turns=%s"
              % (n, el, tn, mt))
    print()

    g2_walls = [r[1] for r in g2]
    g2_turns = [r[2] for r in g2 if isinstance(r[2], int)]

    p4_walls = [r[2] for r in P4]
    p4_turns = [r[1] for r in P4]

    rec_g2 = report("【口径 A】G2 换骨架后 · 有效槽位（EXECUTED）", g2_walls, g2_turns,
                    note="—— 当前主线的真实载体")
    print()
    rec_p4 = report("【口径 B】P4 换载体前 · 有效槽位（8/8）", p4_walls, p4_turns,
                    note="—— 长尾最重的一轮，含 Q07b 688.248s")

    print()
    print("=" * 74)
    print("【合并口径】P4 ∪ G2（两轮全部有效槽位，跨载体）")
    print("=" * 74)
    all_walls = p4_walls + g2_walls
    all_turns = p4_turns + g2_turns
    rec_all = report("", all_walls, all_turns)

    print()
    print("=" * 74)
    print("【对照】现行默认值（run_r3.py L30-31 / run_arm.py L447-448）")
    print("=" * 74)
    # ⚠ 对照的基准是【现行默认值 300s / 32 轮】能否覆盖该口径的实测最大值，
    #    而不是【建议值】能否覆盖（建议值按定义必然覆盖 P95）。上一版此处写反了。
    CUR_TIMEOUT, CUR_TURNS = 300, 32
    for label, r in (("A G2", rec_g2), ("B P4", rec_p4), ("C 合并", rec_all)):
        if not r:
            continue
        to, mt = r["timeout_rec"], r["max_turns_rec"]
        w_ok = CUR_TIMEOUT >= r["wall_max"]
        t_ok = CUR_TURNS >= r["turn_max"]
        print("  口径 %-7s 建议 timeout=%4ds / max_turns=%3d　│　现行 %ds/%d 轮 对该口径实测最大值："
              % (label, to, mt, CUR_TIMEOUT, CUR_TURNS))
        print("             墙钟 max=%.3f → %s　　轮次 max=%d → %s"
              % (r["wall_max"],
                 "✓ 覆盖" if w_ok else "✗ **不足，会强杀该最大值**",
                 r["turn_max"],
                 "✓ 覆盖" if t_ok else "✗ **不足，会强杀该最大值**"))

    print()
    print("【审计方建议（待何工批准）】")
    print("  采用口径 C（合并 P4 ∪ G2，n=%d），理由：跨载体两轮的**最坏情况**都要兜住，"
          % len(all_walls))
    print("  且 P95 nearest-rank 在小样本下不依赖分布假设。")
    print("  timeout    = %d s   （= ceil(%.3f × 1.3)；P4 max=688.248s 仍可能超 ⇒ 由 "
          "HARNESS_LIMIT_CUTOFF 单列兜底）"
          % (rec_all["timeout_rec"], rec_all["wall_p95"]))
    print("  max_turns  = %d  （= ceil(%d × 1.3)；P4 的 Q07b 重试槽用到 60 轮 ⇒ "
          "重试槽须显式标注并单独放宽）"
          % (rec_all["max_turns_rec"], rec_all["turn_p95"]))
    print()
    print("  ⚠ 与已签批的 M4 预算口径的一致性检查：")
    print("     已签批（P0-3）：单 session 600s / 40 轮。")
    print("     本推导：     单 session %d s / %d 轮。"
          % (rec_all["timeout_rec"], rec_all["max_turns_rec"]))
    if rec_all["timeout_rec"] <= 600:
        print("     ⇒ 墙钟一致（%d ≤ 600）" % rec_all["timeout_rec"])
    else:
        print("     ⇒ 墙钟超出已签批的 600s（%d > 600）⇒ 须回何工重签"
              % rec_all["timeout_rec"])
    if rec_all["max_turns_rec"] <= 40:
        print("     ⇒ 轮次一致（%d ≤ 40）" % rec_all["max_turns_rec"])
    else:
        print("     ⇒ 轮次超出已签批的 40 轮（%d > 40）⇒ 须回何工重签"
              % rec_all["max_turns_rec"])


if __name__ == "__main__":
    main()
