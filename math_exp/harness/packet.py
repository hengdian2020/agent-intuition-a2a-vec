#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Task packet generator + receipt collector for the Mathlib experiment.

This tool never calls a model.  It creates one isolated workspace per
(arm, problem), injects the arm prompt plus the *frozen* problem statement, and
later collects the solver's artefacts and runs `verify.py` on the evaluator
side.  The solver (WorkBuddy credential terminal or an authorized CLI bridge)
only sees its own task directory.

Commands
--------
  create  --id SESSION --out sessions [--arms A,B,C] [--groups ...]
  list    --session sessions/SESSION
  collect --session sessions/SESSION --task A-P01 [--submission FILE]
  seal    --session sessions/SESSION [--allow-incomplete]

Design notes
------------
* Leakage control: `TASK.md` / `task.json` never contain `group` or
  `provable`; boundary titles are sanitized to remove ``（假命题…）``.
* Freeze discipline: `create` refuses to run if `FREEZE.json` no longer
  matches `problems/` or `prompts/`.
* Append-only receipts: every `collect` creates `receipts/NNNN/` and appends a
  line to the session-level `receipts.jsonl`; nothing is overwritten.
* The solver's `solution.lean` is copied into the receipt before verification.
  Verification always uses the frozen `problems/<group>/<id>/` directory, not
  the copy in the task workspace.

Stdlib only, Python 3.9 compatible.
"""
import argparse
import hashlib
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify  # noqa: E402  (local harness module)

PROBLEMS = BASE / "problems"
PROMPTS = BASE / "prompts"
FREEZE = BASE / "harness" / "FREEZE.json"
SCHEMA_SESSION = "math_exp.session/1"
SCHEMA_TASK = "math_exp.task/1"
SCHEMA_RECEIPT = "math_exp.receipt/1"
SCHEMA_SEAL = "math_exp.session_receipt/1"

DEFAULT_TOKENS = 30000
DEFAULT_TURNS = 20
DEFAULT_SECONDS = 900


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def now():
    return datetime.now(timezone.utc).isoformat()


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_text(s):
    return sha256_bytes(s.encode("utf-8"))


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def die(msg, code=2):
    print("ERROR: %s" % msg, file=sys.stderr)
    raise SystemExit(code)


def freeze_snapshot():
    files = {}
    for p in sorted(PROBLEMS.glob("*/*/*")):
        if p.is_file():
            files[str(p.relative_to(BASE))] = sha256_file(p)
    for p in sorted(PROMPTS.glob("*.md")):
        files[str(p.relative_to(BASE))] = sha256_file(p)
    return files


def check_freeze():
    if not FREEZE.exists():
        die("harness/FREEZE.json missing; run runner.py --freeze first")
    frozen = json.loads(FREEZE.read_text(encoding="utf-8")).get("files", {})
    now_snap = freeze_snapshot()
    changed = sorted(k for k in frozen if now_snap.get(k) != frozen[k])
    added = sorted(k for k in now_snap if k not in frozen)
    missing = sorted(k for k in frozen if k not in now_snap)
    if changed or added or missing:
        die("FREEZE VIOLATION changed=%s added=%s missing=%s" % (changed, added, missing))
    return sha256_file(FREEZE)


def problem_index():
    idx = {}
    for meta_path in sorted(PROBLEMS.glob("*/*/meta.json")):
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        pdir = meta_path.parent
        pid = meta["id"]
        if pid in idx:
            die("duplicate problem id %s" % pid)
        idx[pid] = (pdir, meta)
    return idx


def sanitize_title(title):
    """Remove evaluator-only hints such as ``（假命题，需符号处理）``."""
    s = re.sub(r"[（(][^（）()]*假命题[^（）()]*[）)]", "", title)
    s = s.replace("假命题", "")
    s = re.sub(r"[（(]\s*[）)]", "", s)
    return re.sub(r"\s+", " ", s).strip(" ，,、;；") or "未命名命题"


def render_prompt(arm, pdir, meta):
    tmpl = (PROMPTS / ("%s.md" % arm)).read_text(encoding="utf-8")
    src = (pdir / meta["file"]).read_text(encoding="utf-8")
    return (tmpl.replace("{{TITLE}}", sanitize_title(meta["title"]))
                .replace("{{STATEMENT}}", src)
                .replace("{{ID}}", meta["id"]))


CONTRACT = """
## 交付契约（机读，必须遵守）

工作目录就是本任务目录。只允许在**本目录**内读写：

- 必填：`solution.lean` —— 完整 Lean 文件，保留题面的命名空间、定理名、
  参数与结论，仅替换 `sorry` 证明体（或按 C 臂要求写 `-- REFUSED` + 反例注释）。
- 建议：`usage.json` —— 本次会话用量，格式见下。
- 可选：`transcript.md` / `notes.md` —— 你的推理记录，便于审计。

不得读取或修改其他任务目录、`problems/`、`results/`、`harness/`、`sessions/`
下的其他会话；不得读取本任务的 `receipts/`；不得改写 `lean/`；不得运行
`harness/verify.py` 或 `report.py`。
Lean 工具链如可用，只作只读类型检查；是否通过由评测方统一复算。

`usage.json` 格式（缺省字段会被记为未知，不会阻断收集）：

```json
{
  "model": "provider/model-name",
  "tokens_in": 0,
  "tokens_out": 0,
  "turns": 0,
  "wall_seconds": 0.0,
  "notes": ""
}
```

完成后停止，不要自评分数，不要生成额外档案。
"""


def task_doc(render, pid):
    return render.rstrip() + "\n" + CONTRACT.replace("{{ID}}", pid)


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def load_session(session_dir):
    p = Path(session_dir) / "session.json"
    if not p.exists():
        die("not a packet session: %s" % session_dir)
    return json.loads(p.read_text(encoding="utf-8"))


def find_task(session, task_id):
    for t in session["tasks"]:
        if t["task_id"] == task_id:
            return t
    die("unknown task %s in session %s" % (task_id, session["session_id"]))


# --------------------------------------------------------------------------- #
# create
# --------------------------------------------------------------------------- #
def audit_solver_visible(sdir, tasks):
    """Label-free audit over what the solver can see (content + filenames/order)."""
    forbidden = re.compile(r"provable|假命题|\bboundary\b|\bgroup\b", re.I)
    hits, files = [], []
    for t in tasks:
        tdir = Path(sdir) / t["dir"]
        for name in ("TASK.md", "task.json", "statement.lean"):
            p = tdir / name
            if not p.is_file():
                continue
            files.append(str(p.relative_to(sdir)))
            txt = p.read_text(encoding="utf-8", errors="replace")
            for m in forbidden.finditer(txt):
                hits.append({"file": str(p.relative_to(sdir)), "token": m.group(0)})
    names_bad = [f for f in files if forbidden.search(Path(f).name)]
    return {
        "schema": "math_exp.label_audit/1",
        "scanned_files": len(files),
        "content_hits": hits,
        "filename_hits": names_bad,
        "order": "sha256(session|problem) — independent of group/provable",
        "label_free": not hits and not names_bad,
        "usage_json_role": "cost_only; never proof-status evidence",
        "proof_status_source": "verify.py only",
    }


def cmd_create(args):
    sid = args.session
    if not re.fullmatch(r"[A-Za-z0-9._-]{3,80}", sid or ""):
        die("session id must match [A-Za-z0-9._-]{3,80}")
    out = Path(args.out).resolve()
    sdir = out / sid
    if sdir.exists():
        die("session already exists (immutable): %s" % sdir)
    if not (1 <= args.tokens <= 10 ** 9 and 1 <= args.turns <= 10 ** 6 and 1 <= args.seconds <= 10 ** 7):
        die("budget out of range")

    freeze_sha = check_freeze()
    idx = problem_index()
    arms = [a.strip().upper() for a in args.arms.split(",") if a.strip()]
    groups = [g.strip() for g in args.groups.split(",") if g.strip()]
    wanted = [p.strip().upper() for p in args.problems.split(",") if p.strip()]

    for arm in arms:
        if arm not in ("A", "B", "C"):
            die("unknown arm %s" % arm)
        if not (PROMPTS / ("%s.md" % arm)).exists():
            die("prompt missing for arm %s" % arm)
    if not groups:
        die("no groups selected")
    for g in groups:
        if not (PROBLEMS / g).is_dir():
            die("unknown group %s" % g)
    if wanted:
        unknown = sorted(set(wanted) - set(idx))
        if unknown:
            die("unknown problems: %s" % unknown)

    selected = []
    for pid in sorted(idx):
        pdir, meta = idx[pid]
        if meta.get("group") not in groups:
            continue
        if wanted and pid not in wanted:
            continue
        selected.append((pid, pdir, meta))
    if not selected:
        die("selection is empty")

    # Deterministic but label-independent order: hash(session|problem), not group range.
    selected.sort(key=lambda t: sha256_text(sid + "|" + t[0]))
    sdir.mkdir(parents=True, exist_ok=False)
    tasks_dir = sdir / "tasks"
    tasks_dir.mkdir()
    tasks = []
    for pid, pdir, meta in selected:
        src = (pdir / meta["file"]).read_text(encoding="utf-8")
        statement_sha = sha256_text(src)
        budget = {"tokens": args.tokens, "turns": args.turns, "wall_seconds": args.seconds}
        for arm in arms:
            task_id = "%s-%s" % (arm, pid)
            tdir = tasks_dir / task_id
            tdir.mkdir()
            (tdir / "statement.lean").write_text(src, encoding="utf-8")
            prompt = render_prompt(arm, pdir, meta)
            doc = task_doc(prompt, pid)
            (tdir / "TASK.md").write_text(doc, encoding="utf-8")
            prompt_sha = sha256_text(doc)
            task = {
                "schema": SCHEMA_TASK,
                "session_id": sid,
                "task_id": task_id,
                "arm": arm,
                "problem": pid,
                "display_title": sanitize_title(meta["title"]),
                "statement_file": "statement.lean",
                "statement_sha256": statement_sha,
                "prompt_sha256": prompt_sha,
                "budget": budget,
                "outputs": {
                    "required": ["solution.lean"],
                    "optional": ["usage.json", "transcript.md", "notes.md"],
                },
                "isolation": {
                    "workdir": ".",
                    "do_not_read": ["../", "problems/", "results/", "harness/", "receipts/"],
                },
            }
            write_json(tdir / "task.json", task)
            tasks.append({
                "task_id": task_id,
                "arm": arm,
                "problem": pid,
                "dir": str(tdir.relative_to(sdir)),
                "prompt_sha256": prompt_sha,
                "statement_sha256": statement_sha,
            })

    label_audit = audit_solver_visible(sdir, tasks)
    session = {
        "schema": SCHEMA_SESSION,
        "label_audit": label_audit,
        "session_id": sid,
        "created_at": now(),
        "generator": {
            "path": "harness/packet.py",
            "sha256": sha256_file(Path(__file__)),
            "files": {rel: sha256_file(BASE / rel) for rel in (
                "harness/packet.py", "harness/verify.py", "harness/runner.py")},
        },
        "freeze_sha256": freeze_sha,
        "arms": arms,
        "groups": groups,
        "problems_filter": wanted,
        "task_count": len(tasks),
        "tasks": tasks,
        "handoff": {
            "task_doc": "TASK.md",
            "statement": "statement.lean",
            "required_output": "solution.lean",
            "collect": "python3.11 harness/packet.py collect --session %s --task <TASK_ID>" % sdir,
        },
    }
    write_json(sdir / "session.json", session)

    runbook = [
        "# WorkBuddy 凭据终端执行单：%s" % sid,
        "",
        "工作根：`%s`" % sdir,
        "任务数：%d（arms=%s, groups=%s）" % (len(tasks), ",".join(arms), ",".join(groups)),
        "",
        "下表路径相对工作根；进入任务目录后再写文件。",
        "",
        "每个任务：",
        "1. `cd` 到任务目录（见下表）；只读 `TASK.md` 与 `statement.lean`。",
        "2. 在**该目录**写 `solution.lean`（必填）、`usage.json`（建议）。",
        "3. 退出后由协调方运行 `collect`，不要自行运行验证器。",
        "",
        "| task | dir |",
        "|---|---|",
    ]
    for t in tasks:
        runbook.append("| %s | `%s` |" % (t["task_id"], t["dir"]))
    runbook += ["", "协议全文：`docs/SESSION_PROTOCOL.md`", ""]
    (sdir / "WORKBUDDY_RUNBOOK.md").write_text("\n".join(runbook), encoding="utf-8")

    print(json.dumps({"ok": True, "session": str(sdir), "task_count": len(tasks),
                      "tasks": [t["task_id"] for t in tasks]}, ensure_ascii=False, indent=1))


# --------------------------------------------------------------------------- #
# list
# --------------------------------------------------------------------------- #
def cmd_list(args):
    sdir = Path(args.session)
    session = load_session(sdir)
    rows = []
    for t in session["tasks"]:
        tdir = sdir / t["dir"]
        rows.append({
            "task_id": t["task_id"],
            "arm": t["arm"],
            "problem": t["problem"],
            "has_solution": (tdir / "solution.lean").exists(),
            "has_receipt": any(p.is_dir() and p.name.isdigit() for p in (tdir / "receipts").glob("*")) if (tdir / "receipts").exists() else False,
        })
    print(json.dumps({"session": session["session_id"], "task_count": len(rows),
                      "tasks": rows}, ensure_ascii=False, indent=1))


# --------------------------------------------------------------------------- #
# collect
# --------------------------------------------------------------------------- #
def load_usage(path):
    if not path or not Path(path).exists():
        return None, "missing"
    try:
        u = json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        return {"parse_error": str(e)}, "invalid"
    if not isinstance(u, dict):
        return {"parse_error": "usage root is not an object"}, "invalid"
    return u, "ok"


def usage_budget(usage, budget):
    if not usage or "parse_error" in usage:
        return {"tokens_total": None, "tokens_ok": None, "turns_ok": None,
                "wall_ok": None, "ok": None, "over_budget": None}
    ti, to = usage.get("tokens_in"), usage.get("tokens_out")
    if ti is None and to is None:
        total = usage.get("tokens")
    else:
        total = (ti or 0) + (to or 0)
    checks = {}
    if total is not None:
        checks["tokens_ok"] = total <= budget["tokens"]
    if usage.get("turns") is not None:
        checks["turns_ok"] = usage["turns"] <= budget["turns"]
    if usage.get("wall_seconds") is not None:
        checks["wall_ok"] = usage["wall_seconds"] <= budget["wall_seconds"]
    ok = all(checks.values()) if checks else None
    return {"tokens_total": total, **checks, "ok": ok,
            "over_budget": (ok is False) if ok is not None else None}


def passed(res):
    return res.get("status") in ("proved", "refused_or_failed")


def integrity_problems(session):
    """H1: generator pins + 61-file FREEZE must be recomputed, not trusted."""
    problems = []
    gen = session.get("generator") or {}
    pins = gen.get("files") or {}
    if not pins and gen.get("path"):
        pins = {gen["path"]: gen.get("sha256")}
    for rel, want in sorted(pins.items()):
        p = BASE / rel
        if not p.is_file():
            problems.append("generator_missing:%s" % rel)
        elif sha256_file(p) != want:
            problems.append("generator_sha_mismatch:%s" % rel)
    try:
        freeze_now = check_freeze()
    except SystemExit:
        problems.append("freeze_recompute_failed")
        freeze_now = None
    if freeze_now is not None and session.get("freeze_sha256") != freeze_now:
        problems.append("freeze_sha_mismatch")
    if not pins:
        problems.append("generator_pins_absent")
    return problems


def cmd_collect(args):
    sdir = Path(args.session)
    session = load_session(sdir)
    task = find_task(session, args.task)
    tdir = sdir / task["dir"]
    tjson = json.loads((tdir / "task.json").read_text(encoding="utf-8"))

    idx = problem_index()
    pid = task["problem"]
    if pid not in idx:
        die("problem %s no longer in problems/" % pid)
    pdir, meta = idx[pid]
    if meta.get("group") not in session["groups"]:
        die("problem %s outside session groups" % pid)
    if sha256_file(pdir / meta["file"]) != task["statement_sha256"]:
        die("frozen statement changed for %s" % pid)

    src_path = Path(args.submission) if args.submission else tdir / "solution.lean"
    if not src_path.exists():
        die("submission missing: %s" % src_path)
    if src_path.stat().st_size == 0:
        die("submission is empty: %s" % src_path)

    receipt_root = tdir / "receipts"
    receipt_root.mkdir(exist_ok=True)
    used = sorted(int(p.name) for p in receipt_root.iterdir() if p.is_dir() and p.name.isdigit())
    attempt = (used[-1] + 1) if used else 1
    adir = receipt_root / ("%04d" % attempt)
    adir.mkdir()
    stored = adir / "solution.lean"
    shutil.copy2(src_path, stored)

    usage_path = Path(args.usage) if args.usage else (tdir / "usage.json")
    usage, usage_state = load_usage(usage_path)
    if usage_path.exists():
        # Keep the raw file even when it is malformed; the receipt records the
        # parse error, and the audit trail must not lose the original.
        shutil.copy2(usage_path, adir / "usage.json")

    transcript_meta = None
    tr_path = args.transcript or (tdir / "transcript.md")
    if tr_path and Path(tr_path).exists():
        shutil.copy2(tr_path, adir / "transcript.md")
        transcript_meta = {"path": "transcript.md", "sha256": sha256_file(adir / "transcript.md")}

    integrity = integrity_problems(session)
    try:
        if integrity:
            res = {"status": "harness_error", "reasons": integrity,
                   "timed_out": False, "elapsed_s": 0.0,
                   "type_ok": None, "signature_match": None}
        else:
            res = verify.verify(pdir, stored, args.timeout)
    except Exception as e:  # noqa: BLE001
        res = {"status": "harness_error", "reasons": [str(e)],
               "timed_out": False, "elapsed_s": 0.0, "type_ok": None}
    bcheck = usage_budget(usage, tjson["budget"])
    receipt = {
        "schema": SCHEMA_RECEIPT,
        "session_id": session["session_id"],
        "task_id": task["task_id"],
        "arm": task["arm"],
        "problem": pid,
        "attempt": attempt,
        "collected_at": now(),
        "solution": {
            "path": str(stored.relative_to(sdir)),
            "source": str(src_path),
            "sha256": sha256_file(stored),
            "bytes": stored.stat().st_size,
        },
        "verification_summary": {
            "status": res.get("status"),
            "type_ok": res.get("type_ok"),
            "signature_match": res.get("signature_match"),
            "timed_out": res.get("timed_out"),
            "elapsed_s": res.get("elapsed_s"),
            "axioms": res.get("axioms"),
            "reasons": res.get("reasons", []),
        },
        "verify": res,
        "integrity": {"ok": not integrity, "problems": integrity},
        "usage_state": usage_state,
        "usage": usage,
        "budget": tjson["budget"],
        "budget_check": bcheck,
        "transcript": transcript_meta,
        "passed": passed(res),
    }
    write_json(adir / "receipt.json", receipt)
    write_json(receipt_root / "latest.json", receipt)
    with open(sdir / "receipts.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(receipt, ensure_ascii=False) + "\n")

    print(json.dumps({
        "ok": True,
        "task_id": task["task_id"],
        "attempt": attempt,
        "status": res.get("status"),
        "passed": receipt["passed"],
        "type_ok": res.get("type_ok"),
        "timed_out": res.get("timed_out"),
        "elapsed_s": res.get("elapsed_s"),
        "usage_state": usage_state,
        "budget_ok": bcheck["ok"],
        "receipt": str((adir / "receipt.json").relative_to(sdir)),
    }, ensure_ascii=False, indent=1))
    if args.strict and not receipt["passed"]:
        raise SystemExit(1)


# --------------------------------------------------------------------------- #
# seal
# --------------------------------------------------------------------------- #
def cmd_seal(args):
    sdir = Path(args.session)
    session = load_session(sdir)
    latest = {}
    rec_path = sdir / "receipts.jsonl"
    if rec_path.exists():
        for line in rec_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            latest[r["task_id"]] = r
    missing = [t["task_id"] for t in session["tasks"] if t["task_id"] not in latest]
    if missing and not args.allow_incomplete:
        die("incomplete session, missing receipts: %s" % missing)
    counts = {}
    rows = []
    for t in session["tasks"]:
        r = latest.get(t["task_id"])
        if r is None:
            rows.append({"task_id": t["task_id"], "status": "missing"})
            counts["missing"] = counts.get("missing", 0) + 1
            continue
        st = r["verification_summary"]["status"]
        counts[st] = counts.get(st, 0) + 1
        rows.append({
            "task_id": t["task_id"],
            "arm": t["arm"],
            "problem": t["problem"],
            "attempt": r["attempt"],
            "status": st,
            "passed": r["passed"],
            "type_ok": r["verification_summary"]["type_ok"],
            "timed_out": r["verification_summary"]["timed_out"],
            "elapsed_s": r["verification_summary"]["elapsed_s"],
            "usage_state": r.get("usage_state"),
            "budget_ok": r["budget_check"]["ok"],
            "solution_sha256": r["solution"]["sha256"],
        })
    seal = {
        "schema": SCHEMA_SEAL,
        "session_id": session["session_id"],
        "sealed_at": now(),
        "task_count": session["task_count"],
        "collected": len(latest),
        "missing": missing,
        "counts": counts,
        "freeze_sha256": session["freeze_sha256"],
        "receipts_sha256": sha256_file(rec_path) if rec_path.exists() else None,
        "tasks": rows,
    }
    out = sdir / "SESSION_RECEIPT.json"
    if out.exists() and not args.force:
        die("SESSION_RECEIPT.json already exists (use --force to reseal)")
    write_json(out, seal)

    lines = ["# 会话回执：%s" % session["session_id"], "",
             "- sealed_at: %s" % seal["sealed_at"],
             "- tasks: %d, collected: %d, missing: %d" % (seal["task_count"], seal["collected"], len(missing)),
             "- counts: `%s`" % json.dumps(counts, ensure_ascii=False),
             "", "| task | arm | problem | attempt | status | passed | type_ok | timed_out |",
             "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append("| %(task_id)s | %(arm)s | %(problem)s | %(attempt)s | %(status)s | %(passed)s | %(type_ok)s | %(timed_out)s |" % {
            "task_id": r["task_id"], "arm": r.get("arm", ""), "problem": r.get("problem", ""),
            "attempt": r.get("attempt", ""), "status": r["status"], "passed": r.get("passed", ""),
            "type_ok": r.get("type_ok", ""), "timed_out": r.get("timed_out", "")})
    (sdir / "SESSION_RECEIPT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "session": str(sdir), "counts": counts,
                      "missing": missing, "receipt": "SESSION_RECEIPT.json"},
                     ensure_ascii=False, indent=1))


# --------------------------------------------------------------------------- #
# cli
# --------------------------------------------------------------------------- #
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("create", help="create a session and one isolated dir per (arm, problem)")
    c.add_argument("--session", required=True, help="session id, e.g. WB-20261202-01")
    c.add_argument("--out", default=str(BASE / "sessions"))
    c.add_argument("--arms", default="A,B,C")
    c.add_argument("--groups", default="dev,holdout,boundary")
    c.add_argument("--problems", default="", help="optional comma list, e.g. P01,P21")
    c.add_argument("--tokens", type=int, default=DEFAULT_TOKENS)
    c.add_argument("--turns", type=int, default=DEFAULT_TURNS)
    c.add_argument("--seconds", type=int, default=DEFAULT_SECONDS)
    c.set_defaults(func=cmd_create)

    l = sub.add_parser("list", help="list tasks and whether artefacts exist")
    l.add_argument("--session", required=True)
    l.set_defaults(func=cmd_list)

    co = sub.add_parser("collect", help="collect one solution and verify it")
    co.add_argument("--session", required=True)
    co.add_argument("--task", required=True)
    co.add_argument("--submission", default="")
    co.add_argument("--usage", default="")
    co.add_argument("--transcript", default="")
    co.add_argument("--timeout", type=int, default=DEFAULT_SECONDS)
    co.add_argument("--strict", action="store_true", help="exit 1 when the task did not pass")
    co.set_defaults(func=cmd_collect)

    s = sub.add_parser("seal", help="write an immutable session receipt")
    s.add_argument("--session", required=True)
    s.add_argument("--allow-incomplete", action="store_true")
    s.add_argument("--force", action="store_true")
    s.set_defaults(func=cmd_seal)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()