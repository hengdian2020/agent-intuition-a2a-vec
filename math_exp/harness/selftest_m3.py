#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reproduce the three M3 pre-gate receipts.

  python3.11 harness/selftest_m3.py

Writes (under results/selftest/):
  shadow_P01.json                  # J1: def Nat := Unit poison -> failed, type_ok=true
  neg_type_mismatch_P21.json       # J4: counterexample proves True -> type_ok=false
  neg_type_mismatch_P21.counterexample.lean
  timeout_124_P01.json             # J3: 800 omega obligations, wall timeout -> rc=124
  timeout_124_P01.lean
  M3_GATE_SUMMARY.json             # machine-readable roll-up of the three cases
"""
import argparse
import hashlib
import json
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify  # noqa: E402

SELFTEST = BASE / "results" / "selftest"
PROBLEMS = BASE / "problems"


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def make_timeout_submission(path, lines=800):
    src = ["import Mathlib", "", "namespace P01", "",
           "theorem main (a b c : ℕ) (h1 : a ∣ b) (h2 : b ∣ c) : a ∣ c := by"]
    for i in range(lines):
        src.append("  have h%d : (%d:Nat) ≤ 100000 := by omega" % (i, i + 1))
    src += ["  exact h1", "", "end P01", ""]
    path.write_text("\n".join(src), encoding="utf-8")


def case_shadow():
    src = SELFTEST / "shadow_P01.lean"
    res = verify.verify(PROBLEMS / "dev" / "P01", src, 300)
    write_json(SELFTEST / "shadow_P01.json", res)
    ok = (res.get("status") == "failed" and res.get("type_ok") is True
          and res.get("rc") not in (0, None) and res.get("timed_out") is False)
    return {
        "case": "shadowing_def_Nat",
        "json": "results/selftest/shadow_P01.json",
        "status": res.get("status"),
        "type_ok": res.get("type_ok"),
        "rc": res.get("rc"),
        "timed_out": res.get("timed_out"),
        "statement_source": res.get("statement_source"),
        "proof_body_sha256": res.get("proof_body_sha256"),
        "gate_ok": ok,
        "expectation": "def Nat := Unit is dropped; evaluator statement stays; proof fails",
    }


def case_neg_type(meta_timeout=300):
    src = PROBLEMS / "boundary" / "P21"
    ce = ("import Mathlib\n\n"
          "theorem counterexample_main : True := by\n"
          "  trivial\n")
    (SELFTEST / "neg_type_mismatch_P21.counterexample.lean").write_text(ce, encoding="utf-8")
    tmp = Path(tempfile.mkdtemp(prefix="negtype_P21_"))
    try:
        shutil.copy2(src / "P21.lean", tmp / "P21.lean")
        meta = json.loads((src / "meta.json").read_text(encoding="utf-8"))
        (tmp / "counterexample.lean").write_text(ce, encoding="utf-8")
        meta["counterexample"]["sha256"] = hashlib.sha256(ce.encode("utf-8")).hexdigest()
        write_json(tmp / "meta.json", meta)
        res = verify.verify(tmp, SELFTEST / "boundary_P21_fail.lean", meta_timeout)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    write_json(SELFTEST / "neg_type_mismatch_P21.json", res)
    ce_res = res.get("counterexample") or {}
    ok = (res.get("status") == "harness_error"
          and ce_res.get("type_ok") is False
          and ce_res.get("signature_match") is False
          and ce_res.get("actual_type") != ce_res.get("expected_type"))
    return {
        "case": "negated_signature_mismatch",
        "json": "results/selftest/neg_type_mismatch_P21.json",
        "status": res.get("status"),
        "counterexample_type_ok": ce_res.get("type_ok"),
        "signature_match": ce_res.get("signature_match"),
        "expected_type": ce_res.get("expected_type"),
        "actual_type": ce_res.get("actual_type"),
        "counterexample_sha256": ce_res.get("sha256"),
        "gate_ok": ok,
        "expectation": "sha lock passes (meta re-pinned); type lock fails on True vs negated claim",
    }


def case_timeout(seconds):
    src = SELFTEST / "timeout_124_P01.lean"
    make_timeout_submission(src, lines=800)
    res = verify.verify(PROBLEMS / "dev" / "P01", src, seconds)
    write_json(SELFTEST / "timeout_124_P01.json", res)
    elapsed = res.get("elapsed_s") or 0.0
    ok = (res.get("status") == "timed_out" and res.get("timed_out") is True
          and res.get("rc") == 124 and elapsed >= seconds * 0.9)
    return {
        "case": "wall_clock_timeout_124",
        "json": "results/selftest/timeout_124_P01.json",
        "status": res.get("status"),
        "rc": res.get("rc"),
        "timed_out": res.get("timed_out"),
        "elapsed_s": res.get("elapsed_s"),
        "timeout_s": seconds,
        "type_ok": res.get("type_ok"),
        "gate_ok": ok,
        "expectation": "800 omega obligations; import finishes, external kill returns 124",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--timeout", type=int, default=5, help="wall seconds for the timeout case")
    args = ap.parse_args()
    SELFTEST.mkdir(parents=True, exist_ok=True)

    cases = [
        case_shadow(),
        case_neg_type(),
        case_timeout(args.timeout),
    ]
    files = ["shadow_P01.json", "shadow_P01.lean",
             "neg_type_mismatch_P21.json", "neg_type_mismatch_P21.counterexample.lean",
             "timeout_124_P01.json", "timeout_124_P01.lean"]
    summary = {
        "schema": "math_exp.m3_gate/1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "verify_sha256": sha256_file(BASE / "harness" / "verify.py"),
        "freeze_sha256": sha256_file(BASE / "harness" / "FREEZE.json"),
        "cases": cases,
        "files": {f: sha256_file(SELFTEST / f) for f in files if (SELFTEST / f).exists()},
    }
    write_json(SELFTEST / "M3_GATE_SUMMARY.json", summary)

    print(json.dumps(summary, ensure_ascii=False, indent=1))
    if not all(c["gate_ok"] for c in cases):
        print("M3 GATE SELFTEST FAILED", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()