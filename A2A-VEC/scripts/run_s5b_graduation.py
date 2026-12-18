#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S5-B golden_s5b 80 槽毕业 harness（基于 run_s5_spacebunny 加固底座）。"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path("/Users/apple/Desktop/Agent直觉培养")
AGENT_SOP = Path("/Users/apple/.sclaw/workspace/agent_sop")
VALIDATORS = AGENT_SOP / "eval" / "validators"
sys.path.insert(0, str(PROJECT_ROOT / "A2A-VEC" / "scripts"))
import run_s5_spacebunny as s5

s5.DEFAULT_POOL = AGENT_SOP / "eval" / "golden_s5b.md"
s5.DEFAULT_FIXTURES = AGENT_SOP / "eval" / "s5b_fixtures"
s5.DEFAULT_S5_ROOT = AGENT_SOP / "eval" / "runs" / "S5B-20261217-spacebunny"
s5.DEFAULT_SKILLS = PROJECT_ROOT / "A2A-VEC" / "skills_s5"
s5.ROUND_ID = "R-20261217-S5B-spacebunny"
s5.MODEL = "space-bunny"


def load_entries(pool: Path):
    rows = s5.parse_pool(pool)
    if len(rows) != 20:
        raise s5.PlanError("golden_s5b 必须 20 题，实得 %d" % len(rows))
    if sum(1 for r in rows if r["is_counterexample"]) != 10:
        raise s5.PlanError("golden_s5b 必须 10 道反例")
    return rows


s5.load_entries = load_entries


def _self_test() -> int:
    with tempfile.TemporaryDirectory(prefix="s5b_selftest_") as td:
        root = Path(td)
        entries = load_entries(s5.DEFAULT_POOL)
        slots = s5.plan_slots(entries)
        if len(slots) != 80:
            print("[self-test] FAIL: slots=%d" % len(slots)); return 1
        # 80 源记录：48 exploit + 32 explore；两域/两类各 40
        src, pairs = [], []
        explore_ids = set()
        for e in entries:
            case_slots = [x for x in slots if x["case_id"] == e["case_id"]]
            for idx, sl in enumerate(case_slots):
                if sl["label"] == "C@retrieval_off" or (sl["label"] == "B" and entries.index(e) < 12):
                    explore_ids.add(sl["task_id"])
        for e in entries:
            case_slots = [x for x in slots if x["case_id"] == e["case_id"]]
            for sl in case_slots:
                rid = sl["task_id"]
                explore = rid in explore_ids
                negative = bool(e["is_counterexample"])
                row = {
                    "request_id": rid,
                    "mode": "explore" if explore else "exploit",
                    "bypass": False if explore else True,
                    "s1_correct": not negative if explore else (not negative),
                    "s2_correct": True,
                    "s1_conf": 0.8,
                    "tokens_hybrid": 100,
                    "tokens_sys2_only": 200,
                    "latency_hybrid_ms": 50.0,
                    "latency_sys2_ms": 100.0,
                    "domain": "counter_example" if negative else "monthly_close_recon",
                    "problem_class": "negative_counter" if negative else "monthly_close",
                    "ood": negative,
                    "ood_intercepted": True if negative else None,
                    "actual_contradiction": True if negative else None,
                    "lsh_caught": True if negative and (len(rid) % 2 == 0) else (False if negative else None),
                    "synthetic": False,
                }
                if explore:
                    row.update({"packet_id": "skill_001_s5", "packet_status": "ACTIVE",
                                "packet_state_eff": 2, "packet_conf_eff": 0.8,
                                "packet_expired": False})
                src.append(row)
                meta = json.loads((s5.DEFAULT_FIXTURES / "meta" / ("%s.meta.json" % e["case_id"])).read_text(encoding="utf-8"))
                pairs.append({"request_id": rid, "question": e["task"],
                              "reference_answer": json.dumps(meta.get("expected", {}), ensure_ascii=False,
                                                             sort_keys=True, separators=(",", ":")),
                              "domain": "counter_example" if negative else "monthly_close_recon",
                              "problem_class": "negative_counter" if negative else "monthly_close"})
        (root / "source.jsonl").write_text("".join(json.dumps(x,ensure_ascii=False,sort_keys=True)+"\n" for x in src),encoding="utf-8")
        (root / "pairs.jsonl").write_text("".join(json.dumps(x,ensure_ascii=False,sort_keys=True)+"\n" for x in pairs),encoding="utf-8")
        env = os.environ.copy(); env["PYTHONPATH"] = str(PROJECT_ROOT)
        rec = subprocess.run([sys.executable, str(PROJECT_ROOT/"A2A-VEC"/"scripts"/"build_eval_records.py"),
                              "--source", str(root/"source.jsonl"), "--pairs", str(root/"pairs.jsonl"),
                              "--out-dir", str(root/"out")], env=env)
        if rec.returncode != 0:
            print("[self-test] FAIL: build_eval_records rc=%d" % rec.returncode); return 1
        dm = str(VALIDATORS/"derive_metrics.py")
        der = subprocess.run([sys.executable, dm, "--mode", "s4",
                              "--records", str(root/"out"/"records.jsonl"),
                              "--pairs", str(root/"out"/"pairs.jsonl"),
                              "--s4-out", str(root/"m3.json")], env=env)
        print("[self-test] derive_metrics rc=%d" % der.returncode)
        if der.returncode != 0:
            return 1
        rep = json.loads((root/"m3.json").read_text(encoding="utf-8"))["metrics"]
        reasons = rep.get("blocking_reasons", [])
        metrics = rep.get("metrics", {})
        keys = ("IHR","TCR","IA","Regret","ECE","OOD_IR","ICR")
        print("[self-test] graduation_eligible=%s blocking=%s" % (rep.get("graduation_eligible"), reasons))
        print("[self-test] metrics=" + json.dumps({k: metrics.get(k) for k in keys}, ensure_ascii=False))
        print("[self-test] explore_guard=" + json.dumps(rep.get("explore_guard"), ensure_ascii=False))
        ok = (rep.get("graduation_eligible") is True and reasons == []
              and all(metrics.get(k) is not None for k in keys)
              and rep.get("explore_guard", {}).get("violations") == []
              and rep.get("explore_guard", {}).get("contaminated_records") == 0)
        if not ok:
            print("[self-test] FAIL: graduation criteria not met"); return 1
        print("[self-test] PASS: graduation_eligible=True, blocking=[], 7 metrics non-null, explore clean")
        return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("--self-test", action="store_true")
    known, rest = ap.parse_known_args(argv)
    if known.self_test:
        return _self_test()
    return s5.main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
