#!/usr/bin/env python3
"""Emit per-slot R-P1/R-P2/R-P3 evidence for every run/*/stdout.json."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_arm import P1, judge_stdout_execution  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RUN = ROOT / "run"


def excerpt(text: str):
    m = P1.search(text)
    if not m:
        return None
    lines = text.splitlines()
    start = text[:m.start()].count("\n")
    end = text[:m.end()].count("\n")
    return "\n".join(lines[max(0, start - 3): min(len(lines), end + 4)])


def main() -> int:
    rows = []
    for p in sorted(RUN.glob("*/stdout.json")):
        name = p.parent.name
        raw = p.read_text(encoding="utf-8", errors="replace")
        d = judge_stdout_execution(raw)
        text, _source = __import__("run_arm").tool_result_text(raw)
        ex = excerpt(text)
        rows.append({"slot": name, **d, "excerpt": ex})
        print(
            f"slot={name} p1_test_executed={str(d['p1_test_executed']).lower()} "
            f"p1_ran_n={d['p1_ran_n']} p2_case_lines={d['p2_case_lines']} source={d['source']} "
            f"p3_ok_line={str(d['p3_ok_line']).lower()} "
            f"p3_failed_line={str(d['p3_failed_line']).lower()}"
        )
        if ex:
            print("--- R-P1 excerpt ---")
            print(ex)
            print("---")
    out = ROOT / "P4_DETECT_TABLE.json"
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"rows": len(rows), "output": str(out)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
