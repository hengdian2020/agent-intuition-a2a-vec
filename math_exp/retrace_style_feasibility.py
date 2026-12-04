#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""RETRACE 式三层抽象可行性实测（审计方，2026-12-04 20:58）

目的：验证本项目现有资产能否支撑「终点补丁倒推 → 三层抽象 → 可注入经验条目」，
      参照 RETRACE (arXiv 2610.04658) 的 L1/L2/L3 三层结构。

不修改任何项目资产，纯只读可行性验证。
"""
import json
import os
import re
import subprocess
import sys

ROOT = "/Users/apple/Desktop/Agent直觉培养"
P4 = os.path.join(ROOT, "G2_ROUND2_20261204", "run")
R3 = os.path.join(ROOT, "RE_SKELETON_20261204", "R3")


def list_runs():
    out = []
    for d in sorted(os.listdir(P4)):
        p = os.path.join(P4, d)
        if os.path.isdir(p) and os.path.isfile(os.path.join(p, "git_diff.patch")):
            out.append((d, p))
    return out


def diff_summary(run_dir):
    """L1 候选：终点补丁倒推 —— 从最终 diff 抽「改了哪个文件/函数/常量」。"""
    dp = os.path.join(run_dir, "git_diff.patch")
    raw = open(dp, encoding="utf-8", errors="replace").read()
    files = re.findall(r"^\+\+\+ b/(.+)$", raw, re.M)
    added = re.findall(r"^\+(?!\+\+)(.*)$", raw, re.M)
    removed = re.findall(r"^-(?!--)(.*)$", raw, re.M)
    # 抽取被引入的标识符（大写常量 / 错误码 / 算术表达式）
    consts = sorted(set(re.findall(r"\b([A-Z][A-Z0-9_]{3,})\b", "\n".join(added))))
    errcodes = sorted(set(re.findall(r"\b([A-Za-z]+_[0-9]{4})\b", "\n".join(added))))
    arith = sorted(set(re.findall(r"([0-9a-z_]+)\s*=\s*([0-9a-z_]+)\s*\*\s*([0-9a-z_]+)\s*\+\s*([0-9a-z_]+)",
                                   "\n".join(added))))
    return {"files": files, "added_lines": len(added), "removed_lines": len(removed),
            "consts": consts, "errcodes": errcodes, "arith": arith}


def trajectory_stats(run_dir):
    """开发视图：提交序列 / 工具轨迹长度 / 轮次。"""
    sj = os.path.join(run_dir, "stdout.json")
    info = {"stdout_bytes": 0, "events": 0, "tool_calls": [], "num_turns": None,
            "ran_tests": False, "result_text": ""}
    if not os.path.isfile(sj):
        return info
    raw = open(sj, encoding="utf-8", errors="replace").read()
    info["stdout_bytes"] = len(raw.encode("utf-8", "replace"))
    try:
        data = json.loads(raw)
    except Exception:
        # 可能是 JSONL
        data = []
        for line in raw.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                data.append(json.loads(line))
            except Exception:
                pass
    if not isinstance(data, list):
        return info
    info["events"] = len(data)
    for e in data:
        if not isinstance(e, dict):
            continue
        t = e.get("type")
        if t == "assistant":
            for x in (e.get("message") or {}).get("content") or []:
                if isinstance(x, dict) and x.get("type") == "tool_use":
                    info["tool_calls"].append(x.get("name"))
                if isinstance(x, dict) and x.get("type") == "text":
                    info["result_text"] = x["text"]
        if t == "result":
            info["num_turns"] = e.get("num_turns")
            info["ran_tests"] = bool(e.get("num_turns"))
    return info


def l2_abstract(diff):
    """L2 候选：上下文模式 —— 把具体标识符脱成「操作语义」。"""
    ops = []
    blob = " ".join(diff["errcodes"])
    if "raise" in blob.lower() or diff["errcodes"]:
        ops.append("错误码精确化：抛专有错误码而非通用字符串")
    if diff["arith"]:
        ops.append("算术关系显式化：%s" % diff["arith"][0][0])
    if any("if" in l for l in []):
        pass
    return ops


def l3_generalize(diff):
    """L3 候选：可迁移模式 —— 去掉专有名词后的形状。"""
    pats = []
    if diff["errcodes"]:
        pats.append("「用专有错误码替代通用消息，并在特定条件下抛该码」")
    if diff["arith"]:
        pats.append("「写入字段的数值须满足某一显式算术关系」")
    if diff["consts"]:
        pats.append("「判定阈值以命名常量表达，不写魔法数」")
    if not pats:
        pats.append("（未抽取到可泛化形状）")
    return pats


def main():
    runs = list_runs()
    print("=" * 78)
    print("RETRACE 式三层抽象 · 本项目资产可行性实测")
    print("=" * 78)
    print("数据源：%s" % P4.replace(ROOT + "/", ""))
    print("可用轨迹（带终点补丁）：%d 个\n" % len(runs))

    rows = []
    for name, d in runs:
        diff = diff_summary(d)
        traj = trajectory_stats(d)
        rows.append((name, diff, traj))

    print("【逐轨迹 L1/L2/L3 抽取抽样（前 6 条）】")
    for name, diff, traj in rows[:6]:
        print("\n  ── %s ──" % name)
        print("    L1 终点补丁：改 %d 文件，+%d/-%d 行"
              % (len(diff["files"]), diff["added_lines"], diff["removed_lines"]))
        if diff["files"]:
            print("       文件：%s" % ", ".join(os.path.basename(f) for f in diff["files"][:3]))
        if diff["errcodes"]:
            print("       专有错误码：%s" % ", ".join(diff["errcodes"][:4]))
        if diff["consts"]:
            print("       引入常量：%s" % ", ".join(diff["consts"][:4]))
        if diff["arith"]:
            print("       算术关系：%s" % diff["arith"][0][0])
        print("    L2 上下文模式：%s" % ("；".join(l2_abstract(diff)) or "（未抽到）"))
        print("    L3 可迁移模式：%s" % "；".join(l3_generalize(diff)))
        print("    开发视图：工具 %d 次（%s）· stdout %d 字节"
              % (len(traj["tool_calls"]),
                 "→".join(traj["tool_calls"][:5]) or "无", traj["stdout_bytes"]))

    # 汇总统计
    print("\n" + "=" * 78)
    print("【可行性汇总】")
    print("=" * 78)
    with_err = sum(1 for _, df, _ in rows if df["errcodes"])
    with_arith = sum(1 for _, df, _ in rows if df["arith"])
    with_const = sum(1 for _, df, _ in rows if df["consts"])
    multi_file = sum(1 for _, df, _ in rows if len(df["files"]) > 1)
    with_traj = sum(1 for _, _, tj in rows if tj["stdout_bytes"] > 0)
    print("  轨迹总数：%d" % len(rows))
    print("  含专有错误码（可抽 L3「专有错误码模式」）：%d" % with_err)
    print("  含显式算术关系（可抽 L3「算术关系模式」）：%d" % with_arith)
    print("  含命名常量（可抽 L3「阈值常量模式」）：%d" % with_const)
    print("  跨文件修改（多症状耦合样本）：%d" % multi_file)
    print("  有完整 stdout 轨迹（开发视图可重建）：%d" % with_traj)
    print()
    print("  ⇒ L1（终点补丁倒推）**完全可行**：%d/%d 轨迹有终点补丁可倒推" % (len(rows), len(rows)))
    print("  ⇒ L2/L3（模式抽象）**可行**：%d/%d 轨迹可抽出至少一条可泛化形状"
          % (sum(1 for _, df, _ in rows if l3_generalize(df)[0] != "（未抽取到可泛化形状）"), len(rows)))
    print("  ⇒ 开发视图（正推）**部分可行**：%d/%d 轨迹有 stdout 工具轨迹可重建"
          % (with_traj, len(rows)))


if __name__ == "__main__":
    main()
