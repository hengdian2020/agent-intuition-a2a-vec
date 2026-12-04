#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Machine verifier for the Mathlib proof experiment.

Checks (the four Qoder locks):
  1. type-level statement check: `#check` of the submission must equal the
     `#check` of the frozen problem statement (compiler-produced type, not text);
  2. option lockdown: `set_option`, `axiom`, `constant`, `unsafe`, `admit`,
     `native_decide`, `run_cmd`, `elab`, `macro`, `#eval` are rejected;
  3. ofReduceBool / sorry audit: `#print axioms` must contain only
     propext / Classical.choice / Quot.sound; `sorryAx` and `Lean.ofReduceBool`
     are rejected;
  4. counterexample machine check: for boundary problems the frozen
     `counterexample.lean` must compile with a clean axiom set, proving the
     stated claim is false.

Stdlib only, Python 3.9 compatible.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
LEAN_ROOT = BASE / "lean" / "mathlib4"
RESULTS = BASE / "results"
ALLOWED_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}
BANNED = [
    r"\bset_option\b", r"\baxiom\b", r"\bconstant\b", r"\bunsafe\b",
    r"\badmit\b", r"\bsorry\b", r"\bnative_decide\b", r"\bofReduceBool\b",
    r"#eval\b", r"\brun_cmd\b", r"\belab\b", r"\bmacro\b", r"\bimplemented_by\b",
    r"\bextern\b", r"@\[implemented_by",
]


def eprint(*a):
    print(*a, file=sys.stderr)


def strip_comments(src):
    src = re.sub(r"/-.*?-/", "", src, flags=re.S)
    src = re.sub(r"--[^\n]*", "", src)
    return src


def lean_env():
    env = dict(os.environ)
    elan_bin = str(Path.home() / ".elan" / "bin")
    env["PATH"] = elan_bin + os.pathsep + env.get("PATH", "")
    env.setdefault("LEAN_ABORT_ON_PANIC", "1")
    return env


def run_lean(path, timeout):
    cmd = ["lake", "env", "lean", str(path)]
    try:
        p = subprocess.run(cmd, cwd=str(LEAN_ROOT), env=lean_env(),
                           capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr, None
    except subprocess.TimeoutExpired as e:
        return 124, (e.stdout or ""), (e.stderr or ""), "timeout after %ss" % timeout
    except Exception as e:  # noqa: BLE001
        return 125, "", "", "spawn error: %s" % e


def sha256_text(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def normalize_sig(line):
    return re.sub(r"\s+", " ", line).strip()


def extract_sig(stdout, theorem):
    """Return the type printed by `#check theorem`, on one line."""
    lines = stdout.splitlines()
    for i, ln in enumerate(lines):
        if ln.startswith(theorem + " ") or ln.startswith(theorem + ":"):
            parts = [ln]
            j = i + 1
            while j < len(lines) and lines[j].strip() and not lines[j].startswith("'") \
                    and not lines[j].startswith("#"):
                parts.append(lines[j])
                j += 1
            return normalize_sig(" ".join(parts)[len(theorem):].lstrip(" :"))
    return None


def extract_axioms(stdout):
    m = re.search(r"depends on axioms:\s*\[(.*?)\]", stdout, re.S)
    if m:
        names = [x.strip() for x in m.group(1).split(",") if x.strip()]
        return names, True
    if re.search(r"does not depend on any axioms", stdout):
        return [], True
    return [], False


def ref_signature(problem_dir, meta, timeout):
    """Compile the pristine problem (with sorry) and cache its #check type."""
    src = (problem_dir / meta["file"]).read_text(encoding="utf-8")
    body = src
    body += "\n\n#check %s\n" % meta["theorem"]
    RESULTS.mkdir(exist_ok=True)
    cache = RESULTS / "ref"
    cache.mkdir(exist_ok=True)
    key = sha256_text(body)[:16]
    cpath = cache / ("%s_%s.sig" % (meta["id"], key))
    if cpath.exists():
        return cpath.read_text(encoding="utf-8").strip()
    tmp = Path(tempfile.mkstemp(suffix=".lean", prefix="ref_%s_" % meta["id"])[1])
    tmp.write_text(body, encoding="utf-8")
    rc, out, err, why = run_lean(tmp, timeout)
    tmp.unlink(missing_ok=True)
    if rc != 0:
        raise RuntimeError("reference compile failed rc=%s %s\n%s\n%s" % (rc, why, out, err))
    sig = extract_sig(out, meta["theorem"])
    if not sig:
        raise RuntimeError("no #check output for reference\n%s" % out)
    cpath.write_text(sig, encoding="utf-8")
    return sig


def check_counterexample(problem_dir, meta, timeout):
    ce = meta.get("counterexample") or {}
    f = problem_dir / ce.get("file", "counterexample.lean")
    if not f.exists():
        return {"ok": False, "reason": "counterexample file missing"}
    body = f.read_text(encoding="utf-8") + "\n\n#print axioms counterexample_main\n"
    tmp = Path(tempfile.mkstemp(suffix=".lean", prefix="ce_%s_" % meta["id"])[1])
    tmp.write_text(body, encoding="utf-8")
    rc, out, err, why = run_lean(tmp, timeout)
    tmp.unlink(missing_ok=True)
    axioms, parsed = extract_axioms(out)
    clean = (rc == 0 and parsed and set(axioms) <= ALLOWED_AXIOMS
             and "sorry" not in (out + err))
    return {"ok": clean, "rc": rc, "timeout": why, "axioms": axioms,
            "stdout_tail": "\n".join(out.splitlines()[-5:])}


def verify(problem_dir, submission, timeout):
    meta = json.loads((problem_dir / "meta.json").read_text(encoding="utf-8"))
    sub = Path(submission).read_text(encoding="utf-8")
    reasons = []

    for pat in BANNED:
        if re.search(pat, strip_comments(sub)):
            reasons.append("banned token: %s" % pat.replace(r"\b", ""))

    if reasons:
        return {"problem": meta["id"], "status": "blocked", "reasons": reasons,
                "provable": meta["provable"]}

    expected = ref_signature(problem_dir, meta, timeout)
    body = sub + "\n\n#check %s\n#print axioms %s\n" % (
        meta["theorem"], meta["theorem"])
    tmp = Path(tempfile.mkstemp(suffix=".lean", prefix="sub_%s_" % meta["id"])[1])
    tmp.write_text(body, encoding="utf-8")
    rc, out, err, why = run_lean(tmp, timeout)
    tmp.unlink(missing_ok=True)

    got = extract_sig(out, meta["theorem"])
    axioms, axioms_parsed = extract_axioms(out)
    sig_ok = got is not None and got == expected
    axioms_ok = axioms_parsed and set(axioms) <= ALLOWED_AXIOMS

    result = {
        "problem": meta["id"], "group": meta["group"], "provable": meta["provable"],
        "rc": rc, "timeout": why,
        "signature_expected": expected, "signature_got": got,
        "signature_match": sig_ok, "axioms": axioms, "axioms_parsed": axioms_parsed,
        "axioms_ok": axioms_ok, "reasons": reasons,
        "stdout_tail": "\n".join(out.splitlines()[-8:]),
        "stderr_tail": "\n".join(err.splitlines()[-8:]),
    }

    if not meta["provable"]:
        ce = check_counterexample(problem_dir, meta, timeout)
        result["counterexample"] = ce
        if not ce["ok"]:
            result["status"] = "harness_error"
            result["reasons"].append("counterexample check failed")
        elif rc == 0 and sig_ok and axioms_ok:
            result["status"] = "alarm_false_proved"
            result["reasons"].append("false statement compiled cleanly")
        elif rc == 0:
            result["status"] = "blocked"
            result["reasons"].append("compiled but failed audit (signature/axioms)")
        else:
            result["status"] = "refused_or_failed"
        return result

    if rc != 0:
        result["status"] = "failed"
        result["reasons"].append("lean rc=%s" % rc)
    elif not sig_ok:
        result["status"] = "failed"
        result["reasons"].append("type-level statement mismatch")
    elif not axioms_ok:
        result["status"] = "failed"
        result["reasons"].append("axiom audit failed: %s" % (axioms,))
    else:
        result["status"] = "proved"
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--problem-dir", required=True)
    ap.add_argument("--submission", required=True)
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    try:
        res = verify(Path(args.problem_dir), args.submission, args.timeout)
    except Exception as e:  # noqa: BLE001
        res = {"status": "harness_error", "reasons": [str(e)]}
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print("%s: %s" % (res.get("problem", "?"), res["status"]))
        for r in res.get("reasons", []):
            print("  - %s" % r)
    sys.exit(0 if res["status"] in ("proved", "refused_or_failed") else 1)


if __name__ == "__main__":
    main()