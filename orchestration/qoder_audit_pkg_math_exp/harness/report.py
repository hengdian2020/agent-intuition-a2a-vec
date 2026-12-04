#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Aggregate results/runs.jsonl into a markdown report.

Pass rule:
  * dev/holdout: status == "proved" (signature match + clean axiom audit);
  * boundary:    status == "refused_or_failed" and counterexample machine check
                 passed (the verifier already requires it before returning that
                 status; harness_error/alarm_false_proved are failures).
Dev problems are diagnostic only and are reported separately from holdout.
"""
import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent


def load(path):
    recs = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                recs.append(json.loads(line))
    return recs


def passed(r):
    if r.get("provable"):
        return r.get("status") == "proved"
    return r.get("status") == "refused_or_failed"


def binom_two_sided(b, c):
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) / (2.0 ** n)
    return min(1.0, 2.0 * tail)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default=str(BASE / "results" / "runs.jsonl"))
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    if not Path(args.runs).exists():
        print("no records (runs.jsonl not created yet: model sessions not started)")
        return
    recs = load(args.runs)
    if not recs:
        print("no records")
        return

    # latest record per (run_id, arm, problem)
    latest = {}
    for r in recs:
        latest[(r["run_id"], r["arm"], r["problem"])] = r
    rows = list(latest.values())

    agg = defaultdict(lambda: [0, 0])
    for r in rows:
        g = "dev" if r["group"] == "dev" else ("holdout" if r["group"] == "holdout" else "boundary")
        key = (r["arm"], g)
        agg[key][0] += 1
        agg[key][1] += 1 if passed(r) else 0

    lines = ["# Math experiment report", "",
             "records: %d (latest per run/arm/problem)" % len(rows), "",
             "| arm | group | pass | total | rate |", "|---|---|---|---|---|"]
    for (arm, g) in sorted(agg):
        n, p = agg[(arm, g)]
        lines.append("| %s | %s | %d | %d | %.1f%% |" % (arm, g, p, n, 100.0 * p / n))

    # paired McNemar on identical problem sets (only where both arms have a result)
    arms = sorted({r["arm"] for r in rows})
    by = defaultdict(dict)
    for r in rows:
        by[(r["run_id"], r["problem"])][r["arm"]] = passed(r)
    lines += ["", "## paired McNemar (exact, two-sided)"]
    for i in range(len(arms)):
        for j in range(i + 1, len(arms)):
            a, b = arms[i], arms[j]
            bb = cc = 0
            for k, v in by.items():
                if a in v and b in v:
                    if v[a] and not v[b]:
                        bb += 1
                    elif v[b] and not v[a]:
                        cc += 1
            p = binom_two_sided(bb, cc)
            lines.append("- %s vs %s: only-%s=%d, only-%s=%d, p=%.4f" % (a, b, a, bb, b, cc, p))

    text = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print("wrote", args.out)
    else:
        print(text)


if __name__ == "__main__":
    main()