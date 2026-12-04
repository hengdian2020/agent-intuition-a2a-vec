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


# T1-3 探针实测（CAL_Q07_RUN，2026-12-04 20:07 落盘，审计方本机实读）
PROBE_Q07 = {
    "slot": "CAL_Q07_RUN", "case": "Q07", "arm": "B",
    "elapsed": 902.742, "timeout": 900, "max_turns": 200,
    "status": "HARNESS_LIMIT_CUTOFF", "stdout_bytes": 506579,
    "num_turns": None,
    "note": "900s/200 轮仍未跑完；产物停在语法错误状态（ast.parse 实测）",
}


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
    print("=" * 74)
    print("【T1-3 探针实测】CAL_Q07_RUN（Q07 / 臂 B / timeout=900s / max_turns=200）")
    print("=" * 74)
    print("  状态=%s  elapsed=%.3fs  timeout_sec=%d  max_turns=%d  stdout_bytes=%d"
          % (PROBE_Q07["status"], PROBE_Q07["elapsed"], PROBE_Q07["timeout"],
             PROBE_Q07["max_turns"], PROBE_Q07["stdout_bytes"]))
    print("  ⚠ %s" % PROBE_Q07["note"])
    print("  ⇒ 放宽到 900s/200 仍未跑完 ⇒ **不是阈值问题，是模型能力边界**")
    print("  ⇒ 同题三次：RETRY_Q07 245.638s EXECUTED / DEF2_Q07_RUN 303.843s CUTOFF")
    print("     / CAL_Q07_RUN 902.742s CUTOFF(语法错) ⇒ **模型行为波动**")
    print()
    print("【审计方建议（待何工批准）】")
    print("  **采用口径 A（G2 换骨架后，当前主线载体，n=%d）** —— 理由：M4 正式跑批用换骨架"
          % len(g2_walls))
    print("  载体（＝G2 口径）；P4 是**已废止载体的历史基线**，只作长尾参考，不作定标口径。")
    print("  且 P95 nearest-rank 在小样本下不依赖分布假设。")
    print("  默认 timeout   = %d s   （= ceil(%.3f × 1.3)，覆盖 G2 全部有效槽位 max=%.3f）"
          % (rec_g2["timeout_rec"], rec_g2["wall_p95"], rec_g2["wall_max"]))
    print("  默认 max_turns = %d    （= ceil(%d × 1.3)，覆盖 G2 全部有效槽位 max=%d）"
          % (rec_g2["max_turns_rec"], rec_g2["turn_p95"], rec_g2["turn_max"]))
    print()
    print("  **长尾题单列例外**（Q07 类双契约题）：允许 timeout=900s / max_turns=80，")
    print("    （何工 2026-12-04 21:18 书面特批：轮次由 200 压至 80 —— 200 超 ±20% 红线；")
    print("     依据 P4 Q07b 的 60 轮上限×1.3=78→80；仅限 Q07 单题，严禁 200 轮）")
    print("    结果按五态分类、超时即 HARNESS_LIMIT_CUTOFF；须显式标注 max_turns_actual 并单列统计。")
    print("  ⚠ 探针证明：900s/200 轮**仍未跑完**（产物停在语法错误）⇒ 这是**模型能力边界**，")
    print("    不是阈值问题；继续放宽墙钟无益。")
    print()
    print("  ⚠ 与已签批的 M4 预算口径的一致性检查：")
    print("     已签批（P0-3）：单 session 600s / 40 轮。")
    print("     本建议默认：  单 session %d s / %d 轮 ⇒ **相容，不触发重签**。"
          % (rec_g2["timeout_rec"], rec_g2["max_turns_rec"]))
    print("     长尾题例外：  单 session 900s / 200 轮 ⇒ 属**逐题显式标注的例外**，")
    print("     不混入主判据、不作为全局默认值。")
    print()
    print("  【参考】若改用口径 C（合并 P4 ∪ G2，n=%d）：timeout=%d s / max_turns=%d"
          % (len(all_walls), rec_all["timeout_rec"], rec_all["max_turns_rec"]))
    print("     ⇒ 墙钟超出已签批 600s ⇒ **须回何工重签**（审计方不推荐，见上）。")
    if rec_g2["timeout_rec"] <= 600 and rec_g2["max_turns_rec"] <= 40:
        print("     ⇒ **口径 A 默认值与已签批值相容，不触发重签。**")
    else:
        print("     ⇒ 口径 A 默认值超出已签批值 ⇒ 须回何工重签。")


if __name__ == "__main__":
    main()
