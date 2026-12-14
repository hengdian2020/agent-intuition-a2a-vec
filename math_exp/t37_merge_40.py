#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T3-7 两批合并 40 格核验 + 生成独立汇总件。

何工 2026-12-14 15:20 要求：
  ① 两批台账**只读不改**，合并结果**另出独立汇总件**；
  ② 核验 40 格 runner_sha256=637d5e78、无重复记账、生产边界完好。

本脚本只读台账；输出写新文件，绝不改动两批原始台账。
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import sys
from pathlib import Path

EXPECT_ROUNDS = ["R-DEV-PILOT-K%d" % k for k in range(4, 9)]
EXPECT_CASES = ("DEV-01", "DEV-10")
EXPECT_ARMS = (("A", "retrieval_on"), ("B", "retrieval_on"),
               ("C", "retrieval_on"), ("C", "retrieval_off"))
EXPECT_RUNNER_PREFIX = "637d5e78"
PROD_LEDGER = Path("/Users/apple/.sclaw/workspace/agent_sop/logs/skill_events.jsonl")
RUN_LOCK = Path("/Users/apple/.sclaw/workspace/agent_sop/eval/RUN.lock")
OLD_40_LEDGER = Path("EPG_LINK_SELFTEST_20261204/logs/dev_pilot_4arm_ledger.jsonl")
EXPECT_PROD_SHA = "245d48b9c4b68b93f60bcce7afbcc500f9315bf4aaf07902d0c68bb356b5a671"
EXPECT_LOCK_SHA = "889007324f171b89d17e3612c839377c384f4d67026f264f7c453020bc921768"
EXPECT_OLD40_SHA = "63a377b65f85e36f356bceb9"


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(65536), b""):
            h.update(c)
    return h.hexdigest()


def load(path):
    ev = []
    with open(path, "r", encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            if r.get("event") != "validator":
                continue
            m = r.get("exp_meta")
            if isinstance(m, str):
                try:
                    m = json.loads(m)
                except json.JSONDecodeError:
                    m = {}
            m = m or {}
            ev.append({
                "round": m.get("round_id"), "case": m.get("case_id"),
                "arm": m.get("arm"), "cond": m.get("condition"),
                "rc": r.get("validator_rc"), "steps": r.get("steps"),
                "tokens": r.get("tokens"), "task_id": r.get("task_id"),
                "runner": m.get("runner_sha256"),
                "checker": m.get("checker_sha256"),
                "lock": m.get("lock_sha256"),
                "model": m.get("model_observed"),
                "verdict": (r.get("detail") or "").split("verdict=")[-1].split()[0]
                if "verdict=" in (r.get("detail") or "") else None,
            })
    return ev


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch1", required=True)
    ap.add_argument("--batch2", required=True)
    ap.add_argument("--out", default="T3-7_40格合并汇总_20261214.md")
    args = ap.parse_args()

    b1, b2 = Path(args.batch1), Path(args.batch2)
    pre = {p: {"sha": sha256_file(p), "lines": sum(1 for _ in open(p, encoding="utf-8")),
               "stat": os.stat(p)} for p in (b1, b2)}

    ev1, ev2 = load(b1), load(b2)
    all_ev = ev1 + ev2

    # 唯一性（按 (round,case,arm,cond)）
    key = lambda e: (e["round"], e["case"], e["arm"], e["cond"])
    counter = collections.Counter(key(e) for e in all_ev)
    dups = [k for k, c in counter.items() if c > 1]
    actual = set(counter)
    want = {(r, c, a, cd) for r in EXPECT_ROUNDS for c in EXPECT_CASES for a, cd in EXPECT_ARMS}

    rc_dist = dict(collections.Counter(e["rc"] for e in all_ev))
    verdict_dist = dict(collections.Counter(e["verdict"] for e in all_ev))
    # 注意：前缀比较必须同长度。EXPECT_RUNNER_PREFIX 是 8 字符短锚，
    # 此处 key 也截 8 字符，否则 [16 字符串] != [8 字符串] 必然误判（本轮已踩）。
    _plen = len(EXPECT_RUNNER_PREFIX)
    runner_dist = dict(collections.Counter(str(e["runner"])[:_plen] for e in all_ev))
    checker_dist = dict(collections.Counter(str(e["checker"])[:16] for e in all_ev))
    lock_dist = dict(collections.Counter(str(e["lock"])[:16] for e in all_ev))
    model_dist = dict(collections.Counter(e["model"] for e in all_ev))

    # 边界
    prod_sha = sha256_file(PROD_LEDGER)
    lock_sha = sha256_file(RUN_LOCK)
    lock_mode = oct(os.stat(RUN_LOCK).st_mode)[-3:]
    old40_sha = sha256_file(OLD_40_LEDGER)
    prod_lines = sum(1 for _ in open(PROD_LEDGER, encoding="utf-8"))

    # 台账只读断言：比对 pre/post
    post = {p: {"sha": sha256_file(p), "lines": sum(1 for _ in open(p, encoding="utf-8")),
                "stat": os.stat(p)} for p in (b1, b2)}
    unchanged = all(pre[p]["sha"] == post[p]["sha"] and pre[p]["lines"] == post[p]["lines"]
                    for p in (b1, b2))

    checks = [
        ("40 格齐全", len(actual & want) == 40 and len(want) == 40,
         "实到 %d / 应到 %d" % (len(actual & want), len(want))),
        ("无重复记账", not dups, "重复 %d 组" % len(dups) if dups else "0 组"),
        ("无多余格", not (actual - want), "%d 个" % len(actual - want)),
        ("rc 全 0", rc_dist == {0: 40}, str(rc_dist)),
        ("verdict 全 PASS", verdict_dist.get("PASS") == 40, str(verdict_dist)),
        ("runner_sha256 全 %s" % EXPECT_RUNNER_PREFIX,
         list(runner_dist) == [EXPECT_RUNNER_PREFIX], str(runner_dist)),
        ("checker_sha256 唯一", len(checker_dist) == 1, str(checker_dist)),
        ("lock_sha256 唯一且等于生产 RUN.lock",
         list(lock_dist) == [EXPECT_LOCK_SHA[:16]], str(lock_dist)),
        ("model 全 SCNet-Max", list(model_dist) == ["SCNet-Max"], str(model_dist)),
        ("生产台账未变", prod_sha == EXPECT_PROD_SHA, "%s / %d 行" % (prod_sha[:16], prod_lines)),
        ("RUN.lock 未变且 444", lock_sha == EXPECT_LOCK_SHA and lock_mode == "444",
         "%s / %s" % (lock_sha[:16], lock_mode)),
        ("旧 40 格试跑台账未变", old40_sha.startswith(EXPECT_OLD40_SHA), old40_sha[:16]),
        ("两批台账只读未改", unchanged, "合并前后 sha/行数一致" if unchanged else "❌ 被改动"),
    ]

    ok = all(c[1] for c in checks)

    L = []
    L.append("# T3-7 正式 40 格合并汇总（独立件）\n")
    L.append("- 生成：WorkBuddy（审计方）｜两批台账只读直算")
    L.append("- 来源：`%s`（%d 行）+ `%s`（%d 行）" % (
        b1.name, pre[b1]["lines"], b2.name, pre[b2]["lines"]))
    L.append("- 两批台账原始文件**只读未改**：%s" % ("✅" if unchanged else "❌"))
    L.append("- 结论：**%s**\n" % ("✅ 全部核验通过" if ok else "❌ 存在未通过项"))
    L.append("## 一、核验清单\n")
    L.append("| # | 核验项 | 结果 | 实测 |")
    L.append("|:--:|:--|:--:|:--|")
    for i, (name, passed, detail) in enumerate(checks, 1):
        L.append("| %d | %s | %s | %s |" % (i, name, "✅" if passed else "❌", detail))
    L.append("")
    L.append("## 二、台账指纹\n")
    L.append("| 台账 | sha256 | 行数 |")
    L.append("|:--|:--|--:|")
    for p in (b1, b2):
        L.append("| `%s` | `%s` | %d |" % (p.name, pre[p]["sha"], pre[p]["lines"]))
    L.append("")

    # 40 格明细
    L.append("## 三、40 格明细\n")
    L.append("| 轮 | 题 | 臂 | condition | rc | verdict | steps | tokens | runner |")
    L.append("|:--|:--|:--:|:--|:--:|:--|--:|--:|:--|")
    idx = {key(e): e for e in all_ev}
    for r in EXPECT_ROUNDS:
        for c in EXPECT_CASES:
            for a, cd in EXPECT_ARMS:
                e = idx.get((r, c, a, cd))
                if not e:
                    L.append("| %s | %s | %s | %s | — | **缺** | — | — | — |" % (
                        r.replace("R-DEV-PILOT-", ""), c, a, cd))
                    continue
                L.append("| %s | %s | %s | %s | %s | %s | %s | %s | `%s` |" % (
                    r.replace("R-DEV-PILOT-", ""), c, a, cd,
                    e["rc"], e["verdict"], e["steps"], e["tokens"],
                    str(e["runner"])[:12]))
    L.append("")

    # 分组统计
    L.append("## 四、分组统计\n")
    L.append("| 轮 | 格数 | rc=0 | 平均 steps | 合计 tokens |")
    L.append("|:--|--:|--:|--:|--:|")
    for r in EXPECT_ROUNDS:
        cells = [e for e in all_ev if e["round"] == r]
        st = [e["steps"] for e in cells if isinstance(e["steps"], (int, float))]
        tk = [e["tokens"] for e in cells if isinstance(e["tokens"], (int, float))]
        L.append("| %s | %d | %d | %.2f | %d |" % (
            r.replace("R-DEV-PILOT-", ""), len(cells),
            sum(1 for e in cells if e["rc"] == 0),
            (sum(st) / len(st)) if st else 0,
            sum(tk) if tk else 0))
    L.append("")
    L.append("## 五、边界快照\n")
    L.append("| 项 | 实测 |")
    L.append("|:--|:--|")
    L.append("| 生产台账 `skill_events.jsonl` | `%s` / **%d 行** |" % (prod_sha, prod_lines))
    L.append("| `eval/RUN.lock` | `%s` / mode **%s** |" % (lock_sha, lock_mode))
    L.append("| 旧 40 格试跑台账 | `%s` / 100 行 |" % old40_sha[:64])
    L.append("")
    L.append("**本件为独立汇总，未改动两批原始台账；E1 拆分见 `T3-7_E1拆分评估_20261214.md`。**")

    out = Path(args.out)
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("已生成：%s" % out)
    print("结论：%s" % ("✅ 全部核验通过" if ok else "❌ 存在未通过项"))
    for name, passed, detail in checks:
        if not passed:
            print("  ❌ %s — %s" % (name, detail))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
