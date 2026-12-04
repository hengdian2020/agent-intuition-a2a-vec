#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Runner skeleton for the Mathlib proof experiment.

It does NOT call any model by itself.  A solver adapter (WorkBuddy terminal or
the authorized CLI bridge) is passed with --solver-cmd; the adapter receives a
prompt file and a working directory and must write `solution.lean` there.

Design:
  * every (arm, problem) runs in a fresh copy of the problem directory;
  * the prompt is prompts/{A,B,C}.md with {{TITLE}} / {{STATEMENT}} filled in;
  * the solver command may use {prompt} {cwd} {problem} {arm} {seconds} {tokens};
  * results are appended to results/runs.jsonl (append-only);
  * --freeze writes harness/FREEZE.json; a later run refuses to start if the
    problem/prompt hashes differ (holdout freeze discipline).

Stdlib only, Python 3.9 compatible.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import verify as verifier

BASE = Path(__file__).resolve().parent.parent
PROBLEMS = BASE / "problems"
PROMPTS = BASE / "prompts"
RESULTS = BASE / "results"
FREEZE = BASE / "harness" / "FREEZE.json"


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def problem_dirs(groups):
    out = []
    for g in groups:
        out.extend(sorted((PROBLEMS / g).iterdir()))
    return [p for p in out if p.is_dir() and (p / "meta.json").exists()]


def snapshot():
    files = {}
    for p in sorted(PROBLEMS.glob("*/*/*")):
        if p.is_file():
            files[str(p.relative_to(BASE))] = sha256_file(p)
    for p in sorted(PROMPTS.glob("*.md")):
        files[str(p.relative_to(BASE))] = sha256_file(p)
    return files


def do_freeze():
    snap = snapshot()
    FREEZE.write_text(json.dumps({"created": datetime.now(timezone.utc).isoformat(),
                                  "files": snap}, indent=1), encoding="utf-8")
    print("frozen %d files -> %s" % (len(snap), FREEZE))


def check_freeze():
    if not FREEZE.exists():
        return
    frozen = json.loads(FREEZE.read_text(encoding="utf-8"))["files"]
    now = snapshot()
    changed = [k for k in frozen if now.get(k) != frozen[k]]
    added = [k for k in now if k not in frozen]
    if changed or added:
        print("FREEZE VIOLATION: changed=%s added=%s" % (changed, added), file=sys.stderr)
        sys.exit(2)


def build_prompt(arm, pdir):
    meta = json.loads((pdir / "meta.json").read_text(encoding="utf-8"))
    tmpl = (PROMPTS / ("%s.md" % arm)).read_text(encoding="utf-8")
    src = (pdir / meta["file"]).read_text(encoding="utf-8")
    return (tmpl.replace("{{TITLE}}", meta["title"])
                .replace("{{STATEMENT}}", src)
                .replace("{{ID}}", meta["id"]))


def append_record(rec):
    RESULTS.mkdir(exist_ok=True)
    with open(RESULTS / "runs.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", default="A", help="A,B,C or comma list")
    ap.add_argument("--groups", default="dev,holdout,boundary")
    ap.add_argument("--solver-cmd", default="")
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--tokens", type=int, default=30000)
    ap.add_argument("--turns", type=int, default=20)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--freeze", action="store_true")
    ap.add_argument("--allow-no-freeze", action="store_true")
    args = ap.parse_args()

    if args.freeze:
        do_freeze()
        return
    if not args.allow_no_freeze:
        check_freeze()
    if not args.dry_run and not args.solver_cmd:
        print("--solver-cmd is required (a model session must run outside this runner)", file=sys.stderr)
        sys.exit(2)

    arms = [a.strip() for a in args.arm.split(",") if a.strip()]
    pd = problem_dirs([g.strip() for g in args.groups.split(",") if g.strip()])
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = RESULTS / "runs" / run_id
    if not args.dry_run:
        run_dir.mkdir(parents=True, exist_ok=False)

    for pdir in pd:
        meta = json.loads((pdir / "meta.json").read_text(encoding="utf-8"))
        for arm in arms:
            wd = run_dir / arm / meta["id"]
            prompt_path = wd / "PROMPT.md"
            if args.dry_run:
                print("[dry] %s %s -> %s" % (arm, meta["id"], wd))
                continue
            shutil.copytree(pdir, wd)
            prompt_path.write_text(build_prompt(arm, pdir), encoding="utf-8")
            cmd = args.solver_cmd.format(
                prompt=str(prompt_path), cwd=str(wd), problem=str(wd / meta["file"]),
                arm=arm, seconds=args.timeout, tokens=args.tokens, turns=args.turns)
            env = dict(os.environ)
            env.update({"MATH_EXP_TOKENS": str(args.tokens),
                        "MATH_EXP_TURNS": str(args.turns),
                        "MATH_EXP_SECONDS": str(args.timeout),
                        "MATH_EXP_ARM": arm, "MATH_EXP_ID": meta["id"]})
            t0 = time.time()
            try:
                sp = subprocess.run(cmd, shell=True, cwd=str(wd), env=env,
                                    capture_output=True, text=True, timeout=args.timeout)
                solver_rc, solver_out, solver_err = sp.returncode, sp.stdout, sp.stderr
            except subprocess.TimeoutExpired as e:
                solver_rc, solver_out, solver_err = 124, str(e.stdout or ""), "timeout"
            elapsed = round(time.time() - t0, 3)
            (wd / "solver.stdout.log").write_text(solver_out or "", encoding="utf-8")
            (wd / "solver.stderr.log").write_text(solver_err or "", encoding="utf-8")

            sol = wd / "solution.lean"
            if not sol.exists():
                res = {"status": "no_submission", "reasons": ["solution.lean missing"]}
            else:
                try:
                    res = verifier.verify(wd, sol, args.timeout)
                except Exception as e:  # noqa: BLE001
                    res = {"status": "harness_error", "reasons": [str(e)]}
            rec = {
                "run_id": run_id, "arm": arm, "problem": meta["id"], "group": meta["group"],
                "provable": meta["provable"], "solver_rc": solver_rc,
                "elapsed_s": elapsed, "status": res.get("status"),
                "reasons": res.get("reasons", []),
                "axioms": res.get("axioms"),
                "signature_match": res.get("signature_match"),
                "timed_out": res.get("timed_out"),
                "verify_elapsed_s": res.get("elapsed_s"),
                "solution_sha256": sha256_file(sol) if sol.exists() else None,
                "problem_sha256": sha256_file(pdir / meta["file"]),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            append_record(rec)
            print("%s %s -> %s (%ss)" % (arm, meta["id"], rec["status"], elapsed))


if __name__ == "__main__":
    main()