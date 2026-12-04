#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""新载体（换骨架）轨迹的 RETRACE 式三层抽象可行性对照（审计方，2026-12-04 21:05）

与 retrace_style_feasibility.py 配套：
  那份脚本处理 **旧载体**（P4，svc_edge/svc_batch，通用 ValueError ⇒ 抽不出专有模式）；
  本脚本处理 **新载体**（换骨架后 RC-01/02/03，专有错误码 + 各异化算术）。

只读，不修改任何项目资产。
"""
import os
import re

BASE = "/private/tmp"
R3 = "/Users/apple/Desktop/Agent直觉培养/RE_SKELETON_20261204/R3"

ERRCODE = re.compile(r"\b([A-Za-z]+_[0-9]{4})\b")
ARITH = re.compile(r"\b([a-z_]+)\s*=\s*([0-9]+)\s*\*\s*([a-z_]+)\s*\+\s*([0-9]+)")
CONST = re.compile(r"\b([A-Z][A-Z0-9_]{3,})\s*=")


def collect():
    out = []
    if not os.path.isdir(BASE):
        return out
    for g in sorted(os.listdir(BASE)):
        if not g.startswith("g2r3"):
            continue
        gp = os.path.join(BASE, g)
        if not os.path.isdir(gp):
            continue
        for d in sorted(os.listdir(gp)):
            sub = os.path.join(gp, d)
            ap = os.path.join(sub, "app.py")
            if os.path.isdir(sub) and os.path.isfile(ap):
                out.append(("%s/%s" % (g, d), ap))
    return out


def main():
    runs = collect()
    print("=" * 78)
    print("【对照】换骨架后新载体轨迹 · RETRACE 式三层抽象可行性")
    print("=" * 78)
    print("工作区数：%d\n" % len(runs))

    hit_err = hit_arith = hit_const = 0
    rows = []
    for name, ap in runs:
        src = open(ap, encoding="utf-8", errors="replace").read()
        errs = sorted(set(ERRCODE.findall(src)))
        ariths = sorted(set(ARITH.findall(src)))
        consts = sorted(set(CONST.findall(src)))
        if errs:
            hit_err += 1
        if ariths:
            hit_arith += 1
        if consts:
            hit_const += 1
        rows.append((name, errs, ariths, consts))

    for name, errs, ariths, consts in rows:
        if not errs and not ariths:
            continue
        print("  ── %s ──" % name)
        if errs:
            print("     L1 专有错误码（%d 个）：%s" % (len(errs), ", ".join(errs[:6])))
        if ariths:
            print("     L1 算术关系：%s = %s * %s + %s" % ariths[0])
        if consts:
            print("     L1 命名常量：%s" % ", ".join(consts[:5]))
        pats = []
        if errs:
            pats.append("「用专有错误码替代通用消息，并在特定条件下抛该码」")
        if ariths:
            pats.append("「写入字段的数值须满足某一显式算术关系」")
        if consts:
            pats.append("「判定阈值以命名常量表达，不写魔法数」")
        print("     L3 可迁移形状：%s" % "；".join(pats))
        print()

    print("=" * 78)
    print("【对照结论】")
    print("=" * 78)
    print("  含专有错误码的新载体工作区：%d / %d" % (hit_err, len(runs)))
    print("  含显式算术关系：             %d / %d" % (hit_arith, len(runs)))
    print("  含命名常量：                 %d / %d" % (hit_const, len(runs)))
    print()
    print("  ⇒ 旧载体（P4，svc_edge/svc_batch）：**0 / 17** 含专有模式")
    print("  ⇒ 新载体（换骨架，RC-01/02/03）：**%d / %d** 含专有错误码" % (hit_err, len(runs)))
    print()
    print("  ⇒ **RETRACE 式三层抽象的可行域是新载体，不是旧载体。**")
    print("  ⇒ 项目当前缺的不是方法论，而是【把新载体的成功轨迹沉淀为可注入经验条目】这一步")
    print("    （对应计划书 T3-8 `pattern_lib/` 的构造；目前 `pattern_lib/` 尚未创建）。")


if __name__ == "__main__":
    main()
