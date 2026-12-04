#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T3-1 全轮墙钟硬停值复算（何工 2026-12-04 21:28 指令：按「含冷却」口径补算并报确认）。

口径来源（全部为已签批值，脚本不引入任何新数字）：
  · 格数         = dev 8 题 × 4 臂 × k=1 = 32 格        （计划书 §5 S3 T3-7）
  · 排程粒度     = 按格拆分（一格一跑）                   （§三之二，HE 2026-12-04 21:28 签批）
  · 格间冷却     = 300s                                   （§三之二）
  · 429 退避     = 冷却 600s 后重试，≤3 次               （§三之二）
  · 网络类失败   = 冷却后重试，≤2 次                      （§三之二）
  · 单 session   = 600s；Q07 特批档 900s                  （§三之四 19:2x 重签 + 21:18 特批）
  · SCNet Agent 与 SCNet-Max 严格互斥                    （§三之二）

三档口径（本脚本只做算术，不做裁决）：
  A 名义上界   = 32 × (会话上限 + 格间冷却)                —— 最坏情况全格撞满上限
  B 实测折算   = 32 × (实测会话均值 + 格间冷却)            —— 以换骨架实测为基线
  C 敏感性     = 在 A/B 之上叠加 429 与网络重试的等待耗时

注意：格间冷却按「31 次间隔」计（最后一格后不再冷却）；若按 32 格各带一次冷却，
      另在脚本中给出对照值（+300s），避免口径混淆。

复算者：WorkBuddy（审计方）　｜　数据源：RE_SKELETON_20261204/R3/evidence/run/*/run_manifest.json
"""
import glob
import json
import math
import os
import statistics

R3 = "/Users/apple/Desktop/Agent直觉培养/RE_SKELETON_20261204/R3"

# ---- 已签批参数 ----------------------------------------------------------
N_SLOTS = 32          # dev 8 题 × 4 臂 × k=1
COOLDOWN = 300        # 格间冷却（HE 签批）
COOLDOWN_429 = 600    # 429 退避冷却
MAX_RETRY_429 = 3     # 429 重试上限
MAX_RETRY_NET = 2     # 网络类失败重试上限
SESSION_CAP = 600     # 单 session 墙钟上限（§三之四）
Q07_CAP = 900         # Q07 特批档（21:18）
NET_COOLDOWN = 300    # 网络类失败冷却：沿用格间冷却值（脚本假设，可由 HE 指定）
N_Q07_SLOTS = 4       # Q07 × 4 臂 = 4 格走特批档


def hr(title):
    print("\n" + "=" * 78)
    print(title)
    print("=" * 78)


def read_g2_slots():
    """读换骨架 G2 实测槽位（口径 A 真实载体）。"""
    slots = []
    for p in sorted(glob.glob(os.path.join(R3, "evidence", "run", "*", "run_manifest.json"))):
        try:
            with open(p, encoding="utf-8") as f:
                m = json.load(f)
        except Exception:
            continue
        if m.get("mode") != "execute":
            continue
        # 只取 EXECUTED（装置限制槽位不参与均值口径）
        if m.get("slot_status") and m["slot_status"] != "EXECUTED":
            continue
        if not m.get("ran_tests"):
            continue
        slots.append({
            "case": os.path.basename(os.path.dirname(p)),
            "elapsed": float(m.get("elapsed_sec") or 0),
            "turns": m.get("num_turns"),
        })
    return slots


def main():
    hr("【0】参数锁定表（全部为已签批值，脚本不新增数字）")
    print(f"  格数 N              = {N_SLOTS}（dev 8 题 × 4 臂 × k=1）")
    print(f"  格间冷却            = {COOLDOWN}s")
    print(f"  429 退避冷却        = {COOLDOWN_429}s，重试 ≤{MAX_RETRY_429} 次")
    print(f"  网络类失败重试      = ≤{MAX_RETRY_NET} 次，冷却 {NET_COOLDOWN}s（假设）")
    print(f"  单 session 上限     = {SESSION_CAP}s；Q07 特批档 {Q07_CAP}s（{N_Q07_SLOTS} 格）")
    print(f"  互斥                = SCNet Agent 作业期间不得并行跑 SCNet-Max 批量作业")

    slots = read_g2_slots()
    hr("【1】实测基线（换骨架 G2 槽位，审计方本机读 manifest）")
    if not slots:
        print("  ⚠ 未读到槽位，后续 B 档以 P4 基线兜底")
        g2 = []
    else:
        for s in slots:
            print(f"   {s['case']:<14} elapsed={s['elapsed']:8.3f}s  turns={s['turns']}")
        g2 = [s["elapsed"] for s in slots]
        print(f"\n  n={len(g2)}  min={min(g2):.3f}  中位={statistics.median(g2):.3f}  "
              f"均值={statistics.mean(g2):.3f}  max={max(g2):.3f}")

    # P4 基线（换载体前，最长尾的一轮），誊录自 G2_ROUND2_20261204/TOKEN_AND_WALL.md §(e)
    P4 = [392.483, 187.239, 328.607, 128.606, 161.870, 151.437, 688.248, 131.849]
    p4_mean = statistics.mean(P4)
    p4_max = max(P4)
    g2_mean = statistics.mean(g2) if g2 else p4_mean
    g2_max = max(g2) if g2 else p4_max

    hr("【2】口径 A：名义上界（全格撞满上限，纯算术上界）")
    sess_cap_total = (N_SLOTS - N_Q07_SLOTS) * SESSION_CAP + N_Q07_SLOTS * Q07_CAP
    cd_31 = (N_SLOTS - 1) * COOLDOWN
    cd_32 = N_SLOTS * COOLDOWN
    a31 = sess_cap_total + cd_31
    a32 = sess_cap_total + cd_32
    print(f"  会话上限合计 = {N_SLOTS - N_Q07_SLOTS}×{SESSION_CAP} + {N_Q07_SLOTS}×{Q07_CAP} "
          f"= {sess_cap_total:,}s")
    print(f"  格间冷却(31 间隔口径) = 31 × {COOLDOWN} = {cd_31:,}s")
    print(f"  ⇒ 口径 A（31 间隔）= {a31:,}s = {a31/3600:.2f}h")
    print(f"  ⇒ 口径 A（32 格各带冷却，对照）= {a32:,}s = {a32/3600:.2f}h")

    hr("【3】口径 B：实测折算（会话用实测均值，冷却仍按签批 300s）")
    for name, mean in (("G2 换骨架实测均值", g2_mean), ("P4 最长尾实测均值", p4_mean)):
        b31 = N_SLOTS * mean + cd_31
        b32 = N_SLOTS * mean + cd_32
        print(f"  {name} = {mean:.3f}s")
        print(f"    ⇒ B(31 间隔) = 32×{mean:.3f} + {cd_31:,} = {b31:,.0f}s = {b31/3600:.2f}h")
        print(f"    ⇒ B(32 冷却) = {b32:,.0f}s = {b32/3600:.2f}h")

    hr("【4】口径 C：敏感性（叠加 429 与网络重试的等待耗时）")
    print("  C-1 单格最坏等待（撞满 3 次 429 + 2 次网络失败）")
    c1 = MAX_RETRY_429 * COOLDOWN_429 + MAX_RETRY_NET * NET_COOLDOWN
    print(f"      = {MAX_RETRY_429}×{COOLDOWN_429} + {MAX_RETRY_NET}×{NET_COOLDOWN} = {c1:,}s/格")
    print("  C-2 全轮若每格都撞满（极端悲观，不现实）")
    print(f"      = 口径A(31间隔) {a31:,} + 32×{c1:,} = {a31 + N_SLOTS*c1:,}s "
          f"= {(a31 + N_SLOTS*c1)/3600:.1f}h")
    print("  C-3 现实情形：仅 25% 格遭遇 429（EPG 扩样实测 429 率极低）")
    c3 = a31 + int(N_SLOTS * 0.25) * c1
    print(f"      = {a31:,} + 8×{c1:,} = {c3:,}s = {c3/3600:.2f}h")
    print("  C-4 现实情形：仅 10% 格遭遇 429")
    c4 = a31 + int(N_SLOTS * 0.10) * c1
    print(f"      = {a31:,} + 3×{c1:,} = {c4:,}s = {c4/3600:.2f}h")

    hr("【5】候选硬停值与建议（含余量口径）")
    # 建议值：以口径 A（纯算术上界，覆盖全部 32 格撞满）为基准，加余量；
    # 限流等待按「单列」处理（计划书 §7.3 遗留条：须 HE 单独批准，未批准前并入）
    cands = [
        ("保守上界（A + 全格 25% 遭遇 429）", c3),
        ("推荐：A + 10% 遭遇 429", c4),
        ("纯名义上界 A（31 间隔）", a31),
        ("实测折算 B（G2 均值）", N_SLOTS * g2_mean + cd_31),
        ("实测折算 B（P4 均值，最长尾）", N_SLOTS * p4_mean + cd_31),
    ]
    for name, v in cands:
        print(f"  {name:<36} = {v:>9,.0f}s = {v/3600:>6.2f}h = {v/60:>7.1f}min")
    print("\n  对照计划书 §7.3 旧建议值 24,000s（6.67h）——该值基于已作废的"
          "「300s/450s 会话」口径")
    print(f"    与新口径 A(31间隔) {a31:,}s 相比：{a31 - 24000:+,}s "
          f"({(a31/24000 - 1)*100:+.1f}%) ⇒ 旧值在新口径下**不足**，需重签")

    hr("【6】结论（供何工确认）")
    print(f"  · 口径 A 名义上界（31 间隔，31 格×600s + 4 格×900s + 31×300s）= {a31:,}s"
          f" = {a31/3600:.2f}h")
    print(f"  · 含 10% 格限流等待 = {c4:,}s = {c4/3600:.2f}h")
    print(f"  · 含 25% 格限流等待 = {c3:,}s = {c3/3600:.2f}h")
    print(f"  · 实测折算（换骨架 G2 均值）= {N_SLOTS*g2_mean + cd_31:,.0f}s"
          f" = {(N_SLOTS*g2_mean + cd_31)/3600:.2f}h")
    print("\n  ⚠ 本脚本只做算术，不自行拍板；最终硬停值须何工签批后方可写入 T3-1 落盘件。")
    print("  ⚠ 旧值 24,000s 不可沿用（基于已作废的 300s/450s 会话口径）。")


if __name__ == "__main__":
    main()
