#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reclassify existing R3 slots with the five-state rule; no model call."""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import run_r3


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-root", type=Path, required=True)
    ap.add_argument("--slots", nargs="+", required=True)
    args = ap.parse_args()

    rows = []
    for slot in args.slots:
        out = (args.run_root / slot).resolve()
        mp = out / "run_manifest.json"
        if not mp.exists():
            rows.append({"slot": slot, "error": "NO_MANIFEST"})
            continue
        m = json.loads(mp.read_text(encoding="utf-8"))
        sb, eb = run_r3._slot_bytes(m, out)
        status, valid, model_fail, action = run_r3._classify_slot(
            stdout_bytes=sb,
            stderr_bytes=eb,
            timed_out=bool(m.get("timed_out")),
            num_turns=(m.get("parsed") or {}).get("num_turns"),
            max_turns=int(m.get("max_turns") or 32),
            p1=bool(m.get("p1_test_executed")),
            source=m.get("source"),
        )
        if action is not None:
            rows.append({"slot": slot, "error": "NOT_ZERO_OUTPUT",
                         "stdout_bytes": sb, "stderr_bytes": eb})
            continue
        old = m.get("slot_status")
        m.update({
            "stdout_bytes": sb,
            "stderr_bytes": eb,
            "partial_output_bytes": sb + eb,
            "slot_status": status,
            "valid_slot": valid,
            "counted_as_model_fail": model_fail,
            "pass": False,
            "hidden_check_rc": None,
            "hidden_check": None,
            "status_family": ("device_limited" if status == "HARNESS_NO_OUTPUT"
                              else "harness_or_model"),
            "reclassified_from": old,
            "reclassified_at": datetime.now(timezone.utc).isoformat(),
            "reclassify_reason": "zero-byte stdout.stream and stderr.stream",
        })
        mp.write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (out / "slot_status.txt").write_text(status + "\n", encoding="utf-8")
        rows.append({"slot": slot, "old": old, "slot_status": status,
                     "stdout_bytes": sb, "stderr_bytes": eb,
                     "valid_slot": valid, "counted_as_model_fail": model_fail})
    report = {"run_root": str(args.run_root), "rows": rows}
    print(json.dumps(report, ensure_ascii=False, indent=2))
    (args.run_root / "RECLASSIFY_NO_OUTPUT.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
