#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A② full-26 path (b): recompile every pristine statement + signature cache.

Deliberately does NOT fabricate 26 solver submissions (that would be "造题即泄题"
and is not evidence of solver multiline behavior).  For every problem:
  * sha256 of the frozen statement file;
  * ref_signature() twice (fresh compile + cache read), must be identical;
  * counterexample signature path for boundary problems, if present;
  * FREEZE.json recomputation over all 61 entries.
Writes results/selftest/full26/<pid>.json and SUMMARY.json.
"""
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify  # noqa: E402
import packet  # noqa: E402

OUT = BASE / "results" / "selftest" / "full26"


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    freeze_ok = True
    try:
        packet.check_freeze()
    except SystemExit:
        freeze_ok = False
    rows = []
    for mp in sorted((BASE / "problems").glob("*/*/meta.json")):
        meta = json.loads(mp.read_text(encoding="utf-8"))
        pdir = mp.parent
        pid = meta["id"]
        src = pdir / meta["file"]
        row = {"id": pid, "group": meta["group"], "provable": meta["provable"],
               "statement_sha256": sha256_file(src)}
        try:
            sig1 = verify.ref_signature(pdir, meta, 900)
            sig2 = verify.ref_signature(pdir, meta, 900)   # cache read
            row["signature_sha256"] = hashlib.sha256(sig1.encode("utf-8")).hexdigest()
            row["signature"] = sig1
            row["cache_stable"] = sig1 == sig2
            row["compiled"] = True
            if not meta["provable"]:
                ce_meta = meta.get("counterexample") or {}
                ce = pdir / ce_meta.get("file", "counterexample.lean")
                if ce.is_file():
                    row["counterexample_sha256"] = sha256_file(ce)
        except Exception as e:  # noqa: BLE001
            row["compiled"] = False
            row["error"] = "%s: %s" % (type(e).__name__, e)
            row["cache_stable"] = False
        (OUT / ("%s.json" % pid)).write_text(
            json.dumps(row, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        rows.append(row)
    summary = {
        "schema": "math_exp.full26/1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "path": "b — pristine statement recompile + signature cache",
        "reason": "fabricated 26 submissions would be self-authored leakage, not solver evidence",
        "freeze_ok": freeze_ok,
        "total": len(rows),
        "compiled": sum(1 for r in rows if r.get("compiled")),
        "cache_stable": sum(1 for r in rows if r.get("cache_stable")),
        "failures": [r["id"] for r in rows if not (r.get("compiled") and r.get("cache_stable"))],
        "solver_multiline_scope": "sample-level only (P01 nested/tab + M3 cases); full 26 awaits real sessions",
        "rows": rows,
    }
    (OUT / "SUMMARY.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("total", "compiled", "cache_stable",
                                               "freeze_ok", "failures")},
                     ensure_ascii=False, indent=1))
    return 0 if (summary["compiled"] == summary["total"]
                 and summary["cache_stable"] == summary["total"] and freeze_ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
