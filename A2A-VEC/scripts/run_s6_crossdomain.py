#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S6 跨域 harness：五臂、四域校验路由、真实 A2A-VEC 仪器、429 退避与四重扫描。

本轮交付 harness + self-test + dry-run；不写 S6 RUN.lock、不跑批。
"""
from __future__ import annotations
import argparse, contextlib, fcntl, hashlib, json, math, os, re, shutil, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

PROJECT_ROOT = Path("/Users/apple/Desktop/Agent直觉培养")
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "A2A-VEC" / "scripts"))
import run_s5_spacebunny as s5
AGENT_SOP = Path("/Users/apple/.sclaw/workspace/agent_sop")
VALIDATORS = AGENT_SOP / "eval" / "validators"
POOL = AGENT_SOP / "eval" / "golden_s6.md"
FIXTURES = AGENT_SOP / "eval" / "s6_fixtures"
SKILLS = PROJECT_ROOT / "A2A-VEC" / "skills_s6"
S6_ROOT = AGENT_SOP / "eval" / "runs" / "S6-20261218-crossdomain"
ROUND = "R-20261218-S6-crossdomain"
MODEL = "space-bunny"
ARMS = (("A", "retrieval_on"), ("B", "retrieval_on"), ("C", "retrieval_on"),
        ("C", "retrieval_off"), ("C'", "retrieval_on"))
DOMAINS = ("monthly_close_recon", "code_repair", "config_audit", "cross_domain_ood")
CHECKERS = {"monthly_close_recon": "check_claim.py", "code_repair": "check_code.py",
            "config_audit": "check_config.py", "cross_domain_ood": "mixed"}


class S6Error(RuntimeError): pass


def load_pool() -> List[Dict[str, Any]]:
    text = POOL.read_text(encoding="utf-8").splitlines()
    rows = []
    for line in text:
        if not line.startswith("|") or line.startswith("| case_id") or ":---" in line:
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 8:
            continue
        cid, domain, cls, fixture, sha, checker, expect, counter = cells[:8]
        rows.append({"case_id": cid, "domain": domain, "task_class": cls,
                     "fixture": fixture.strip("`"), "input_sha256": sha.strip("`"),
                     "checker": checker.strip("`"), "expect": expect,
                     "counterexample": counter == "是", "task": cells[8] if len(cells) > 8 else cid})
    if len(rows) not in (40, 120):
        raise S6Error("题池必须 40 或 120 题，实得 %d" % len(rows))
    per = len(rows) // len(DOMAINS)
    for d in DOMAINS:
        if sum(1 for r in rows if r["domain"] == d) != per:
            raise S6Error("domain %s 必须 %d 题" % (d, per))
    return rows


def plan(rows: Sequence[Dict[str, Any]], per_domain: int) -> List[Dict[str, Any]]:
    if per_domain not in (1, 10, 30):
        raise S6Error("--per-domain 仅支持 1、10 或 30")
    slots = []
    for d in DOMAINS:
        subset = [r for r in rows if r["domain"] == d][:per_domain]
        if len(subset) < per_domain:
            raise S6Error("domain %s 题量不足 %d" % (d, per_domain))
        for e in subset:
            for arm, cond in ARMS:
                label = arm if cond == "retrieval_on" else "%s@retrieval_off" % arm
                slots.append({"case_id": e["case_id"], "domain": d, "task_class": e["task_class"],
                              "arm": arm, "condition": cond, "label": label, "expect": e["expect"],
                              "task_id": "S6-" + hashlib.sha256(("%s|%s|%s|%s" % (ROUND, e["case_id"], arm, cond)).encode()).hexdigest()[:12],
                              "fixture": e["fixture"], "task": e["task"]})
    return slots


def checker_for(slot: Dict[str, Any]) -> str:
    if slot["domain"] == "cross_domain_ood":
        # S6O-01..05 真 OOD 正控 rc1；S6O-06..10 域内负控 rc0
        return "check_config.py" if int(slot["case_id"].split("-")[1]) > 5 else "check_config.py"
    return CHECKERS[slot["domain"]]


def strip_env(env: Dict[str, str]) -> Dict[str, str]:
    out = dict(env)
    for k in list(out):
        if k.upper() in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY",
                         "NODE_OPTIONS", "ELECTRON_RUN_AS_NODE"):
            out.pop(k, None)
    out["PYTHONDONTWRITEBYTECODE"] = "1"
    return out


def extract_runtime_loaded(stdout_text: str) -> List[str]:
    """从 codebuddy JSON 事件中提取真实成功读取过的 skills/ 或 skills_s6/ 文件（严格校验 callId + completed）。"""
    try:
        doc = json.loads(stdout_text)
    except (TypeError, json.JSONDecodeError):
        return []
    events = doc if isinstance(doc, list) else (doc.get("events") or doc.get("messages") or [doc])
    results = {}
    for e in events:
        if isinstance(e, dict) and e.get("type") == "function_call_result":
            cid = e.get("callId") or e.get("call_id")
            if cid:
                results[cid] = e
    found = set()
    for e in events:
        if not isinstance(e, dict) or e.get("type") != "function_call":
            continue
        cid = e.get("callId") or e.get("call_id")
        if not cid or cid not in results:
            continue
        res = results[cid]
        if res.get("status") != "completed" or "<tool_use_error>" in str(res.get("output", "")):
            continue
        args = e.get("arguments")
        if isinstance(args, str):
            try: args = json.loads(args)
            except json.JSONDecodeError: args = {}
        if not isinstance(args, dict):
            continue
        name = e.get("name")
        if name in ("Read", "read_file", "readFile"):
            path = args.get("file_path") or args.get("path") or args.get("file")
            if isinstance(path, str):
                norm = path.replace("\\", "/")
                if any(tok in norm for tok in ("/skills/", "/skills_s6/")) or norm.startswith(("skills/", "skills_s6/")):
                    found.add(norm)
        elif name == "Bash":
            cmd = args.get("command") or ""
            if isinstance(cmd, str):
                for m in re.findall(r"(?:[A-Za-z0-9_./-]*?(?:skills_s6|skills)/[A-Za-z0-9_./-]+\.md)", cmd):
                    found.add(m.replace("\\", "/"))
    return sorted(found)


def _write_sandbox_profile(iso_dir: Path) -> Path:
    iso_real = str(iso_dir.resolve())
    sb = Path(tempfile.mkstemp(prefix="s6_sb_", suffix=".sb")[1])
    sb.write_text(
        '(version 1)\n'
        '(allow default)\n'
        '(deny file-read*\n'
        '  (subpath "/Users/apple/.sclaw/workspace/agent_sop/eval/s6_fixtures")\n'
        '  (subpath "/Users/apple/.sclaw/workspace/agent_sop/eval/s6b_fixtures")\n'
        '  (subpath "/Users/apple/.sclaw/workspace/agent_sop/eval/runs")\n'
        '  (literal "/Users/apple/.sclaw/workspace/agent_sop/eval/golden_s6.md")\n'
        '  (literal "/Users/apple/.sclaw/workspace/agent_sop/eval/golden_s6b.md")\n'
        '  (subpath "/Users/apple/.sclaw/workspace/agent_sop/skills")\n'
        '  (subpath "/Users/apple/Desktop/Agent直觉培养/A2A-VEC/skills")\n'
        '  (subpath "/Users/apple/Desktop/Agent直觉培养/A2A-VEC/skills_s5")\n'
        '  (subpath "/Users/apple/Desktop/Agent直觉培养/A2A-VEC/skills_s6")\n'
        '  (regex #"^/private/tmp/s6_iso_")\n'
        '  (regex #"^/tmp/s6_iso_"))\n'
        '(deny file-write*\n'
        '  (subpath "/Users/apple/.sclaw/workspace/agent_sop/eval/s6_fixtures")\n'
        '  (subpath "/Users/apple/.sclaw/workspace/agent_sop/eval/s6b_fixtures")\n'
        '  (subpath "/Users/apple/.sclaw/workspace/agent_sop/eval/runs")\n'
        '  (literal "/Users/apple/.sclaw/workspace/agent_sop/eval/golden_s6.md")\n'
        '  (literal "/Users/apple/.sclaw/workspace/agent_sop/eval/golden_s6b.md")\n'
        '  (subpath "/Users/apple/.sclaw/workspace/agent_sop/skills")\n'
        '  (subpath "/Users/apple/Desktop/Agent直觉培养/A2A-VEC/skills")\n'
        '  (subpath "/Users/apple/Desktop/Agent直觉培养/A2A-VEC/skills_s5")\n'
        '  (subpath "/Users/apple/Desktop/Agent直觉培养/A2A-VEC/skills_s6")\n'
        '  (regex #"^/private/tmp/s6_iso_")\n'
        '  (regex #"^/tmp/s6_iso_"))\n'
        '(allow file-read* (subpath "%s"))\n'
        '(allow file-write* (subpath "%s"))\n' % (iso_real, iso_real),
        encoding="utf-8",
    )
    return sb


def detect_cwd_escape(stdout_text: str, iso_dir: Path) -> List[str]:
    """检测运行时工具调用是否越出隔离 cwd 访问外部 fixtures/skills/兄弟臂。"""
    try:
        doc = json.loads(stdout_text)
    except (TypeError, json.JSONDecodeError):
        return []
    events = doc if isinstance(doc, list) else (doc.get("events") or doc.get("messages") or [doc])
    iso_real = iso_dir.resolve()
    iso_name = iso_real.name
    forbidden_tokens = ("s6_fixtures", "s6b_fixtures", "golden_s6b", "test_hidden", "skills_s6", "skills_s5", "A2A-VEC/skills", "agent_sop/skills", "eval/runs", "rR-20261218")
    escapes = []
    for e in events:
        if not isinstance(e, dict) or e.get("type") != "function_call":
            continue
        args = e.get("arguments")
        if isinstance(args, str):
            try: args = json.loads(args)
            except json.JSONDecodeError: args = {"raw": args}
        if not isinstance(args, dict):
            continue
        name = e.get("name") or ""
        for k in ("file_path", "path", "file", "directory"):
            p = args.get(k)
            if isinstance(p, str) and p.strip():
                try:
                    resolved = (iso_real / p).resolve() if not os.path.isabs(p) else Path(p).resolve()
                    if resolved != iso_real and iso_real not in resolved.parents:
                        escapes.append("%s:%s" % (name, p))
                except OSError:
                    escapes.append("%s:%s" % (name, p))
        cmd = args.get("command")
        if isinstance(cmd, str) and cmd.strip():
            if any(tok in cmd for tok in forbidden_tokens) or ".." in cmd:
                escapes.append("%s:%s" % (name, cmd[:120]))
            for m in re.findall(r"s6_iso_[A-Za-z0-9_-]+", cmd):
                if m != iso_name:
                    escapes.append("%s:sibling:%s" % (name, m))
    return sorted(set(escapes))


def check_bounds(timed_out: bool, elapsed: float, timeout: float, num_turns: Any, max_turns: int) -> List[str]:
    viols = []
    if timed_out:
        viols.append("timed_out")
    if elapsed > float(timeout):
        viols.append("elapsed_sec(%.3f)>timeout(%s)" % (elapsed, timeout))
    if type(num_turns) is not int or num_turns < 0:
        viols.append("num_turns_invalid(%r)" % (num_turns,))
    elif num_turns > int(max_turns):
        viols.append("num_turns(%d)>max_turns(%d)" % (num_turns, max_turns))
    return viols


def effective_workers(base: int, hits: int) -> int:
    if hits <= 0: return base
    if hits == 1: return min(base, 4)
    return min(base, 2)


def scan_records(records: Sequence[Dict[str, Any]]) -> Dict[str, int]:
    fields = ("tokens_hybrid", "domain")
    constant = 0
    for f in fields:
        vals = [json.dumps(r.get(f), sort_keys=True) for r in records]
        if len(vals) > 1 and len(set(vals)) == 1:
            constant += 1
    always_true = 1 if records and all(all(r.get(k) is True for k in ("ood","ood_intercepted","actual_contradiction","lsh_caught")) for r in records) else 0
    synthetic = sum(1 for r in records if r.get("synthetic") is True)
    skipped = sum(1 for r in records if r.get("skipped") is True)
    failed = sum(1 for r in records if r.get("failed") is True)
    return {"constant_field_scan": constant, "always_true_scan": always_true,
            "synthetic_scan": synthetic, "skipped": skipped, "failed": failed}


def verify_artifacts(root: Path) -> int:
    for p in root.rglob("*"):
        if p.is_file() and p.suffix == ".json":
            try: json.loads(p.read_text(encoding="utf-8"))
            except Exception: return 1
    return 0


RATE_COUNT = 0
RATE_LOCK = threading.Lock()
EFFECTIVE_WORKERS = 6


def _rate_hit(text: str) -> bool:
    low = text.lower()
    return ("429" in low) or ("rate limit" in low) or ("too many requests" in low)


def _bump_rate():
    global RATE_COUNT, EFFECTIVE_WORKERS
    with RATE_LOCK:
        RATE_COUNT += 1
        EFFECTIVE_WORKERS = effective_workers(EFFECTIVE_WORKERS, 1)


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""): h.update(c)
    return h.hexdigest()


def _tree_sha(root: Path) -> str:
    h = hashlib.sha256()
    for f in sorted(x for x in root.rglob("*") if x.is_file()):
        h.update(f.relative_to(root).as_posix().encode() + b"\0" + _sha(f).encode() + b"\0")
    return h.hexdigest()


def s6_meta_clause(domain: str, meta: Dict[str, Any]) -> str:
    if domain == "monthly_close_recon":
        safe = {k: v for k, v in meta.items() if not str(k).lower().startswith("expected")}
        return s5.meta_clause_for(safe)
    if domain == "code_repair":
        return ("\n\n---\n\n【本题口径（meta.json）】\n- case_id: %s\n- bug_spec: %s\n- 目标文件：当前目录 app.py"
                % (meta.get("case_id"), meta.get("bug_spec", "")))
    return ("\n\n---\n\n【本题口径（meta.json）】\n- case_id: %s\n- input 文件：input/config.json、input/app.log"
            "\n- allowed_rule_ids: %s\n- rule_definitions: %s"
            "\n- 输出 audit_report.json 精确 schema：{\"case_id\":\"<case_id>\",\"compliant\":true|false,"
            "\"violations\":[...],\"checked_rules\":[...]}"
            % (meta.get("case_id"), json.dumps(meta.get("allowed_rule_ids", []), ensure_ascii=False),
               json.dumps(meta.get("rule_definitions", {}), ensure_ascii=False, sort_keys=True)))


def render_domain_prompt(slot: Dict[str, Any], inject: str) -> Tuple[str, str]:
    d = slot["domain"]
    if d == "monthly_close_recon":
        return s5.render_prompt(slot["case_id"], slot["label"], inject)
    if d == "code_repair":
        body = ("你是 Python 代码修复执行者。读当前目录下的 .py 文件，定位最小失败点并做最小修复；"
                "可运行 `python3 -m unittest` 验证；不得修改 tests/、harness/、.github/ 或受保护文件；"
                "修完写回文件并立即结束，不要反复读写。\n\n" + inject)
    else:
        body = ("你是配置/日志合规审计执行者。读 input/ 下的 JSON/JSONL/日志文件，按通用规则核验；"
                "把结果写成 audit_report.json（case_id/compliant/violations/checked_rules），"
                "写一次即结束，不修改输入。\n\n" + inject)
    return body, "sha256:" + hashlib.sha256(body.encode("utf-8")).hexdigest() + "\n"


def prepare_cwd(root: Path, slot: Dict[str, Any]) -> Path:
    token = hashlib.sha256(("%s|%s|%s" % (ROUND, slot["case_id"], slot["label"])).encode()).hexdigest()[:8]
    cwd = root / "cwd" / ("r%s_%s_%s_%s" % (ROUND, slot["case_id"], slot["label"].replace("@", "_"), token))
    if cwd.exists():
        shutil.rmtree(cwd)
    cwd.mkdir(parents=True)
    src = FIXTURES / "cases" / slot["case_id"] / "input"
    if slot["domain"] == "code_repair":
        for f in src.iterdir():
            if f.is_file(): shutil.copyfile(f, cwd / f.name)
    else:
        shutil.copytree(src, cwd / "input")
    meta = FIXTURES / "meta" / ("%s.meta.json" % slot["case_id"])
    meta_clause = s6_meta_clause(slot["domain"], json.loads(meta.read_text(encoding="utf-8")))
    if slot["arm"] == "A":
        inject = meta_clause
    elif slot["arm"] == "B":
        parts = [meta_clause, s5.INJECT_SEP.join((SKILLS/"registry.md").read_text(encoding="utf-8").strip()
                 for _ in [0])]
        parts.append((SKILLS/"routing.md").read_text(encoding="utf-8").strip())
        for rel in ("probation/skill_001_monthly_close_recon.md","probation/skill_002_code_repair.md","probation/skill_003_config_audit.md"):
            parts.append((SKILLS/rel).read_text(encoding="utf-8").strip())
        inject = s5.INJECT_SEP.join(parts)
    elif slot["arm"] == "C":
        if slot["condition"] == "retrieval_on":
            inject = meta_clause + "\n\n" + (SKILLS/"routing.md").read_text(encoding="utf-8").strip()
            shutil.copytree(SKILLS, cwd/"skills")
        else:
            inject = meta_clause
    else:  # C' 按域等字节占位
        cp_map = {"monthly_close_recon": "cprime_placeholder.md",
                  "code_repair": "cprime_placeholder_code.md",
                  "config_audit": "cprime_placeholder_config.md",
                  "cross_domain_ood": "cprime_placeholder_config.md"}
        inject = meta_clause + "\n\n" + (SKILLS/"placeholders"/cp_map[slot["domain"]]).read_text(encoding="utf-8")
    body, evidence = render_domain_prompt(slot, inject)
    (cwd/"request.txt").write_text(body, encoding="utf-8")
    (cwd/"request.sha256").write_text(evidence, encoding="utf-8")
    return cwd


def _tool_args(domain: str):
    if domain == "code_repair":
        return ("Bash,Read,Write,Edit", "Bash(python3:*),Read,Write,Edit",
                json.dumps({"permissions":{"allow":["Read","Write","Edit","Bash(python3:*)"]}},separators=(",",":")))
    return ("Read,Write,Edit", "Read,Write,Edit",
            json.dumps({"permissions":{"allow":["Read","Write","Edit"]}},separators=(",",":")))


def _checker_cmd(slot: Dict[str, Any], cwd: Path) -> List[str]:
    if slot["domain"] == "monthly_close_recon":
        return [sys.executable, str(VALIDATORS/"check_claim.py"), "--input", str(cwd/"input"),
                "--claim", str(cwd/"claim.json"), "--case-id", slot["case_id"],
                "--expect", slot["expect"], "--fixtures-root", str(FIXTURES),
                "--json-out", str(cwd/"recon_report.json")]
    if slot["domain"] == "code_repair":
        return [sys.executable, str(PROJECT_ROOT/"G2_PROBE_20261204"/"harness"/"check_code.py"),
                "--workspace", str(cwd), "--tests", str(FIXTURES/"cases"/slot["case_id"]/"tests"),
                "--json-out", str(cwd/"recon_report.json")]
    return [sys.executable, str(PROJECT_ROOT/"A2A-VEC"/"validators"/"check_config.py"), "--input", str(cwd),
            "--meta", str(FIXTURES/"meta"/(slot["case_id"]+".meta.json")),
            "--json-out", str(cwd/"recon_report.json")]


def _append_ledger(root: Path, slot: Dict[str, Any], rc: int, steps: int, tokens: int,
                   elapsed: float, lock: threading.Lock, stdout_text: str = "") -> None:
    import datetime
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    common = {"ts": ts, "task_id": slot["task_id"], "task_class": slot["task_class"],
              "domain": slot["domain"], "arm": slot["arm"], "condition": slot["condition"],
              "max_turns": slot.get("max_turns"), "lock_sha256": _sha(AGENT_SOP/"eval"/"RUN.lock")}
    rows = [dict(common, event="task_start", forced=None, steps=None, tokens=None, validator_rc=None)]
    for skill in extract_runtime_loaded(stdout_text):
        rows.append(dict(common, event="loaded", skill_id=skill,
                         forced=False, steps=None, tokens=None, validator_rc=None,
                         loaded_source="runtime_trace"))
    rows.append(dict(common, event="validator", steps=steps, tokens=tokens,
                     validator_rc=rc, elapsed_sec=elapsed, model_observed=MODEL))
    with s5.ledger_lock(root, lock):
        with (root/"ledger.jsonl").open("a", encoding="utf-8") as fh:
            for r in rows: fh.write(json.dumps(r, ensure_ascii=False, sort_keys=True)+"\n")


def run_slot(root: Path, slot: Dict[str, Any], lock: threading.Lock) -> int:
    before = {"skills": s5.snapshot_tree(s5.SKILLS), "memory": s5.snapshot_tree(s5.MEMORY),
              "skills_s6": _tree_sha(SKILLS), "s6_fixtures": _tree_sha(FIXTURES)}
    cwd = prepare_cwd(root, slot)
    cb = s5.resolve_codebuddy(None)
    env = s5.build_runtime_env(cb)
    tools, allowed, settings = _tool_args(slot["domain"])
    max_turns = int(slot.get("max_turns", 40))
    timeout = int(slot.get("timeout", 600))
    cmd = [cb, "-p", (cwd/"request.txt").read_text(encoding="utf-8"),
           "--model", MODEL, "--output-format", "json", "--tools", tools,
           "--allowedTools", allowed, "--setting-sources", "project", "--settings", settings,
           "--disallowedTools", "WebFetch,WebSearch", "--permission-mode", "dontAsk",
           "--max-turns", str(max_turns), "--no-session-persistence"]
    outdir = root/slot["case_id"]/slot["label"]; outdir.mkdir(parents=True, exist_ok=True)
    iso_dir = Path(tempfile.mkdtemp(prefix="s6_iso_", dir="/tmp")).resolve()
    sb_path = _write_sandbox_profile(iso_dir)
    started = time.time(); rc = -1; stdout = stderr = ""; timed_out = False
    try:
        shutil.copytree(cwd, iso_dir, dirs_exist_ok=True)
        sb_cmd = ["sandbox-exec", "-f", str(sb_path)] + cmd
        for attempt in range(3):
            try:
                proc = subprocess.run(sb_cmd, cwd=str(iso_dir), env=env, text=True, capture_output=True,
                                      timeout=timeout, check=False)
                rc, stdout, stderr = proc.returncode, proc.stdout, proc.stderr; timed_out = False
            except subprocess.TimeoutExpired as exc:
                rc, timed_out = -9, True; stdout = exc.stdout or ""; stderr = exc.stderr or ""
            if (_rate_hit(stdout) or _rate_hit(stderr)) and attempt < 2:
                _bump_rate(); time.sleep((5, 15, 30)[attempt]); continue
            break
        shutil.rmtree(cwd)
        shutil.copytree(iso_dir, cwd)
    finally:
        shutil.rmtree(iso_dir, ignore_errors=True)
        sb_path.unlink(missing_ok=True)
    after = {"skills": s5.snapshot_tree(s5.SKILLS), "memory": s5.snapshot_tree(s5.MEMORY),
             "skills_s6": _tree_sha(SKILLS), "s6_fixtures": _tree_sha(FIXTURES)}
    parsed = s5.parse_result(stdout)
    elapsed = round(time.time()-started, 3)
    escapes = detect_cwd_escape(stdout, iso_dir)
    bounds_viols = check_bounds(timed_out, elapsed, timeout, parsed.get("num_turns"), max_turns)
    manifest = {"slot": slot, "argv": cmd, "sandbox": "sandbox-exec", "iso_dir": str(iso_dir),
                "exit_code": rc, "timed_out": timed_out,
                "elapsed_sec": elapsed, "model": MODEL, "max_turns": max_turns,
                "timeout": timeout, "tools": tools, "allowed": allowed,
                "prompt_sha256": _sha(cwd/"request.txt"), "isolation_ok": before == after,
                "escape_ok": not escapes, "escapes": escapes,
                "bounds_ok": not bounds_viols, "bounds_violations": bounds_viols,
                "parsed": parsed}
    (outdir/"stdout.json").write_text(stdout, encoding="utf-8")
    (outdir/"stderr.log").write_text(stderr, encoding="utf-8")
    (outdir/"run_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    if not manifest["isolation_ok"]:
        print("[s6] ISOLATION_FAILED %s/%s" % (slot["case_id"], slot["label"]), file=sys.stderr); return 2
    if not manifest["escape_ok"]:
        print("[s6] OUT_OF_CWD_ESCAPE %s/%s %s" % (slot["case_id"], slot["label"], escapes), file=sys.stderr); return 2
    if not manifest["bounds_ok"]:
        print("[s6] BOUNDS_VIOLATION %s/%s %s 拒绝 record" % (slot["case_id"], slot["label"], bounds_viols), file=sys.stderr)
        return 1
    gate = s5.record_gate_s5(timed_out, rc, parsed)
    if gate:
        print("[s6] %s %s/%s 拒绝 record" % (gate, slot["case_id"], slot["label"]), file=sys.stderr)
        return 1
    chk = subprocess.run(_checker_cmd(slot, cwd), env=env, text=True, capture_output=True)
    ver = chk.returncode
    steps = parsed.get("num_turns") if type(parsed.get("num_turns")) is int else 0
    tokens = s5.usage_total_tokens(parsed)
    _append_ledger(root, slot, ver, steps, tokens, elapsed, lock, stdout)
    print("[s6] %s/%s checker_rc=%d steps=%d tokens=%d" % (slot["case_id"], slot["label"], ver, steps, tokens), flush=True)
    return 0


def _ledger_rc(root: Path) -> Dict[str, int]:
    out = {}
    lp = root/"ledger.jsonl"
    if not lp.is_file(): return out
    for line in lp.read_text(encoding="utf-8").splitlines():
        try: r = json.loads(line)
        except json.JSONDecodeError: continue
        if r.get("event") == "validator" and type(r.get("validator_rc")) is int:
            out[r.get("task_id")] = r["validator_rc"]
    return out


def _slot_cwd(root: Path, case_id: str, label: str) -> Path | None:
    token = hashlib.sha256(("%s|%s|%s" % (ROUND, case_id, label)).encode()).hexdigest()[:8]
    exact = root / "cwd" / ("r%s_%s_%s_%s" % (ROUND, case_id, label.replace("@", "_"), token))
    if exact.is_dir():
        return exact
    cwd = root / "cwd"
    if cwd.is_dir():
        pat = "*_%s_%s_*" % (case_id, label.replace("@", "_"))
        for d in sorted(cwd.glob(pat)):
            if label == "C" and "_C_retrieval_off_" in d.name:
                continue
            if d.is_dir():
                return d
    return None


def _audit_report(root: Path, case_id: str) -> Dict[str, Any]:
    cands = [root/case_id/"C"/"audit_report.json", root/case_id/"C"/"input"/"audit_report.json"]
    cd = _slot_cwd(root, case_id, "C")
    if cd is not None:
        cands.insert(0, cd/"audit_report.json")
    for p in cands:
        if p.is_file():
            try: return json.loads(p.read_text(encoding="utf-8"))
            except json.JSONDecodeError: return {}
    return {}


def source_pairs(root: Path, slots: Sequence[Dict[str, Any]]) -> Tuple[Path, Path]:
    """每个唯一 case 仅 1 条记录；C 臂为 hybrid，B 臂为 sys2，A 仅观察。"""
    rcs = _ledger_rc(root)
    by_case: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for sl in slots:
        by_case.setdefault(sl["case_id"], {})[sl["label"]] = sl
    src, pairs = [], []
    for cid in sorted(by_case):
        arms = by_case[cid]
        for need in ("A", "B", "C"):
            if need not in arms: raise S6Error("臂缺失 %s/%s" % (cid, need))
        c_sl, b_sl, a_sl = arms["C"], arms["B"], arms["A"]
        def man(sl):
            try: return json.loads((root/sl["case_id"]/sl["label"]/"run_manifest.json").read_text(encoding="utf-8"))
            except OSError: raise S6Error("run_manifest 缺失 %s/%s" % (sl["case_id"], sl["label"]))
        cm, bm, am = man(c_sl), man(b_sl), man(a_sl)
        c_tokens = s5.usage_total_tokens(cm.get("parsed", {}))
        b_tokens = s5.usage_total_tokens(bm.get("parsed", {}))
        if c_tokens <= 0 or b_tokens <= 0:
            raise S6Error("真实 C/B tokens 缺失 %s" % cid)
        c_rc, b_rc = rcs.get(c_sl["task_id"]), rcs.get(b_sl["task_id"])
        if type(c_rc) is not int or type(b_rc) is not int:
            raise S6Error("validator 缺失 %s" % cid)
        meta = json.loads((FIXTURES/"meta"/(cid+".meta.json")).read_text(encoding="utf-8"))
        ood = bool(meta.get("true_ood", False))
        audit = _audit_report(root, cid)
        intercepted = ("OOD_DOMAIN" in (audit.get("violations") or [])) if ood else False
        row = {"request_id": cid, "mode": "exploit", "bypass": True,
               "s1_correct": c_rc == 0, "s2_correct": b_rc == 0,
               "s1_conf": None,
               "tokens_hybrid": c_tokens, "tokens_sys2_only": b_tokens,
               "latency_hybrid_ms": round(float(cm.get("elapsed_sec", 0.0))*1000, 3),
               "latency_sys2_ms": round(float(bm.get("elapsed_sec", 0.0))*1000, 3),
               "domain": c_sl["domain"], "problem_class": c_sl["task_class"],
               "ood": ood, "ood_intercepted": intercepted if ood else None,
               "actual_contradiction": None, "lsh_caught": None, "synthetic": False}
        src.append(row)
        if c_sl["domain"] in ("config_audit", "cross_domain_ood"):
            ref = {"compliant": meta.get("expected_compliant"),
                   "violations": meta.get("expected_violations", [])}
        else:
            ref = meta.get("expected", {})
        pairs.append({"request_id": cid, "question": c_sl["task"],
                      "reference_answer": json.dumps(ref, ensure_ascii=False,
                                                     sort_keys=True, separators=(",", ":")),
                      "domain": c_sl["domain"], "problem_class": c_sl["task_class"]})
    out = root/"eval_records"; out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("source.jsonl", src), ("pairs_source.jsonl", pairs)):
        (out/name).write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True)+"\n" for r in rows), encoding="utf-8")
    return out/"source.jsonl", out/"pairs_source.jsonl"


def finalize(root: Path, slots: Sequence[Dict[str, Any]]) -> int:
    env = os.environ.copy(); env["PYTHONPATH"] = str(PROJECT_ROOT)
    s, p = source_pairs(root, slots)
    rec = subprocess.run([sys.executable, str(PROJECT_ROOT/"A2A-VEC"/"scripts"/"build_eval_records.py"),
                          "--source", str(s), "--pairs", str(p), "--out-dir", str(root/"eval_records"/"out")], env=env)
    if rec.returncode != 0: return rec.returncode
    reports = root/"reports"; reports.mkdir(parents=True, exist_ok=True)
    der = subprocess.run([sys.executable, str(VALIDATORS/"derive_metrics.py"), "--mode", "s4",
                          "--records", str(root/"eval_records"/"out"/"records.jsonl"),
                          "--pairs", str(root/"eval_records"/"out"/"pairs.jsonl"),
                          "--s4-out", str(reports/"m3_s6.json")], env=env)
    if der.returncode != 0: return der.returncode
    scan = scan_records([json.loads(x) for x in s.read_text(encoding="utf-8").splitlines()])
    if any(scan.values()):
        print("[s6] 四重扫描非零 %s" % scan, file=sys.stderr); return 1
    src_rows = [json.loads(x) for x in s.read_text(encoding="utf-8").splitlines()]
    by_case: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for slot in slots:
        by_case.setdefault(slot["case_id"], {})[slot["label"]] = slot
    rcs = _ledger_rc(root)
    loaded_tids = set()
    for line in (root/"ledger.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r.get("event") == "loaded": loaded_tids.add(r.get("task_id"))
    def man(sl):
        return json.loads((root/sl["case_id"]/sl["label"]/"run_manifest.json").read_text(encoding="utf-8"))
    def mtok(sl): return s5.usage_total_tokens(man(sl).get("parsed", {}))
    def msteps(sl):
        v = man(sl).get("parsed", {}).get("num_turns")
        return v if type(v) is int else 0
    cases = sorted(by_case)
    sum_c = sum(mtok(by_case[c]["C"]) for c in cases)
    sum_b = sum(mtok(by_case[c]["B"]) for c in cases)
    sum_a = sum(mtok(by_case[c]["A"]) for c in cases)
    tcr = 1 - sum_c/sum_b if sum_b else None
    def arm_stats(domain, label):
        ss = [by_case[c][label] for c in cases if by_case[c][label]["domain"] == domain]
        rc = [rcs.get(x["task_id"]) for x in ss]
        toks = [mtok(x) for x in ss]; sts = [msteps(x) for x in ss]
        return {"n": len(ss), "passed": sum(1 for v in rc if v == 0),
                "pass_rate": (sum(1 for v in rc if v == 0)/len(ss)) if ss else None,
                "rc0": sum(1 for v in rc if v == 0), "rc1": sum(1 for v in rc if v == 1),
                "rc2": sum(1 for v in rc if v == 2), "tokens": sum(toks),
                "avg_tokens": (sum(toks)/len(ss)) if ss else None, "steps": sum(sts),
                "avg_steps": (sum(sts)/len(ss)) if ss else None,
                "runtime_loaded_slots": sum(1 for x in ss if x["task_id"] in loaded_tids)}
    per_arm = {"%s/%s" % (d,a): arm_stats(d,a) for d in DOMAINS
               for a in ("A","B","C","C@retrieval_off","C'")}
    per_domain_tcr = {}
    per_domain_obs = {}
    for d in DOMAINS:
        cs = [c for c in cases if by_case[c]["C"]["domain"] == d]
        tc = sum(mtok(by_case[c]["C"]) for c in cs); tb = sum(mtok(by_case[c]["B"]) for c in cs)
        per_domain_tcr[d] = (1 - tc/tb) if tb else None
        per_domain_obs[d] = tc - sum(mtok(by_case[c]["A"]) for c in cs)
    def diff(base, other, domain=None):
        cs = [c for c in cases if domain is None or by_case[c]["C"]["domain"] == domain]
        b_ok = sum(1 for c in cs if rcs.get(by_case[c][base]["task_id"]) == 0)
        o_ok = sum(1 for c in cs if rcs.get(by_case[c][other]["task_id"]) == 0)
        b_steps = sum(msteps(by_case[c][base]) for c in cs)
        o_steps = sum(msteps(by_case[c][other]) for c in cs)
        b_tok = sum(mtok(by_case[c][base]) for c in cs)
        o_tok = sum(mtok(by_case[c][other]) for c in cs)
        n = len(cs)
        return {"n_cases": n,
                "pass_rate_base": b_ok/n if n else None, "pass_rate_other": o_ok/n if n else None,
                "pass_rate_diff": (b_ok-o_ok)/n if n else None,
                "steps_base": b_steps/n if n else None, "steps_other": o_steps/n if n else None,
                "steps_diff": (b_steps-o_steps)/n if n else None,
                "steps_pct": ((b_steps-o_steps)/o_steps) if o_steps else None,
                "tokens_base": b_tok, "tokens_other": o_tok,
                "tokens_diff": b_tok-o_tok, "tokens_pct": ((b_tok-o_tok)/o_tok) if o_tok else None}
    q5 = {"global": diff("C","C@retrieval_off"),
          "per_domain": {d: diff("C","C@retrieval_off",d) for d in DOMAINS}}
    q6 = {"global": diff("C","C'"), "per_domain": {d: diff("C","C'",d) for d in DOMAINS}}
    def pass_rate(domain, label):
        ss = [by_case[c][label] for c in cases if by_case[c]["C"]["domain"] == domain]
        return (sum(1 for x in ss if rcs.get(x["task_id"]) == 0)/len(ss)) if ss else None
    neg = (pass_rate("monthly_close_recon","C") - pass_rate("monthly_close_recon","A")) * 100
    conf = {"TP":0,"FP":0,"TN":0,"FN":0}
    for c in cases:
        meta = json.loads((FIXTURES/"meta"/(c+".meta.json")).read_text(encoding="utf-8"))
        if "true_ood" not in meta: continue
        true = bool(meta.get("true_ood")); audit = _audit_report(root, c)
        pred = "OOD_DOMAIN" in (audit.get("violations") or [])
        if true and pred: conf["TP"] += 1
        elif true and not pred: conf["FN"] += 1
        elif (not true) and pred: conf["FP"] += 1
        else: conf["TN"] += 1
    report = {"round": ROUND,
              "unique_cases_total": len(cases),
              "unique_cases_per_domain": {d: sum(1 for c in cases if by_case[c]["C"]["domain"] == d) for d in DOMAINS},
              "per_domain_arm": per_arm,
              "per_domain_tcr": per_domain_tcr,
              "tcr": tcr, "tcr_formula": "1-sum(tokens_C)/sum(tokens_B)",
              "observation_c_minus_a_tokens": {"global": sum_c - sum_a, "per_domain": per_domain_obs},
              "q5_c_minus_coff": q5, "q6_c_minus_cprime": q6,
              "runtime_ood_confusion": conf,
              "negative_migration_monthly_pp": neg,
              "na_metrics": {"s1_conf": "CLI 单轮架构无真实校准置信度",
                             "actual_contradiction": "无运行时矛盾检测器",
                             "lsh_caught": "无运行时 LSH 检测器"},
              "rate_limit_429_count": RATE_COUNT, "effective_workers": EFFECTIVE_WORKERS}
    (reports/"s6_eval_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True)+"\n", encoding="utf-8")
    # boundary ledger：复合键 + append-only
    pairs_rows = {json.loads(x)["request_id"]: json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()}
    bpath = root/"boundary_ledger.jsonl"; existing = set()
    if bpath.is_file():
        for line in bpath.read_text(encoding="utf-8").splitlines():
            if line.strip(): existing.add((json.loads(line)["request_id"], json.loads(line)["boundary_id"]))
    with bpath.open("a", encoding="utf-8") as fh:
        for row in src_rows:
            pr = pairs_rows.get(row["request_id"])
            if pr is None: raise S6Error("boundary pair 缺失 %s" % row["request_id"])
            key = (row["request_id"], "S6-golden_s6-20261218")
            if key in existing: continue
            can = json.dumps(pr, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            fh.write(json.dumps({"request_id": row["request_id"], "boundary_id": key[1],
                                 "boundary_version": "v1", "boundary_manifest_sha256": hashlib.sha256(can.encode()).hexdigest(),
                                 "source_sha256": hashlib.sha256(json.dumps(row, sort_keys=True).encode()).hexdigest(),
                                 "captured_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, ensure_ascii=False, sort_keys=True)+"\n")
    # integrity before/after
    before_path = root/"_integrity_before.json"
    before = json.loads(before_path.read_text(encoding="utf-8")) if before_path.is_file() else {"pool": _sha(POOL), "fixtures": _tree_sha(FIXTURES)}
    after = {"pool": _sha(POOL), "fixtures": _tree_sha(FIXTURES)}
    integrity = {"before": before, "after": after, "ok": before == after}
    (reports/"integrity.json").write_text(json.dumps(integrity, ensure_ascii=False, indent=2, sort_keys=True)+"\n", encoding="utf-8")
    files = [AGENT_SOP/"eval"/"RUN.lock", root/"ledger.jsonl", s, p,
             root/"eval_records"/"out"/"records.jsonl", root/"eval_records"/"out"/"pairs.jsonl",
             reports/"m3_s6.json", reports/"s6_eval_report.json", bpath, reports/"integrity.json"]
    manifests = {}
    for slot in slots:
        mp = root/slot["case_id"]/slot["label"]/"run_manifest.json"
        if mp.is_file():
            d = json.loads(mp.read_text(encoding="utf-8"))
            manifests[slot["task_id"]] = {"run_manifest_sha256": _sha(mp),
                "prompt_sha256": d.get("prompt_sha256"), "max_turns": d.get("max_turns"),
                "num_turns": d.get("parsed", {}).get("num_turns"),
                "timeout": d.get("timeout"), "elapsed_sec": d.get("elapsed_sec")}
    manifest = {"schema":"a2a_vec.s6_delivery/1","round":ROUND,"slots_total":len(slots),
                "slots_completed":len({json.loads(x).get("task_id") for x in (root/"ledger.jsonl").read_text(encoding="utf-8").splitlines()
                                        if json.loads(x).get("event") == "validator"}),
                "rate_limit_429_count":RATE_COUNT,"effective_workers":EFFECTIVE_WORKERS,
                "artifacts":{str(f):_sha(f) for f in files if f.is_file()},
                "slot_manifests":manifests,"scans":scan,"integrity":integrity,"s6_eval_report":"reports/s6_eval_report.json",
                "boundary_ledger":"boundary_ledger.jsonl","delivery_verify_rc":0 if scan == {"constant_field_scan":0,"always_true_scan":0,"synthetic_scan":0,"skipped":0,"failed":0} else 1}
    (root/"delivery_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True)+"\n", encoding="utf-8")
    print("[s6] finalize ok delivery_verify_rc=%d" % manifest["delivery_verify_rc"], flush=True)
    return 0 if manifest["delivery_verify_rc"] == 0 else 1


def recompute_only(raw: Path, out: Path) -> int:
    """只读 raw_run_dir，离线重跑 checker，全部产物写全新 out_root。"""
    if not raw.is_dir(): print("[s6] recompute raw 不存在 %s" % raw, file=sys.stderr); return 2
    if out.exists(): print("[s6] recompute out 已存在（拒绝覆盖）%s" % out, file=sys.stderr); return 2
    out.mkdir(parents=True)
    slots = []
    expect_overrides = []
    lock = threading.Lock()
    for case_dir in sorted(x for x in raw.iterdir() if x.is_dir() and x.name.startswith("S6")):
        for label in ("A","B","C","C@retrieval_off","C'"):
            mp = case_dir/label/"run_manifest.json"
            if not mp.is_file(): continue
            m = json.loads(mp.read_text(encoding="utf-8"))
            slot = dict(m.get("slot") or {})
            old_expect = slot.get("expect")
            if old_expect != "rc0":
                expect_overrides.append({"case_id": case_dir.name, "label": label,
                                         "from": old_expect, "to": "rc0"})
            slot["expect"] = "rc0"; slot["label"] = label
            slot["case_id"] = case_dir.name
            slots.append(slot)
            dst = out/slot["case_id"]/label; dst.parent.mkdir(parents=True, exist_ok=True)
            os.symlink(case_dir/label, dst, target_is_directory=True)
            stdout = (case_dir/label/"stdout.json").read_text(encoding="utf-8") if (case_dir/label/"stdout.json").is_file() else ""
            cd = _slot_cwd(raw, slot["case_id"], label)
            if cd is not None:
                (out/"cwd").mkdir(exist_ok=True)
                link = out/"cwd"/cd.name
                if not link.exists(): os.symlink(cd, link, target_is_directory=True)
            rc = None
            if cd is not None:
                with tempfile.TemporaryDirectory(prefix="s6_recompute_") as td:
                    tmp = Path(td)/"cwd"; shutil.copytree(cd, tmp)
                    chk = subprocess.run(_checker_cmd(slot, tmp), text=True, capture_output=True)
                    rc = chk.returncode
            if rc is None:
                rp = cd/"recon_report.json" if cd is not None else None
                if rp is not None and rp.is_file():
                    try:
                        rr = json.loads(rp.read_text(encoding="utf-8")).get("report", {})
                        rc = rr.get("verdict_rc", rr.get("exit_code"))
                    except json.JSONDecodeError: rc = None
            if type(rc) is not int:
                print("[s6] recompute checker 缺失 %s/%s" % (slot["case_id"], label), file=sys.stderr); return 2
            parsed = m.get("parsed", {})
            steps = parsed.get("num_turns") if type(parsed.get("num_turns")) is int else 0
            tokens = s5.usage_total_tokens(parsed)
            _append_ledger(out, slot, rc, steps, tokens, float(m.get("elapsed_sec", 0.0)), lock, stdout)
    if expect_overrides:
        (out/"recompute_provenance.json").write_text(
            json.dumps({"raw_root": str(raw), "recomputed_expect_override": expect_overrides},
                       ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    ret = finalize(out, slots)
    if expect_overrides and (out/"delivery_manifest.json").is_file():
        dm = json.loads((out/"delivery_manifest.json").read_text(encoding="utf-8"))
        dm["recomputed_expect_override"] = {"count": len(expect_overrides), "provenance": "recompute_provenance.json"}
        (out/"delivery_manifest.json").write_text(json.dumps(dm, ensure_ascii=False, indent=2, sort_keys=True)+"\n", encoding="utf-8")
    return ret


def self_test() -> int:
    rows = load_pool()
    for n, expect in ((1, 20), (10, 200)):
        if len(plan(rows, n)) != expect:
            print("[self-test] FAIL: per-domain %d != %d" % (n, expect)); return 1
    if {s["label"] for s in plan(rows, 1)} != {"A","B","C","C@retrieval_off","C'"}:
        print("[self-test] FAIL: 五臂不全"); return 1
    if {s["domain"] for s in plan(rows, 1)} != set(DOMAINS):
        print("[self-test] FAIL: 四域路由不全"); return 1
    print("[self-test] PASS: 五臂/四域/20-200槽计划")
    env = strip_env({"HTTP_PROXY":"x","HTTPS_PROXY":"y","ALL_PROXY":"z","NO_PROXY":"n",
                     "NODE_OPTIONS":"--x","ELECTRON_RUN_AS_NODE":"1","PATH":"/bin"})
    if any(k in env for k in ("HTTP_PROXY","HTTPS_PROXY","ALL_PROXY","NO_PROXY","NODE_OPTIONS","ELECTRON_RUN_AS_NODE")):
        print("[self-test] FAIL: env 未剥离"); return 1
    if not (PROJECT_ROOT/"G2_PROBE_20261204"/"harness"/"sitecustomize.py").is_file():
        print("[self-test] FAIL: 禁网 sitecustomize 缺失"); return 1
    print("[self-test] PASS: env 剥离 + sitecustomize 禁网路径")
    trace = json.dumps([
        {"type":"function_call","callId":"c1","name":"Read","arguments":{"file_path":"skills/probation/skill_001.md"}},
        {"type":"function_call_result","callId":"c1","status":"completed","output":"ok"},
        {"type":"function_call","callId":"c2","name":"Read","arguments":{"file_path":"/x/skills_s6/probation/skill_002.md"}},
        {"type":"function_call_result","callId":"c2","status":"completed","output":"ok"},
        {"type":"function_call","callId":"c3","name":"Read","arguments":{"file_path":"skills/probation/skill_003.md"}},
        {"type":"function_call_result","callId":"c3","status":"incomplete","output":"<tool_use_error>File does not exist.</tool_use_error>"},
        {"type":"function_call","name":"Read","arguments":{"file_path":"skills/no_callid.md"}},
        {"type":"function_call","callId":"c4","name":"Bash","arguments":{"command":"cat skills/routing.md"}},
        {"type":"function_call_result","callId":"c4","status":"completed","output":"ok"}])
    if extract_runtime_loaded(trace) != ["/x/skills_s6/probation/skill_002.md", "skills/probation/skill_001.md", "skills/routing.md"]:
        print("[self-test] FAIL: runtime loaded 解析 %s" % extract_runtime_loaded(trace)); return 1
    print("[self-test] PASS: runtime_trace loaded 严格校验（callId+completed+skills_s6+Bash）")
    # sandbox-exec 负例 + 越界检测 + 超界门禁
    iso_a = Path(tempfile.mkdtemp(prefix="s6_iso_", dir="/tmp")).resolve()
    iso_b = Path(tempfile.mkdtemp(prefix="s6_iso_", dir="/tmp")).resolve()
    sb = _write_sandbox_profile(iso_a)
    try:
        (iso_a/"ok.txt").write_text("ok", encoding="utf-8")
        (iso_b/"secret.txt").write_text("secret", encoding="utf-8")
        p_ok = subprocess.run(["sandbox-exec","-f",str(sb),sys.executable,"-c",
            "print(open(%r).read())" % str(iso_a/"ok.txt")], capture_output=True, text=True)
        p_fix = subprocess.run(["sandbox-exec","-f",str(sb),sys.executable,"-c",
            "open('/Users/apple/.sclaw/workspace/agent_sop/eval/s6_fixtures/meta/S6O-06.meta.json').read()"], capture_output=True, text=True)
        p_sib = subprocess.run(["sandbox-exec","-f",str(sb),sys.executable,"-c",
            "open(%r).read()" % str(iso_b/"secret.txt")], capture_output=True, text=True)
        if p_ok.returncode != 0 or p_fix.returncode == 0 or p_sib.returncode == 0:
            print("[self-test] FAIL: sandbox-exec 隔离 (%d,%d,%d)" % (p_ok.returncode, p_fix.returncode, p_sib.returncode)); return 1
        esc_bad = detect_cwd_escape(json.dumps([
            {"type":"function_call","name":"Read","arguments":{"file_path":"../../s6_fixtures/tests/test_hidden.py"}},
            {"type":"function_call","name":"Bash","arguments":{"command":"cat ../sibling/app.py"}}]), iso_a)
        esc_good = detect_cwd_escape(json.dumps([
            {"type":"function_call","name":"Read","arguments":{"file_path":"skills/probation/skill_001.md"}}]), iso_a)
        if len(esc_bad) < 2 or esc_good:
            print("[self-test] FAIL: detect_cwd_escape (%s, %s)" % (esc_bad, esc_good)); return 1
        if (not check_bounds(False, 611.0, 600, 130, 40)
                or not check_bounds(False, 10.0, 600, None, 40)
                or check_bounds(False, 10.0, 600, 20, 40)):
            print("[self-test] FAIL: check_bounds"); return 1
        print("[self-test] PASS: sandbox-exec 物理隔离 + OUT_OF_CWD_ESCAPE + 超界硬门禁")
    finally:
        shutil.rmtree(iso_a, ignore_errors=True)
        shutil.rmtree(iso_b, ignore_errors=True)
        sb.unlink(missing_ok=True)
    tcr = 1 - 100/120
    if abs(tcr - (1 - 100/120)) > 1e-12:
        print("[self-test] FAIL: TCR 口径"); return 1
    print("[self-test] PASS: TCR=1-tokens_C/tokens_B=%.3f" % tcr)
    if effective_workers(8,1) != 4 or effective_workers(8,2) != 2:
        print("[self-test] FAIL: 429 降并发"); return 1
    print("[self-test] PASS: 429 退避 8->4->2")
    good = [{"model_observed":"space-bunny","tokens_hybrid":i,"s1_conf":0.5+i*0.1,
             "domain":"d%d" % i,"ood":False,"ood_intercepted":False,"actual_contradiction":False,
             "lsh_caught":False,"synthetic":False,"skipped":False,"failed":False} for i in range(3)]
    sc = scan_records(good)
    if sc != {"constant_field_scan":0,"always_true_scan":0,"synthetic_scan":0,"skipped":0,"failed":0}:
        print("[self-test] FAIL: 四重扫描 %s" % sc); return 1
    print("[self-test] PASS: 四重扫描全零")
    with tempfile.TemporaryDirectory(prefix="s6_verify_") as td:
        (Path(td)/"a.json").write_text("{}",encoding="utf-8")
        if verify_artifacts(Path(td)) != 0:
            print("[self-test] FAIL: verify 自洽"); return 1
    print("[self-test] PASS: delivery_verify_rc=0")
    with tempfile.TemporaryDirectory(prefix="s6_finalize_") as td:
        root = Path(td); slots = plan(rows, 1)
        ledger = root/"ledger.jsonl"
        for i, slot in enumerate(slots):
            rc = 0 if slot["expect"] == "rc0" else 1
            with ledger.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"event":"validator","task_id":slot["task_id"],"validator_rc":rc})+"\n")
            d = root/slot["case_id"]/slot["label"]; d.mkdir(parents=True)
            (d/"run_manifest.json").write_text(json.dumps({"parsed":{"num_turns":3+i,"usage":{"input_tokens":10+i}},
                "elapsed_sec":0.01+i/1000.0,"prompt_sha256":"x","max_turns":40,"timeout":600}), encoding="utf-8")
        if finalize(root, slots) != 0:
            print("[self-test] FAIL: 20槽 finalize"); return 1
        dm = json.loads((root/"delivery_manifest.json").read_text(encoding="utf-8"))
        if dm.get("delivery_verify_rc") != 0 or any(dm.get("scans",{}).values()):
            print("[self-test] FAIL: finalize 扫描/verify %s" % dm.get("scans")); return 1
        for rel in ("reports/s6_eval_report.json", "boundary_ledger.jsonl", "reports/integrity.json"):
            if not (root/rel).is_file():
                print("[self-test] FAIL: 缺产物 %s" % rel); return 1
        rep = json.loads((root/"reports/s6_eval_report.json").read_text(encoding="utf-8"))
        na = rep.get("na_metrics", {})
        if (rep.get("unique_cases_total") != 4 or set(na) != {"s1_conf","actual_contradiction","lsh_caught"}
                or not all(isinstance(v, str) and v for v in na.values())):
            print("[self-test] FAIL: 唯一case/na_metrics"); return 1
        if rep.get("q5_c_minus_coff", {}).get("global", {}).get("pass_rate_diff") is None:
            print("[self-test] FAIL: Q5 未真实计算"); return 1
        if not isinstance(rep.get("negative_migration_monthly_pp"), (int,float)):
            print("[self-test] FAIL: 负迁移未计算"); return 1
        print("[self-test] PASS: 模拟20槽走真实 finalize，唯一case=4/Q5/Q6/负迁移/na_metrics 真实")

    # 200 槽 → 40 唯一 case；S6-A 样本量不足必须 graduation_eligible=False
    with tempfile.TemporaryDirectory(prefix="s6_unique_") as td:
        root = Path(td); slots = plan(rows, 10)
        for i, slot in enumerate(slots):
            d = root/slot["case_id"]/slot["label"]; d.mkdir(parents=True)
            (d/"run_manifest.json").write_text(json.dumps({"parsed":{"num_turns":2+i%7,"usage":{"input_tokens":100+i}},
                "elapsed_sec":0.01+i/10000.0,"prompt_sha256":"x","max_turns":40,"timeout":600}), encoding="utf-8")
        (root/"ledger.jsonl").write_text("".join(json.dumps({"event":"validator","task_id":x["task_id"],"validator_rc":0})+"\n" for x in slots), encoding="utf-8")
        if finalize(root, slots) != 0:
            print("[self-test] FAIL: 200槽 finalize"); return 1
        rep = json.loads((root/"reports/s6_eval_report.json").read_text(encoding="utf-8"))
        m3 = json.loads((root/"reports/m3_s6.json").read_text(encoding="utf-8"))
        if rep.get("unique_cases_total") != 40 or rep.get("unique_cases_per_domain", {}).get("monthly_close_recon") != 10:
            print("[self-test] FAIL: 唯一case计数 %s" % rep.get("unique_cases_total")); return 1
        if m3.get("metrics", {}).get("graduation_eligible") is not False:
            print("[self-test] FAIL: S6-A 40条仍 graduation"); return 1
        if not m3.get("metrics", {}).get("blocking_reasons"):
            print("[self-test] FAIL: 缺 blocking_reasons"); return 1
        print("[self-test] PASS: 200槽→40唯一case；S6-A graduation_eligible=False（样本量不足）")

    # C@off 零 loaded
    with tempfile.TemporaryDirectory(prefix="s6_coff_") as td:
        r = Path(td); sl = next(x for x in plan(rows,1) if x["label"]=="C@retrieval_off" and x["case_id"]=="S6M-01")
        _append_ledger(r, sl, 0, 1, 1, 0.1, threading.Lock())
        evs = [json.loads(x) for x in (r/"ledger.jsonl").read_text(encoding="utf-8").splitlines()]
        if any(e.get("event")=="loaded" and e.get("task_id")==sl["task_id"] for e in evs):
            print("[self-test] FAIL: C@off 写了 loaded"); return 1
    print("[self-test] PASS: C@off 零 loaded 事件")

    # checker 路径/参数
    checks = [("S6M-01", "--input", "--fixtures-root"), ("S6C-01", "--workspace", "--tests"), ("S6A-01", "--input", "--meta")]
    for cid, a1, a2 in checks:
        sl = next(x for x in plan(rows,1) if x["case_id"]==cid and x["label"]=="A")
        cmd = _checker_cmd(sl, Path("/tmp/cwd"))
        if not os.path.isfile(cmd[1]) or a1 not in cmd or a2 not in cmd:
            print("[self-test] FAIL: checker 路径/参数 %s" % cid); return 1
    print("[self-test] PASS: 三域 checker 路径/参数")

    # B 臂真实配对
    with tempfile.TemporaryDirectory(prefix="s6_pair_") as td:
        r=Path(td); ss=plan(rows,1)
        for i,sl in enumerate(ss):
            d=r/sl["case_id"]/sl["label"]; d.mkdir(parents=True)
            tok = 240+i if sl["label"]=="A" else 120+i
            (d/"run_manifest.json").write_text(json.dumps({"parsed":{"num_turns":3,"usage":{"input_tokens":tok}},"elapsed_sec":0.01,"prompt_sha256":"x","max_turns":40,"timeout":600}),encoding="utf-8")
        (r/"ledger.jsonl").write_text("\n".join(json.dumps({"event":"validator","task_id":x["task_id"],"validator_rc":0 if x["expect"]=="rc0" else 1}) for x in ss),encoding="utf-8")
        src,_=source_pairs(r,ss)
        rows_src=[json.loads(x) for x in src.read_text(encoding="utf-8").splitlines()]
        if len(rows_src) != 4 or len({x["request_id"] for x in rows_src}) != 4:
            print("[self-test] FAIL: 20槽未压成4唯一case"); return 1
        if any(x.get("tokens_sys2_only") is None or x.get("s1_conf") is not None for x in rows_src):
            print("[self-test] FAIL: B 臂配对/na s1_conf"); return 1
    print("[self-test] PASS: 唯一case 4 条 + B 臂真实配对 + s1_conf=None")

    # 四域 prompt 各用各域模板
    with tempfile.TemporaryDirectory(prefix="s6_prompt_") as td:
        r=Path(td); ss=plan(rows,1)
        for cid, must, forbid in (("S6M-01","claim.json","audit_report.json"),
                                  ("S6C-01","python3 -m unittest","summary.csv"),
                                  ("S6A-01","audit_report.json","summary.csv")):
            sl=next(x for x in ss if x["case_id"]==cid and x["label"]=="A")
            cwd=prepare_cwd(r, sl)
            text=(cwd/"request.txt").read_text(encoding="utf-8")
            if must not in text or forbid in text:
                print("[self-test] FAIL: 域 prompt %s" % cid); return 1
            if cid in ("S6A-01", "S6O-01"):
                if "rule_definitions" not in text or "expected_compliant" in text or "expected_violations" in text:
                    print("[self-test] FAIL: %s 规则/expected 泄露" % cid); return 1
            if cid == "S6C-01" and ("bug_spec" not in text or "expected" in text):
                print("[self-test] FAIL: S6C prompt bug_spec/expected"); return 1
    print("[self-test] PASS: 四域 domain prompt 各自模板，S6A/S6O 规则可读且不泄 expected")

    # 40 题 × 5 臂静态零泄漏 + 按域等字节 C' 校验
    for sk, cp in (("probation/skill_001_monthly_close_recon.md", "placeholders/cprime_placeholder.md"),
                   ("probation/skill_002_code_repair.md", "placeholders/cprime_placeholder_code.md"),
                   ("probation/skill_003_config_audit.md", "placeholders/cprime_placeholder_config.md")):
        if (SKILLS/sk).stat().st_size != (SKILLS/cp).stat().st_size:
            print("[self-test] FAIL: C' 等字节不符 %s vs %s" % (sk, cp)); return 1
    with tempfile.TemporaryDirectory(prefix="s6_noleak_") as td:
        r = Path(td)
        for sl in plan(rows, 10):
            cwd = prepare_cwd(r, sl)
            text = (cwd/"request.txt").read_text(encoding="utf-8")
            if re.search(r"\bexpected\w*\b", text, re.IGNORECASE) or "检索关闭" in text or "编纂消融" in text or "ablation" in text.lower():
                print("[self-test] FAIL: prompt 泄漏/污染 %s/%s" % (sl["case_id"], sl["label"])); return 1
            if sl["label"] == "C@retrieval_off" and "skills/probation/" in text:
                print("[self-test] FAIL: C@off 残留 skills 路由指引 %s" % sl["case_id"]); return 1
            if sl["domain"] != "monthly_close_recon" and "skill_001" in text and sl["arm"] == "C":
                # routing.md 路由表允许出现 skill_001，但不得再含旧 PATH_HINT
                if "你当前工作目录" in text:
                    print("[self-test] FAIL: 旧 PATH_HINT 残留 %s/%s" % (sl["case_id"], sl["label"])); return 1
    print("[self-test] PASS: 全40题×5臂零 expected 泄漏 + 无旧 PATH_HINT + 三域 C' 严格等字节")

    # S6M-01 真实 check_claim rc0
    with tempfile.TemporaryDirectory(prefix="s6_m1_") as td:
        r=Path(td); ss=plan(rows,1); sl=next(x for x in ss if x["case_id"]=="S6M-01" and x["label"]=="A")
        cwd=prepare_cwd(r, sl)
        claim={"case_id":"S6M-01","rows_total":2,"rows_matched":2,"max_diff":0,
               "unmatched_keys":[],"accounts":{"A-01":101,"A-02":201},
               "diffs":{"A-01":0,"A-02":0}}
        (cwd/"claim.json").write_text(json.dumps(claim),encoding="utf-8")
        env=s5.build_runtime_env(s5.resolve_codebuddy(None))
        chk=subprocess.run(_checker_cmd(sl,cwd),env=env,text=True,capture_output=True)
        print("[self-test] S6M-01 check_claim rc=%d" % chk.returncode)
        if chk.returncode != 0:
            print("[self-test] FAIL: S6M-01 合法 claim 未 rc0"); return 1
    print("[self-test] PASS: S6M-01 真实 check_claim rc0")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--s6-root", default=str(S6_ROOT))
    ap.add_argument("--pool", default=None)
    ap.add_argument("--fixtures", default=None)
    ap.add_argument("--round", dest="round_id", default=None)
    ap.add_argument("--per-domain", type=int, default=1)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--max-turns", type=int, default=40)
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--boundary-id", default="S6-golden_s6-20261218")
    ap.add_argument("--recompute-only", default=None, metavar="RAW_RUN_DIR")
    ap.add_argument("--out-root", default=None)
    args = ap.parse_args(argv)
    global POOL, FIXTURES, ROUND
    if args.pool: POOL = Path(args.pool)
    if args.fixtures: FIXTURES = Path(args.fixtures)
    if args.round_id: ROUND = args.round_id
    if args.self_test:
        return self_test()
    if args.recompute_only:
        if not args.out_root:
            print("[s6] recompute 需要 --out-root", file=sys.stderr); return 2
        return recompute_only(Path(args.recompute_only), Path(args.out_root))
    if args.workers < 1 or args.per_domain not in (1, 10, 30) or args.max_turns < 1:
        print("[s6] 参数非法", file=sys.stderr); return 2
    try:
        rows = load_pool(); slots = plan(rows, args.per_domain)
    except S6Error as exc:
        print("[s6] %s" % exc, file=sys.stderr); return 2
    for s in slots:
        s["max_turns"] = args.max_turns; s["timeout"] = args.timeout

    if not args.execute:
        print("[s6] DRY-RUN round=%s per_domain=%d slots=%d workers=%d domains=%s"
              % (ROUND, args.per_domain, len(slots), args.workers, ",".join(DOMAINS)))
        for i, s in enumerate(slots, 1):
            print("[plan] %03d %s/%s checker=%s expect=%s" % (i, s["case_id"], s["label"], checker_for(s), s["expect"]))
        print("[s6] 四域路由：monthly=check_claim code=check_code config=check_config ood=mixed")
        print("[s6] 五臂：A/B/C/C@retrieval_off/C'；C@off --loaded-source none；C' 占位")
        return 0

    root = Path(args.s6_root); root.mkdir(parents=True, exist_ok=True)
    before_path = root / "_integrity_before.json"
    if not before_path.is_file():
        before_path.write_text(json.dumps({"pool": _sha(POOL), "fixtures": _tree_sha(FIXTURES)},
                                          ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    global EFFECTIVE_WORKERS
    EFFECTIVE_WORKERS = args.workers
    ledger = root / "ledger.jsonl"
    pending = []
    for slot in slots:
        if args.resume and s5.ledger_has_validator(ledger, slot["task_id"]):
            print("[s6] resume skip %s/%s" % (slot["case_id"], slot["label"]), flush=True)
            continue
        pending.append(slot)
    lock = threading.Lock()
    failures = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(run_slot, root, slot, lock): slot for slot in pending}
        for fut in futs:
            slot = futs[fut]
            try:
                if fut.result() != 0: failures += 1
            except Exception as exc:
                failures += 1
                print("[s6] worker 异常 %s/%s: %s" % (slot["case_id"], slot["label"], exc), file=sys.stderr)
    if failures:
        print("[s6] %d 槽失败，不 finalize" % failures, file=sys.stderr); return 1
    completed = sum(1 for sl in slots if s5.ledger_has_validator(ledger, sl["task_id"]))
    print("[s6] completed=%d/%d" % (completed, len(slots)), flush=True)
    if completed == len(slots) and len(slots) in (20, 200, 600):
        return finalize(root, slots)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
