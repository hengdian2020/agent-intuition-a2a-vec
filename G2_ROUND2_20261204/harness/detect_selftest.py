#!/usr/bin/env python3
"""Acceptance cases for [HE-G2-DETECT-IMPL-20261204].

Run: python3 harness/detect_selftest.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_arm import judge_test_execution, judge_stdout_execution  # noqa: E402

SEP = "-" * 70

CASES = [
    ("T1", "." + "\n" + SEP + "\nRan 1 test in 0.001s\n\nOK\n",
     {"p1_test_executed": True, "p1_ran_n": 1, "p2_case_lines": 0,
      "p3_ok_line": True, "p3_failed_line": False}),
    ("T1b", "......" + "\n" + SEP + "\nRan 6 tests in 0.002s\n\nOK\n",
     {"p1_test_executed": True, "p1_ran_n": 6, "p2_case_lines": 0,
      "p3_ok_line": True, "p3_failed_line": False}),
    ("T2", "\n" + SEP + "\nRan 0 tests in 0.000s\n\nOK\n",
     {"p1_test_executed": False, "p1_ran_n": 0, "p2_case_lines": 0,
      "p3_ok_line": True, "p3_failed_line": False}),
    ("T3", "I expect Ran 6 tests to pass. Let me try.\n",
     {"p1_test_executed": False, "p1_ran_n": 0, "p2_case_lines": 0,
      "p3_ok_line": False, "p3_failed_line": False}),
    ("T4", "Ran 1 test in 0.001s\nOK  (I think)\n",
     {"p1_test_executed": False, "p1_ran_n": 0, "p2_case_lines": 0,
      "p3_ok_line": False, "p3_failed_line": False}),
    ("T5", "OK\n",
     {"p1_test_executed": False, "p1_ran_n": 0, "p2_case_lines": 0,
      "p3_ok_line": True, "p3_failed_line": False}),
    ("T6", "F" + "\n" + SEP + "\nRan 3 tests in 0.002s\n\nFAILED (failures=1)\n",
     {"p1_test_executed": True, "p1_ran_n": 3, "p2_case_lines": 0,
      "p3_ok_line": False, "p3_failed_line": True}),
]


def main() -> int:
    rows = []
    ok = True
    for name, text, expected in CASES:
        got = judge_test_execution(text)
        same = got == expected
        ok = ok and same
        rows.append({"case": name, "expected": expected, "got": got, "match": same})
        print(f"{name} match={same} got={json.dumps(got, ensure_ascii=False)}")
    # 来源约束：同一段假 unittest 块只放进 assistant content，不得通过。
    fake_block = "I think:\n" + SEP + "\nRan 6 tests in 0.1s\n\nOK\n"
    fake_stdout = json.dumps([{"type": "assistant", "content": [{"type": "output_text", "text": fake_block}]}])
    fake = judge_stdout_execution(fake_stdout)
    fake_ok = (fake["p1_test_executed"] is False and fake["source"] == "tool_result_only")
    print(f"SOURCE_FAKE match={fake_ok} got={json.dumps(fake, ensure_ascii=False)}")
    ok = ok and fake_ok
    rows.append({"case": "SOURCE_FAKE", "expected": {"p1_test_executed": False, "source": "tool_result_only"},
                 "got": fake, "match": fake_ok})

    fallback = judge_stdout_execution("not json: Ran 1 test in 0.001s\n")
    fallback_ok = (fallback["p1_test_executed"] is False and fallback["source"] == "decoded_fallback")
    print(f"SOURCE_FALLBACK match={fallback_ok} got={json.dumps(fallback, ensure_ascii=False)}")
    ok = ok and fallback_ok
    rows.append({"case": "SOURCE_FALLBACK", "expected": {"p1_test_executed": False, "source": "decoded_fallback"},
                 "got": fallback, "match": fallback_ok})

    smoke = Path(__file__).resolve().parent.parent / "evidence/P4_SMOKE4/stdout.json"
    if smoke.exists():
        real = judge_stdout_execution(smoke.read_text(encoding="utf-8", errors="replace"))
        real_ok = (real["p1_test_executed"] is True and real["source"] == "tool_result_only")
        print(f"SOURCE_REAL_SMOKE match={real_ok} got={json.dumps(real, ensure_ascii=False)}")
        ok = ok and real_ok
        rows.append({"case": "SOURCE_REAL_SMOKE", "expected": {"p1_test_executed": True, "source": "tool_result_only"},
                     "got": real, "match": real_ok})
    print(f"ALL_MATCH={str(ok).lower()}")
    print(json.dumps({"all_match": ok, "cases": rows}, ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
