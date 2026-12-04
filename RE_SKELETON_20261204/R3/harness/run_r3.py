#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""R3 orchestrator: run P4 HARDEN B arm, then hidden tests, then slot_status."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN_ARM = HERE / "run_arm.py"
CHECK_CODE = HERE / "check_code.py"
PYTHON_ABS = "/Library/Developer/CommandLineTools/Library/Frameworks/Python3.framework/Versions/3.9/bin/python3.9"
CODEBUDDY = "/Users/apple/.local/bin/codebuddy"


def _file_bytes(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def _slot_bytes(manifest: dict, out: Path) -> tuple[int, int]:
    """Read fact fields; for legacy manifests fall back to the stream files."""
    sb = manifest.get("stdout_bytes")
    eb = manifest.get("stderr_bytes")
    if not isinstance(sb, int) or isinstance(sb, bool):
        sb = _file_bytes(out / "stdout.stream")
    if not isinstance(eb, int) or isinstance(eb, bool):
        eb = _file_bytes(out / "stderr.stream")
    return sb, eb


def write_status_summary(root: Path) -> dict:
    """Write a per-slot table and five-state counts, keeping NO_OUTPUT separate."""
    rows = []
    for child in sorted(root.iterdir()):
        mp = child / "run_manifest.json"
        if not mp.is_file():
            continue
        try:
            m = json.loads(mp.read_text(encoding="utf-8"))
        except Exception:
            continue
        status = m.get("slot_status")
        if not status:
            continue
        rows.append((child.name, status, m.get("valid_slot"),
                     m.get("counted_as_model_fail")))
    counts = {k: 0 for k in ("EXECUTED", "ASSERT_FAIL", "HARNESS_LIMIT_CUTOFF",
                             "HARNESS_NO_OUTPUT", "BASH_UNRUNNABLE")}
    for _, status, _, _ in rows:
        counts[status] = counts.get(status, 0) + 1
    table = root / "SLOT_STATUS_SUMMARY.tsv"
    table.write_text("slot\tslot_status\tvalid_slot\tcounted_as_model_fail\n" +
                     "".join(f"{s}\t{st}\t{v}\t{f}\n" for s, st, v, f in rows),
                     encoding="utf-8")
    (root / "SLOT_STATUS_COUNTS.json").write_text(
        json.dumps(counts, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return counts


def _classify_slot(*, stdout_bytes: int, stderr_bytes: int, timed_out: bool,
                   num_turns, max_turns: int, p1: bool, source: str):
    """Five mutually exclusive states; zero output is checked before cutoff."""
    if stdout_bytes == 0 and stderr_bytes == 0:
        return "HARNESS_NO_OUTPUT", False, False, None
    if timed_out:
        return "HARNESS_LIMIT_CUTOFF", False, False, None
    if isinstance(num_turns, int) and num_turns >= max_turns:
        return "HARNESS_LIMIT_CUTOFF", False, False, None
    if not p1 or source != "tool_result_only":
        return "BASH_UNRUNNABLE", False, False, None
    return None, None, None, "run_hidden"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    ap.add_argument("--repo", required=True, type=Path)
    ap.add_argument("--prompt", required=True, type=Path)
    ap.add_argument("--hidden-tests", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--round", default="G2R3")
    ap.add_argument("--arm", default="B")
    ap.add_argument("--work-root", required=True, type=Path)
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--max-turns", type=int, default=32)
    ap.add_argument("--calibration", choices=("main", "q07-long-tail"), default=None,
                    help="explicit calibration profile; default remains 300s/32 turns")
    args = ap.parse_args()
    if args.calibration == "main":
        args.timeout, args.max_turns = 320, 24
    elif args.calibration == "q07-long-tail":
        # 何工 2026-12-04 21:18 书面特批：
        #   · 仅限 Q07 单题使用；其他题用此档一律拒绝（fail-closed）。
        #   · 轮次上限由 200 压至 80（原 200 超 ±20% 红线：相对已签批 40 轮为 +400%）。
        #     依据：P4 实测 Q07b 实际用 60 轮上限（max_turns=60），60 × 1.3 = 78 → 80。
        #   · 严禁放开到 200 轮，以防单题击穿 17.5M token 硬停机线。
        #   · 墙钟 900s 为特批值（相对已签批 600s 为 +50%），同样仅限 Q07。
        if args.case != "Q07":
            print("[run_r3] 拒绝执行：--calibration q07-long-tail 仅限 Q07 单题，收到 %r"
                  % args.case, file=sys.stderr)
            return 2
        args.timeout, args.max_turns = 900, 80

    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    work_root = args.work_root.resolve()
    work_root.mkdir(parents=True, exist_ok=True)

    cmd = [
        sys.executable, str(RUN_ARM),
        "--arm", args.arm,
        "--case", args.case,
        "--round", args.round,
        "--repo", str(args.repo.resolve()),
        "--prompt", str(args.prompt.resolve()),
        "--out", str(out),
        "--work-root", str(work_root),
        "--codebuddy", CODEBUDDY,
        "--python", PYTHON_ABS,
        "--model", "space-bunny",
        "--timeout", str(args.timeout),
        "--max-turns", str(args.max_turns),
    ]
    # The calibration choice is an explicit per-invocation opt-in; it is
    # recorded by run_arm through the actual timeout_sec/max_turns fields.
    child_env = dict(os.environ)
    child_env["R3_SKIP_GIT"] = "1"
    proc = subprocess.run(cmd, text=True, capture_output=True, check=False, env=child_env)
    (out / "runner.stdout").write_text(proc.stdout, encoding="utf-8")
    (out / "runner.stderr").write_text(proc.stderr, encoding="utf-8")

    manifest_path = out / "run_manifest.json"
    if not manifest_path.exists():
        print(json.dumps({"error": "NO_MANIFEST", "runner_rc": proc.returncode}, ensure_ascii=False))
        return 2
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    parsed = manifest.get("parsed", {}) or {}
    cwd = Path(manifest.get("cwd", ""))
    timed_out = bool(manifest.get("timed_out"))
    num_turns = parsed.get("num_turns")
    p1 = bool(manifest.get("p1_test_executed"))
    source = manifest.get("source")

    stdout_bytes, stderr_bytes = _slot_bytes(manifest, out)
    hidden = None
    check_rc = None
    slot_status, valid_slot, model_fail, action = _classify_slot(
        stdout_bytes=stdout_bytes,
        stderr_bytes=stderr_bytes,
        timed_out=timed_out,
        num_turns=num_turns,
        max_turns=args.max_turns,
        p1=p1,
        source=source,
    )
    if action == "run_hidden":
        check_json = out / "hidden_check.json"
        check_cmd = [
            sys.executable, str(CHECK_CODE),
            "--workspace", str(cwd),
            "--tests", str(args.hidden_tests.resolve()),
            "--json-out", str(check_json),
            "--quiet",
        ]
        cp = subprocess.run(check_cmd, text=True, capture_output=True, check=False)
        check_rc = cp.returncode
        if check_json.exists():
            hidden = json.loads(check_json.read_text(encoding="utf-8"))
        if check_rc == 0:
            slot_status = "EXECUTED"
            valid_slot = True
            model_fail = False
        else:
            slot_status = "ASSERT_FAIL"
            valid_slot = True
            model_fail = True

    # Inner run_arm is fact-only (方案 C); remove any stale two-state marker.
    stale = out / "bash_unrunnable.txt"
    if stale.exists():
        stale.unlink()
    manifest.update({
        "slot_status": slot_status,
        "valid_slot": valid_slot,
        "counted_as_model_fail": model_fail,
        "pass": slot_status == "EXECUTED",
        "stdout_bytes": stdout_bytes,
        "stderr_bytes": stderr_bytes,
        "partial_output_bytes": stdout_bytes + stderr_bytes,
        "hidden_check_rc": check_rc,
        "hidden_check": hidden,
        "runner_returncode": proc.returncode,
    })
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "slot_status.txt").write_text(slot_status + "\n", encoding="utf-8")
    status_counts = write_status_summary(out.parent)
    print(json.dumps({
        "case": args.case,
        "slot_status": slot_status,
        "valid_slot": valid_slot,
        "counted_as_model_fail": model_fail,
        "p1_test_executed": p1,
        "p1_ran_n": manifest.get("p1_ran_n"),
        "source": source,
        "stdout_bytes": stdout_bytes,
        "stderr_bytes": stderr_bytes,
        "partial_output_bytes": stdout_bytes + stderr_bytes,
        "status_family": ("device_limited" if slot_status in
                          ("HARNESS_LIMIT_CUTOFF", "HARNESS_NO_OUTPUT")
                          else "harness_or_model"),
        "timed_out": timed_out,
        "num_turns": num_turns,
        "hidden_check_rc": check_rc,
        "hidden_errors": (hidden or {}).get("errors", []),
        "failure_kind": manifest.get("failure_kind"),
        "elapsed_sec": manifest.get("elapsed_sec"),
        "status_counts": status_counts,
        "calibration": args.calibration,
    }, ensure_ascii=False))
    # HARNESS_NO_OUTPUT is a device-level condition, like CUTOFF; it must not
    # abort a batch, so it shares the non-model-failure rc=0 policy.
    return 0 if slot_status in (
        "EXECUTED", "ASSERT_FAIL", "HARNESS_LIMIT_CUTOFF", "HARNESS_NO_OUTPUT"
    ) else 1


if __name__ == "__main__":
    raise SystemExit(main())
