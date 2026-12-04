#!/usr/bin/env python3
"""Run hidden tests against each mutant (base) and its restored reference."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QS = [f"Q{i:02d}" for i in range(1, 9)]


def run(q: str, variant: str) -> dict:
    repo = ROOT / variant / q
    tests = ROOT / "tests" / q
    env = dict(os.environ)
    env["PYTHONPATH"] = str(repo)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", str(tests),
         "-p", "test_*.py", "-v"],
        cwd=str(repo), env=env, text=True, capture_output=True, check=False,
    )
    out = proc.stdout + proc.stderr
    failures = sorted({line.split(" (")[0].replace("FAIL: ", "").replace("ERROR: ", "")
                       for line in out.splitlines()
                       if line.startswith(("FAIL: ", "ERROR: "))})
    ran = ""
    for line in out.splitlines():
        if line.startswith("Ran "):
            ran = line
    return {
        "variant": variant,
        "q": q,
        "returncode": proc.returncode,
        "ran": ran,
        "failing_tests": failures,
        "ok": proc.returncode == 0,
        "tail": out[-1200:],
    }


def main() -> int:
    rows = []
    for q in QS:
        mutant = run(q, "base")
        restored = run(q, "reference")
        rows.append({"q": q, "mutant": mutant, "restored": restored,
                     "probe_ok": (not mutant["ok"]) and restored["ok"]})
        print(f"=== {q} ===")
        print(f"mutant rc={mutant['returncode']} {mutant['ran']} failing={mutant['failing_tests']}")
        print(f"restored rc={restored['returncode']} {restored['ran']} ok={restored['ok']}")
    print(json.dumps(rows, ensure_ascii=False, indent=2))
    return 0 if all(r["probe_ok"] for r in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
