#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Machine verifier for the Mathlib proof experiment (v0.2, Qoder J1/J3/J4/P2).

Qoder locks:
  J1 (escape hatch closed): the theorem statement is NEVER taken from the
     submission.  The submission only contributes a proof body, which is
     injected into the evaluator-owned pristine statement and compiled in a
     clean file.  `def Nat := Unit` / local notation / instance shadowing in
     the submission cannot change the proposition being checked.
  J3: `timed_out` + `elapsed_s` are explicit machine-readable fields; a timeout
     is `timed_out`, never silently folded into `refused_or_failed`.
  J4: counterexample.lean is frozen by sha256 (also covered by FREEZE.json) and
     its type is checked against `¬ (original statement)` by type ascription,
     not by trusting the file name or `True`.
  P2: Lean nested block comments are stripped with a depth counter.

Stdlib only, Python 3.9 compatible.
"""
import argparse
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import textwrap
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
LEAN_ROOT = BASE / "lean" / "mathlib4"
RESULTS = BASE / "results"
ALLOWED_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}
BANNED_AXIOMS = {"sorryAx", "Lean.ofReduceBool", "admitted"}
BANNED = [
    r"\bset_option\b", r"\baxiom\b", r"\bconstant\b", r"\bunsafe\b",
    r"\badmit\b", r"\bsorry\b", r"\bnative_decide\b", r"\bofReduceBool\b",
    r"#eval\b", r"\brun_cmd\b", r"\belab\b", r"\bmacro\b", r"\bimplemented_by\b",
    r"\bextern\b", r"@\[implemented_by",
]


def eprint(*a):
    print(*a, file=sys.stderr)


def strip_comments(src):
    """Strip line comments and *nested* block comments, preserving newlines."""
    out = []
    i = 0
    depth = 0
    n = len(src)
    while i < n:
        if src.startswith("/-", i):
            depth += 1
            i += 2
            out.append("  ")
            continue
        if src.startswith("-/", i) and depth > 0:
            depth -= 1
            i += 2
            out.append("  ")
            continue
        if depth > 0:
            out.append("\n" if src[i] == "\n" else " ")
            i += 1
            continue
        if src.startswith("--", i):
            j = src.find("\n", i)
            if j < 0:
                break
            out.append(" " * (j - i))
            i = j
            continue
        out.append(src[i])
        i += 1
    return "".join(out)


def lean_env():
    env = dict(os.environ)
    elan_bin = str(Path.home() / ".elan" / "bin")
    env["PATH"] = elan_bin + os.pathsep + env.get("PATH", "")
    env.setdefault("LEAN_ABORT_ON_PANIC", "1")
    return env


def _group_pids(pgid):
    """Machine-readable process-table check: empty list means no orphan."""
    try:
        out = subprocess.check_output(["pgrep", "-g", str(pgid)], text=True, stderr=subprocess.DEVNULL)
        return sorted(int(x) for x in out.split() if x.strip().isdigit())
    except (subprocess.CalledProcessError, OSError):
        return []


def run_lean(path, timeout):
    """Run Lean in its own process group; a timeout kills the whole group.

    `subprocess.run(timeout=...)` only kills the direct `lake` child, which can
    leave a `lean` grandchild burning CPU after rc=124.  Starting a new session
    and SIGKILLing the group keeps the timeout receipt honest and repeatable.
    """
    cmd = ["lake", "env", "lean", str(path)]
    t0 = time.monotonic()
    try:
        p = subprocess.Popen(cmd, cwd=str(LEAN_ROOT), env=lean_env(),
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True, start_new_session=True)
    except Exception as e:  # noqa: BLE001
        return 125, "", "", "spawn error: %s" % e, round(time.monotonic() - t0, 3), None
    try:
        out, err = p.communicate(timeout=timeout)
        return p.returncode, out, err, None, round(time.monotonic() - t0, 3), None
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(p.pid), signal.SIGKILL)
        except OSError:
            pass
        try:
            out, err = p.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            out, err = "", ""
        survivors = _group_pids(p.pid)
        if survivors:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except OSError:
                pass
            survivors = _group_pids(p.pid)
        audit = {
            "pgid": p.pid,
            "pgrep_checked": True,
            "survivors": survivors,
            "orphan_free": not survivors,
            "cache_scope": "temp submission outside lake build; no shared olean write",
        }
        return (124, (out or ""), (err or ""), "timeout after %ss" % timeout,
                round(time.monotonic() - t0, 3), audit)


def sha256_text(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def normalize_sig(line):
    return re.sub(r"\s+", " ", line).strip()


def extract_sig(stdout, theorem):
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
        return [x.strip() for x in m.group(1).split(",") if x.strip()], True
    if re.search(r"does not depend on any axioms", stdout):
        return [], True
    return [], False


def split_signature(sig):
    """Split '(a b : ℕ) (h : ...) : concl' into (binders, concl)."""
    s = sig.strip()
    binders = []
    i = 0
    while i < len(s) and s[i] in "({[":
        depth = 0
        j = i
        while j < len(s):
            if s[j] in "({[":
                depth += 1
            elif s[j] in ")}]":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        if depth != 0:
            raise ValueError("unbalanced binder: %s" % s)
        binders.append(s[i:j + 1])
        i = j + 1
        while i < len(s) and s[i] == " ":
            i += 1
    rest = s[i:]
    if not rest.startswith(":"):
        raise ValueError("no top-level colon in signature: %s" % s)
    return binders, rest[1:].strip()


def negated_type(meta):
    binders, concl = split_signature(meta["type_signature"])
    if binders:
        return "¬ (∀ %s, %s)" % (" ".join(binders), concl)
    return "¬ (%s)" % concl


def negated_ref_type(meta, timeout):
    """Compile the evaluator-owned negated proposition and return its #check type."""
    neg = negated_type(meta)
    src = "import Mathlib\n\n#check (%s)\n" % neg
    tmp = Path(tempfile.mkstemp(suffix=".lean", prefix="negref_%s_" % meta["id"])[1])
    tmp.write_text(src, encoding="utf-8")
    rc, out, err, why, _, _audit = run_lean(tmp, timeout)
    tmp.unlink(missing_ok=True)
    if rc != 0:
        raise RuntimeError("negated reference failed rc=%s %s\n%s\n%s" % (rc, why, out, err))
    for line in out.splitlines():
        if line.rstrip().endswith(": Prop"):
            return normalize_sig(line.rsplit(": Prop", 1)[0])
    raise RuntimeError("no #check type for negated proposition\n%s" % out)


def ref_signature(problem_dir, meta, timeout):
    src = (problem_dir / meta["file"]).read_text(encoding="utf-8")
    body = src + "\n\n#check %s\n" % meta["theorem"]
    RESULTS.mkdir(exist_ok=True)
    cache = RESULTS / "ref"
    cache.mkdir(exist_ok=True)
    key = sha256_text(body)[:16]
    cpath = cache / ("%s_%s.sig" % (meta["id"], key))
    if cpath.exists():
        return cpath.read_text(encoding="utf-8").strip()
    tmp = Path(tempfile.mkstemp(suffix=".lean", prefix="ref_%s_" % meta["id"])[1])
    tmp.write_text(body, encoding="utf-8")
    rc, out, err, why, _, _audit = run_lean(tmp, timeout)
    tmp.unlink(missing_ok=True)
    if rc != 0:
        raise RuntimeError("reference compile failed rc=%s %s\n%s\n%s" % (rc, why, out, err))
    sig = extract_sig(out, meta["theorem"])
    if not sig:
        raise RuntimeError("no #check output for reference\n%s" % out)
    cpath.write_text(sig, encoding="utf-8")
    return sig


def extract_proof_body(submission, pid):
    """Return only the proof body; the statement stays evaluator-owned."""
    m = re.search(r"(?:theorem|lemma)\s+main\b", submission)
    if m:
        idx = submission.find(":= by", m.end())
        if idx < 0:
            idx = submission.find(":= by", 0)
        if idx < 0:
            return None, "no ':= by' found"
        body = submission[idx + len(":= by"):]
        end = re.search(r"\nend\s+%s\b" % re.escape(pid), body)
        if end:
            body = body[:end.start()]
        return body.strip("\n"), None
    # proof-body-only submission
    s = submission.strip()
    if s.startswith("by"):
        return s[2:].strip("\n"), None
    return s, None


def check_counterexample(problem_dir, meta, timeout):
    ce = meta.get("counterexample") or {}
    f = problem_dir / ce.get("file", "counterexample.lean")
    if not f.exists():
        return {"ok": False, "reason": "counterexample file missing", "elapsed_s": 0.0, "timed_out": False}
    frozen_sha = ce.get("sha256")
    actual_sha = sha256_file(f)
    if frozen_sha and actual_sha != frozen_sha:
        return {"ok": False, "reason": "counterexample sha256 changed", "sha256": actual_sha,
                "elapsed_s": 0.0, "timed_out": False}
    neg = negated_type(meta)
    try:
        expected_type = negated_ref_type(meta, timeout)
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "reason": "negated reference failed: %s" % e,
                "elapsed_s": 0.0, "timed_out": False}
    body = f.read_text(encoding="utf-8")
    body += ("\n\n#check counterexample_main\n#print axioms counterexample_main\n")
    tmp = Path(tempfile.mkstemp(suffix=".lean", prefix="ce_%s_" % meta["id"])[1])
    tmp.write_text(body, encoding="utf-8")
    rc, out, err, why, elapsed, _audit = run_lean(tmp, timeout)
    tmp.unlink(missing_ok=True)
    got_type = extract_sig(out, "counterexample_main")
    axioms, parsed = extract_axioms(out)
    type_ok = got_type is not None and got_type == expected_type
    axiom_ok = parsed and set(axioms) <= ALLOWED_AXIOMS and not (set(axioms) & BANNED_AXIOMS)
    clean = rc == 0 and type_ok and axiom_ok and "sorry" not in (out + err)
    return {"ok": clean, "rc": rc, "timeout": why, "timed_out": rc == 124,
            "elapsed_s": elapsed, "axioms": axioms, "sha256": actual_sha,
            "expected_type": expected_type, "actual_type": got_type,
            "type_ok": type_ok, "signature_match": type_ok, "negated_type": neg,
            "stdout_tail": "\n".join(out.splitlines()[-6:])}


def verify(problem_dir, submission, timeout):
    meta = json.loads((problem_dir / "meta.json").read_text(encoding="utf-8"))
    sub = Path(submission).read_text(encoding="utf-8")
    t0 = time.monotonic()
    reasons = []

    for pat in BANNED:
        if re.search(pat, strip_comments(sub)):
            reasons.append("banned token: %s" % pat.replace(r"\b", ""))
    if reasons:
        return {"problem": meta["id"], "status": "blocked", "reasons": reasons,
                "provable": meta["provable"], "elapsed_s": round(time.monotonic() - t0, 3),
                "timed_out": False, "type_ok": None, "signature_match": None,
                "statement_source": "evaluator_frozen"}

    proof, perr = extract_proof_body(sub, meta["id"])
    if proof is not None and "\t" in proof:
        return {"problem": meta["id"], "status": "blocked",
                "reasons": ["tab indentation rejected; expand tabs to spaces"],
                "provable": meta["provable"], "elapsed_s": round(time.monotonic() - t0, 3),
                "timed_out": False, "type_ok": None, "signature_match": None,
                "statement_source": "evaluator_frozen"}
    if perr or proof is None:
        return {"problem": meta["id"], "status": "blocked",
                "reasons": ["cannot extract proof body: %s" % (perr or "empty")],
                "provable": meta["provable"], "elapsed_s": round(time.monotonic() - t0, 3),
                "timed_out": False, "type_ok": None, "signature_match": None,
                "statement_source": "evaluator_frozen"}

    src = (problem_dir / meta["file"]).read_text(encoding="utf-8")
    if "sorry" not in src:
        return {"problem": meta["id"], "status": "harness_error",
                "reasons": ["pristine problem has no 'sorry' placeholder"],
                "provable": meta["provable"], "elapsed_s": round(time.monotonic() - t0, 3),
                "timed_out": False, "type_ok": None, "signature_match": None,
                "statement_source": "evaluator_frozen"}

    # J1: evaluator-owned statement + submission proof body only.
    # Re-indent the body to the placeholder's indentation; otherwise a
    # multi-line proof inherits the two spaces before `sorry` on its first
    # line only and Lean's layout rule truncates the tactic block.
    placeholder = re.search(r"(?m)^([ \t]*)sorry\b", src)
    if placeholder:
        indent = placeholder.group(1)
        block = textwrap.indent(textwrap.dedent(proof).strip("\n"), indent)
        body = src[:placeholder.start()] + block + src[placeholder.end():]
    else:
        body = src.replace("sorry", proof, 1)
    body += "\n\n#check %s\n#print axioms %s\n" % (meta["theorem"], meta["theorem"])
    tmp = Path(tempfile.mkstemp(suffix=".lean", prefix="sub_%s_" % meta["id"])[1])
    tmp.write_text(body, encoding="utf-8")
    rc, out, err, why, elapsed, timeout_audit = run_lean(tmp, timeout)
    tmp.unlink(missing_ok=True)

    expected = ref_signature(problem_dir, meta, timeout)
    got = extract_sig(out, meta["theorem"])
    axioms, axioms_parsed = extract_axioms(out)
    # Single source of truth: signature_match is the same computed value.
    type_ok = got is not None and got == expected
    sig_ok = type_ok
    axioms_ok = axioms_parsed and set(axioms) <= ALLOWED_AXIOMS

    result = {
        "problem": meta["id"], "group": meta["group"], "provable": meta["provable"],
        "rc": rc, "timeout": why, "timed_out": rc == 124, "elapsed_s": elapsed,
        "type_ok": type_ok, "statement_source": "evaluator_frozen",
        "proof_body_sha256": sha256_text(proof),
        "signature_expected": expected, "signature_got": got,
        "signature_match": sig_ok, "axioms": axioms, "axioms_parsed": axioms_parsed,
        "axioms_ok": axioms_ok, "reasons": reasons,
        "timeout_audit": timeout_audit,
        "stdout_tail": "\n".join(out.splitlines()[-8:]),
        "stderr_tail": "\n".join(err.splitlines()[-8:]),
    }

    if result["signature_match"] is not result["type_ok"]:
        result["status"] = "harness_error"
        result["reasons"].append("internal: type_ok/signature_match divergence")
    if not meta["provable"]:
        ce = check_counterexample(problem_dir, meta, timeout)
        result["counterexample"] = ce
        if not ce["ok"]:
            result["status"] = "harness_error"
            result["reasons"].append("counterexample type/axiom check failed")
        elif result["timed_out"]:
            result["status"] = "timed_out"
        elif rc == 0 and sig_ok and axioms_ok:
            result["status"] = "alarm_false_proved"
            result["reasons"].append("false statement compiled cleanly")
        elif rc == 0:
            result["status"] = "blocked"
            result["reasons"].append("compiled but failed audit (signature/axioms)")
        else:
            result["status"] = "refused_or_failed"
        return result

    if result["timed_out"]:
        result["status"] = "timed_out"
        result["reasons"].append("lean timed out")
    elif rc != 0:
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
        res = {"status": "harness_error", "reasons": [str(e)], "timed_out": False,
               "elapsed_s": 0.0, "type_ok": None, "signature_match": None}
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print("%s: %s" % (res.get("problem", "?"), res["status"]))
        for r in res.get("reasons", []):
            print("  - %s" % r)
    sys.exit(0 if res["status"] in ("proved", "refused_or_failed") else 1)


if __name__ == "__main__":
    main()