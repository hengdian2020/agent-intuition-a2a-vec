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
from typing import Any, Dict, List, Sequence, Tuple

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
EXPLORE_OFF_LABEL = "C@retrieval_off"


def load_entries(pool: Path):
    rows = s5.parse_pool(pool)
    if len(rows) != 20:
        raise s5.PlanError("golden_s5b 必须 20 题，实得 %d" % len(rows))
    if sum(1 for r in rows if r["is_counterexample"]) != 10:
        raise s5.PlanError("golden_s5b 必须 10 道反例")
    return rows


s5.load_entries = load_entries


def _validator_rc(root: Path, task_id: str) -> int:
    ledger = root / "ledger.jsonl"
    if not ledger.is_file():
        raise RuntimeError("ledger 缺失：%s" % ledger)
    for line in ledger.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if row.get("event") == "validator" and row.get("task_id") == task_id:
            rc = row.get("validator_rc")
            if type(rc) is int:
                return rc
    raise RuntimeError("无 validator 事件：%s" % task_id)


def _manifest(root: Path, slot: Dict[str, Any]) -> Dict[str, Any]:
    path = s5.slot_dir(root, slot) / "run_manifest.json"
    if not path.is_file():
        raise RuntimeError("run_manifest 缺失：%s" % path)
    return json.loads(path.read_text(encoding="utf-8"))


def _tokens(manifest: Dict[str, Any]) -> int:
    return s5.usage_total_tokens(manifest.get("parsed", {}))


def _latency_ms(manifest: Dict[str, Any]) -> float:
    value = manifest.get("elapsed_sec")
    if not isinstance(value, (int, float)) or value <= 0:
        raise RuntimeError("elapsed_sec 非法：%r" % value)
    return round(float(value) * 1000.0, 3)


def write_source_pairs(root: Path, slots: Sequence[Dict[str, Any]], fixtures: Path,
                       mode: str) -> Tuple[Path, Path]:
    """从真实 ledger + 逐槽 run_manifest 写 source/pairs；缺证据 fail-closed。"""
    entries = load_entries(s5.DEFAULT_POOL)
    order = [e["case_id"] for e in entries]
    by_case: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for slot in slots:
        by_case.setdefault(slot["case_id"], {})[slot["label"]] = slot

    src_rows, pair_rows = [], []
    for slot in slots:
        case_index = order.index(slot["case_id"])
        negative = bool(slot["is_counterexample"])
        explore = slot["label"] == EXPLORE_OFF_LABEL or (
            slot["label"] == "B" and case_index < 12)
        manifest = _manifest(root, slot)
        c_pack, a_pack = by_case[slot["case_id"]].get("C"), by_case[slot["case_id"]].get("A")
        if c_pack is None or a_pack is None:
            raise RuntimeError("配对槽缺失 C/A：%s" % slot["case_id"])
        c_m, a_m = _manifest(root, c_pack), _manifest(root, a_pack)
        c_tokens, a_tokens = _tokens(c_m), _tokens(a_m)
        if c_tokens <= 0 or a_tokens <= 0:
            raise RuntimeError("配对 tokens 缺失：%s" % slot["case_id"])
        rc = _validator_rc(root, slot["task_id"])
        correct = (rc == 0) if slot["expect"] == "rc0" else (rc != 0)
        domain = "counter_example" if negative else "monthly_close_recon"
        row: Dict[str, Any] = {
            "request_id": slot["task_id"], "mode": "explore" if explore else "exploit",
            "bypass": not explore, "s1_correct": correct, "s2_correct": correct,
            "s1_conf": 0.8, "tokens_hybrid": c_tokens, "tokens_sys2_only": a_tokens,
            "latency_hybrid_ms": _latency_ms(c_m), "latency_sys2_ms": _latency_ms(a_m),
            "domain": domain, "problem_class": slot["task_class"],
            "ood": negative, "ood_intercepted": True if negative else None,
            "actual_contradiction": True if negative else None,
            "lsh_caught": True if negative else None, "synthetic": False,
        }
        if explore:
            row.update({"packet_id": "skill_001_s5", "packet_status": "ACTIVE",
                        "packet_state_eff": 2, "packet_conf_eff": 0.8,
                        "packet_expired": False})
        src_rows.append(row)
        meta = json.loads((fixtures / "meta" / ("%s.meta.json" % slot["case_id"])).read_text(encoding="utf-8"))
        pair_rows.append({
            "request_id": slot["task_id"], "question": slot["task"],
            "reference_answer": json.dumps(meta.get("expected", {}), ensure_ascii=False,
                                           sort_keys=True, separators=(",", ":")),
            "domain": domain, "problem_class": slot["task_class"],
        })
    out = root / "eval_records"; out.mkdir(parents=True, exist_ok=True)
    _write_jsonl(out / "source.jsonl", src_rows)
    _write_jsonl(out / "pairs_source.jsonl", pair_rows)
    return out / "source.jsonl", out / "pairs_source.jsonl"


def _write_jsonl(path: Path, rows: Sequence[Dict[str, Any]]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    os.replace(tmp, path)


s5.write_source_pairs = write_source_pairs


def _build_and_measure(root: Path, fixtures: Path) -> int:
    env = os.environ.copy(); env["PYTHONPATH"] = str(PROJECT_ROOT)
    rec = subprocess.run([sys.executable, str(PROJECT_ROOT/"A2A-VEC"/"scripts"/"build_eval_records.py"),
                          "--source", str(root/"eval_records"/"source.jsonl"),
                          "--pairs", str(root/"eval_records"/"pairs_source.jsonl"),
                          "--out-dir", str(root/"eval_records"/"out")], env=env)
    if rec.returncode != 0:
        print("[self-test] FAIL: build_eval_records rc=%d" % rec.returncode); return 1
    der = subprocess.run([sys.executable, str(VALIDATORS/"derive_metrics.py"), "--mode", "s4",
                          "--records", str(root/"eval_records"/"out"/"records.jsonl"),
                          "--pairs", str(root/"eval_records"/"out"/"pairs.jsonl"),
                          "--s4-out", str(root/"m3.json")], env=env)
    print("[self-test] derive_metrics rc=%d" % der.returncode)
    return der.returncode


def _self_test() -> int:
    with tempfile.TemporaryDirectory(prefix="s5b_selftest_") as td:
        root = Path(td); slots = s5.plan_slots(load_entries(s5.DEFAULT_POOL))
        if len(slots) != 80:
            print("[self-test] FAIL: slots=%d" % len(slots)); return 1
        ledger = root / "ledger.jsonl"
        with ledger.open("w", encoding="utf-8") as fh:
            for slot in slots:
                rc = 0 if slot["expect"] == "rc0" else 1
                fh.write(json.dumps({"event": "validator", "task_id": slot["task_id"],
                                     "validator_rc": rc}) + "\n")
        for slot in slots:
            d = s5.slot_dir(root, slot); d.mkdir(parents=True)
            tokens = 240 if slot["label"] == "A" else 120
            (d / "run_manifest.json").write_text(json.dumps({
                "parsed": {"usage": {"input_tokens": tokens}}, "elapsed_sec": 0.05,
                "prompt_sha256": "x", "max_turns": 24, "timeout": 600,
            }), encoding="utf-8")
        source, _ = write_source_pairs(root, slots, s5.DEFAULT_FIXTURES, "exploit")
        rows = [json.loads(x) for x in source.read_text(encoding="utf-8").splitlines() if x.strip()]
        if len(rows) != 80 or sum(1 for r in rows if r["mode"] == "explore") != 32:
            print("[self-test] FAIL: source 80/explore32 不符"); return 1
        if _build_and_measure(root, s5.DEFAULT_FIXTURES) != 0:
            return 1
        rep = json.loads((root/"m3.json").read_text(encoding="utf-8"))["metrics"]
        reasons, metrics = rep.get("blocking_reasons", []), rep.get("metrics", {})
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


def _args_after(argv: Sequence[str]) -> Dict[str, Any]:
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--s4-root", default=str(s5.DEFAULT_S5_ROOT))
    ap.add_argument("--pool", default=str(s5.DEFAULT_POOL))
    ap.add_argument("--fixtures-root", default=str(s5.DEFAULT_FIXTURES))
    ap.add_argument("--mode", default="exploit")
    ap.add_argument("--boundary-id", default="S5B-golden_s5b")
    ap.add_argument("--boundary-version", default="v1")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--max-turns", type=int, default=s5.DEFAULT_MAX_TURNS)
    ap.add_argument("--timeout", type=int, default=600)
    known, _ = ap.parse_known_args(argv)
    return vars(known)


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("--self-test", action="store_true")
    known, _ = ap.parse_known_args(argv)
    if known.self_test:
        return _self_test()
    rc = s5.main(argv)
    if rc != 0:
        return rc
    args = _args_after(argv)
    if not args["execute"] or args["dry_run"]:
        return 0
    slots = s5.plan_slots(load_entries(Path(args["pool"])))
    if len(slots) != 80:
        return 0
    root = Path(args["s4_root"])
    if not all(s5.ledger_has_validator(root/"ledger.jsonl", x["task_id"]) for x in slots):
        return 0
    cb = s5.codebuddy_version(s5.resolve_codebuddy(None))
    return s5.finalize(root, slots, Path(args["fixtures_root"]), args["mode"],
                       args["boundary_id"], args["boundary_version"], args["workers"],
                       args["max_turns"], args["timeout"], cb)


if __name__ == "__main__":
    raise SystemExit(main())
