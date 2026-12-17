#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S4 golden_v22 · Space-Bunny CLI harness（单文件，何工方式 1）。

默认 --print-only（只打印计划/命令，不调模型）；显式 --execute 才调用 codebuddy。

何工终端一键：
    cd /Users/apple/Desktop/Agent直觉培养
    python3 A2A-VEC/scripts/run_s4_spacebunny.py --execute --resume

后台：
    nohup python3 A2A-VEC/scripts/run_s4_spacebunny.py --execute --resume \\
      > /Users/apple/.sclaw/workspace/agent_sop/eval/runs/S4-20261216-spacebunny/nohup.log 2>&1 &
    echo $!

硬参数（保留 run_arm.py 隔离口径）：
- codebuddy -p ... --model space-bunny --output-format json
- --tools Bash,Read,Write,Edit；过滤在 --allowedTools/--settings（Read,Write,Edit）
- --disallowedTools WebFetch,WebSearch；--permission-mode dontAsk；--setting-sources project
- --no-session-persistence，且绝不传 --session-id
- 每题唯一 cwd basename（round/case/arm/hash）
- 跑前/跑后 ~/.workbuddy/skills 与 ~/.workbuddy/memory sha 快照
- ~/.codebuddy/logs、~/.workbuddy/sessions 排除在差集审计外
- 无 EPG_API_KEY、不读任何凭据文件、不打印/落盘凭据
"""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

PROJECT_ROOT = Path("/Users/apple/Desktop/Agent直觉培养")
AGENT_SOP = Path("/Users/apple/.sclaw/workspace/agent_sop")
VALIDATORS = AGENT_SOP / "eval" / "validators"
DEFAULT_S5_ROOT = AGENT_SOP / "eval" / "runs" / "S5-20261217-spacebunny"
DEFAULT_POOL = AGENT_SOP / "eval" / "golden_v22.md"
DEFAULT_FIXTURES = AGENT_SOP / "eval" / "v2_2_fixtures"
ROUND_ID = "R-20261217-S5-spacebunny"
MODEL = "space-bunny"
SOLVER_CHANNEL = "codebuddy v2.188.1"
ARMS = (("A", "retrieval_on"), ("B", "retrieval_on"),
        ("C", "retrieval_on"), ("C", "retrieval_off"))
SKILL_FILES = ("registry.md", "routing.md", "probation/skill_001_monthly_close_recon.md")
INJECT_SEP = "\n\n---\n\n"
PATH_HINT = ("技能正文（若存在）位于工作目录下：skills/probation/"
             "skill_001_monthly_close_recon.md；不存在则按无规程处理。")
DEFAULT_CODEBUDDY = Path.home() / ".workbuddy" / "binaries" / "node" / "workspace" / "bin" / "codebuddy"
DEFAULT_SKILLS = PROJECT_ROOT / "A2A-VEC" / "skills_s5"
DEFAULT_MAX_TURNS = 24  # 何工 T1-3 已签批值；不得在代码内放宽
SKILLS = Path.home() / ".workbuddy" / "skills"
MEMORY = Path.home() / ".workbuddy" / "memory"
SESSIONS = Path.home() / ".workbuddy" / "sessions"
LOGS = Path.home() / ".codebuddy" / "logs"
EXCLUDED_DIFF_ROOTS = (str(LOGS), str(SESSIONS))
EXTRA_PATH_DIRS = (
    "/opt/homebrew/bin",
    "/usr/local/bin",
    str(Path.home() / ".local" / "bin"),
    str(Path.home() / "bin"),
)

for path in (str(PROJECT_ROOT), str(VALIDATORS)):
    if path not in sys.path:
        sys.path.insert(0, path)

from pool_lib import input_sha256, parse_pool
from render_prompt import build as render_prompt


class PlanError(RuntimeError):
    pass


def arm_label(arm: str, cond: str) -> str:
    return arm if cond == "retrieval_on" else "%s@%s" % (arm, cond)


def task_id_for(case_id: str, arm: str, cond: str) -> str:
    raw = "%s|%s|%s|%s" % (ROUND_ID, case_id, arm, cond)
    return "T-" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


SNAPSHOT_EXCLUDE_TOKENS = ("imap-smtp", "drafts")


def tree_sha256(root: Path) -> str:
    rows = []
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        rows.append("%s\t%s" % (path.relative_to(root).as_posix(), sha256_file(path)))
    return hashlib.sha256("\n".join(rows).encode("utf-8")).hexdigest()


def snapshot_tree(root: Path) -> Dict[str, Any]:
    if not root.exists():
        return {"root": str(root), "exists": False, "count": 0, "sha256": "MISSING"}
    rows = []
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        rel = path.relative_to(root).as_posix()
        low = rel.lower()
        if any(token in low for token in SNAPSHOT_EXCLUDE_TOKENS):
            continue
        rows.append("%s\t%s" % (rel, sha256_file(path)))
    return {"root": str(root), "exists": True, "count": len(rows),
            "sha256": hashlib.sha256("\n".join(rows).encode("utf-8")).hexdigest()}


def resolve_codebuddy(value: Optional[str]) -> str:
    candidates = [value] if value else []
    candidates.append(str(DEFAULT_CODEBUDDY))
    candidates.append(shutil.which("codebuddy") or "")
    for candidate in candidates:
        if candidate and Path(candidate).is_file() and os.access(candidate, os.X_OK):
            return str(Path(candidate).resolve())
    raise PlanError("找不到可执行的 codebuddy（默认路径/which 均失败）")


def load_entries(pool: Path) -> List[Dict[str, Any]]:
    rows = parse_pool(pool)
    if len(rows) != 14:
        raise PlanError("golden_v22 必须 14 题，实得 %d" % len(rows))
    if sum(1 for r in rows if r["is_counterexample"]) != 2:
        raise PlanError("golden_v22 必须 2 道反例")
    return rows


def selected_entries(rows: Sequence[Dict[str, Any]], cases: Optional[Sequence[str]], limit: Optional[int]) -> List[Dict[str, Any]]:
    by_id = {r["case_id"]: r for r in rows}
    if cases:
        missing = [c for c in cases if c not in by_id]
        if missing:
            raise PlanError("未知 case：%s" % ",".join(missing))
        out = [by_id[c] for c in cases]
    else:
        out = list(rows)
    if limit is not None:
        if limit < 1:
            raise PlanError("--limit 必须 >=1")
        out = out[:limit]
    return out


def plan_slots(entries: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    slots = []
    for entry in entries:
        for arm, cond in ARMS:
            slots.append({
                "case_id": entry["case_id"],
                "task_class": entry["task_class"],
                "arm": arm,
                "condition": cond,
                "label": arm_label(arm, cond),
                "expect": entry["expect"],
                "task_id": task_id_for(entry["case_id"], arm, cond),
                "fixture": entry["fixture"],
                "input_sha256": entry["input_sha256"],
                "task": entry["task"],
                "scene": entry["scene"],
                "is_counterexample": entry["is_counterexample"],
            })
    return slots


def slot_dir(root: Path, slot: Dict[str, Any]) -> Path:
    return root / slot["case_id"] / slot["label"]


def unique_cwd(root: Path, slot: Dict[str, Any]) -> Path:
    token = hashlib.sha256(("%s|%s|%s" % (ROUND_ID, slot["case_id"], slot["label"])).encode("utf-8")).hexdigest()[:8]
    return root / "cwd" / ("r%s_%s_%s_%s" % (ROUND_ID, slot["case_id"], slot["label"].replace("@", "_"), token))


def meta_clause_for(meta: Dict[str, Any]) -> str:
    parts = ["\n\n---\n\n【本题口径（meta.json）】"]
    for key in ("key_mapping", "filters", "calculation", "tolerance", "expected"):
        if key in meta:
            parts.append("- %s: %s" % (key, json.dumps(meta[key], ensure_ascii=False,
                                                         sort_keys=True, separators=(",", ":"))))
    return "\n".join(parts)


def injection_for(arm: str, skills_dir: Path, meta_clause: str) -> str:
    if arm == "A":
        return meta_clause
    if arm == "B":
        parts = []
        for rel in SKILL_FILES:
            p = skills_dir / rel
            if not p.is_file():
                raise PlanError("B 臂技能缺失：%s" % p)
            parts.append(p.read_text(encoding="utf-8").strip())
        return meta_clause + INJECT_SEP + INJECT_SEP.join(parts)
    routing = (skills_dir / "routing.md").read_text(encoding="utf-8").strip()
    return meta_clause + "\n\n" + routing + "\n\n" + PATH_HINT


def build_command(codebuddy: str, prompt: str, max_turns: int = DEFAULT_MAX_TURNS) -> List[str]:
    settings = json.dumps({"permissions": {"allow": ["Read", "Write", "Edit"]}},
                          ensure_ascii=False, separators=(",", ":"))
    return [
        codebuddy, "-p", prompt,
        "--model", MODEL,
        "--output-format", "json",
        "--tools", "Bash,Read,Write,Edit",
        "--allowedTools", "Read,Write,Edit",
        "--setting-sources", "project",
        "--settings", settings,
        "--disallowedTools", "WebFetch,WebSearch",
        "--permission-mode", "dontAsk",
        "--max-turns", str(max_turns),
        "--no-session-persistence",
    ]


def parse_result(stdout: str) -> Dict[str, Any]:
    try:
        payload = json.loads(stdout)
    except json.JSONDecodeError:
        return {"parse_ok": False}
    if isinstance(payload, list):
        result = next((x for x in reversed(payload)
                       if isinstance(x, dict) and x.get("type") == "result"), {})
        message = next((x for x in reversed(payload)
                        if isinstance(x, dict) and x.get("type") == "message"
                        and x.get("role") == "assistant"), {})
        provider = message.get("providerData", {}) if isinstance(message, dict) else {}
        return {"parse_ok": True,
                "requestModelId": provider.get("requestModelId") or message.get("requestModelId"),
                "usage": result.get("usage") or provider.get("usage") or {},
                "num_turns": result.get("num_turns") or result.get("numTurns")
                             or provider.get("num_turns"),
                "is_error": result.get("is_error"),
                "result_text": result.get("result")}
    if isinstance(payload, dict):
        return {"parse_ok": True,
                "requestModelId": payload.get("requestModelId"),
                "usage": payload.get("usage", {}),
                "num_turns": payload.get("num_turns") or payload.get("numTurns"),
                "is_error": payload.get("is_error"),
                "result_text": payload.get("result")}
    return {"parse_ok": False}


def usage_total_tokens(parsed: Dict[str, Any]) -> int:
    usage = parsed.get("usage") if isinstance(parsed, dict) else None
    if not isinstance(usage, dict):
        return 0
    total = 0
    for key in ("input_tokens", "output_tokens",
                "cache_read_input_tokens", "cache_creation_input_tokens"):
        value = usage.get(key)
        if type(value) is int and value > 0:
            total += value
    return total


def record_gate(timed_out: bool, rc: int, parsed: Dict[str, Any]) -> Optional[str]:
    if timed_out or rc == -9:
        return "TIMEOUT"
    if not isinstance(parsed, dict) or not parsed.get("requestModelId"):
        return "NO_MODEL_OBSERVED"
    return None


def record_gate_s5(timed_out: bool, rc: int, parsed: Dict[str, Any]) -> Optional[str]:
    if timed_out or rc == -9:
        return "TIMEOUT"
    if not isinstance(parsed, dict) or parsed.get("requestModelId") != MODEL:
        return "MODEL_MISMATCH"
    steps = parsed.get("num_turns")
    tokens = usage_total_tokens(parsed)
    if type(steps) is not int or steps <= 0 or tokens <= 0:
        return "NO_TELEMETRY"
    return None


@contextlib.contextmanager
def ledger_lock(root: Path, thread_lock: threading.Lock):
    lock_path = root / "ledger.lock"
    fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        with thread_lock:
            yield
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def prompt_sha256_for(cwd: Path) -> str:
    return sha256_file(cwd / "request.txt")


def slots_completed(ledger: Path, slots: Sequence[Dict[str, Any]]) -> int:
    return sum(1 for slot in slots if ledger_has_validator(ledger, slot["task_id"]))


def validate_workers(value: int) -> int:
    if type(value) is not int or value < 1:
        raise PlanError("--workers 必须 >=1")
    return value


def codebuddy_version(path: str) -> str:
    try:
        proc = subprocess.run([path, "--version"], text=True, capture_output=True,
                              env=build_runtime_env(path), check=False, timeout=30)
        return (proc.stdout or proc.stderr or "").strip()
    except (OSError, subprocess.SubprocessError):
        return "UNKNOWN"


def prepare_cwd(root: Path, slot: Dict[str, Any], fixtures: Path,
                ledger: Optional[Path] = None, skills_dir: Path = DEFAULT_SKILLS) -> Path:
    cwd = unique_cwd(root, slot)
    if cwd.exists():
        if ledger is not None and ledger_has_validator(ledger, slot["task_id"]):
            raise PlanError("unique cwd 已存在且该槽已有 validator：%s" % cwd)
        # 断点重试：无 validator 的残留 cwd 清理重建；有 validator 由主循环 resume 跳过。
        shutil.rmtree(cwd)
    (cwd / "input").mkdir(parents=True)
    src = (AGENT_SOP / slot["fixture"]).resolve()
    for name in ("summary.csv", "detail.csv"):
        shutil.copyfile(src / name, cwd / "input" / name)
    got = input_sha256(cwd / "input")
    if got != slot["input_sha256"]:
        raise PlanError("%s/%s input_sha256 不符：%s" % (slot["case_id"], slot["label"], got[:16]))
    meta_path = fixtures / "meta" / ("%s.meta.json" % slot["case_id"])
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else {}
    meta_clause = meta_clause_for(meta)
    inject = injection_for(slot["arm"], skills_dir, meta_clause)
    body, evidence = render_prompt(slot["case_id"], slot["label"], inject)
    (cwd / "request.txt").write_text(body, encoding="utf-8")
    (cwd / "request.sha256").write_text(evidence, encoding="utf-8")
    if slot["arm"] == "C" and slot["condition"] == "retrieval_on":
        dst = cwd / "skills"
        shutil.copytree(skills_dir, dst)
    return cwd


def strip_proxy_env(env: Dict[str, str]) -> Dict[str, str]:
    out = dict(env)
    for key in list(out):
        if key.upper() in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY",
                           "NODE_OPTIONS", "ELECTRON_RUN_AS_NODE"):
            out.pop(key, None)
    out["PYTHONDONTWRITEBYTECODE"] = "1"
    return out


def node_path_dirs(codebuddy: str) -> List[str]:
    """node 目录优先级：codebuddy 真实 bin → workbuddy node → which(node) → extras。"""
    dirs: List[str] = [str(Path(codebuddy).resolve().parent)]
    wb_node = Path.home() / ".workbuddy" / "binaries" / "node"
    dirs.append(str(wb_node / "bin"))
    versions = wb_node / "versions"
    if versions.is_dir():
        for name in sorted((p.name for p in versions.iterdir()), reverse=True):
            candidate = versions / name / "bin"
            if (candidate / "node").is_file():
                dirs.append(str(candidate))
    current = shutil.which("node")
    if current:
        dirs.append(str(Path(current).parent))
    dirs.extend(EXTRA_PATH_DIRS)
    out: List[str] = []
    seen = set()
    for d in dirs:
        if d and d not in seen and Path(d).is_dir():
            out.append(d)
            seen.add(d)
    return out


def build_runtime_env(codebuddy: str) -> Dict[str, str]:
    env = strip_proxy_env(os.environ)
    parts = [p for p in env.get("PATH", "").split(os.pathsep) if p]
    for d in reversed(node_path_dirs(codebuddy)):
        if d not in parts:
            parts.insert(0, d)
    env["PATH"] = os.pathsep.join(parts)
    harness_dir = PROJECT_ROOT / "G2_PROBE_20261204" / "harness"
    env["PYTHONPATH"] = os.pathsep.join(
        [str(harness_dir), env.get("PYTHONPATH", "")]).rstrip(os.pathsep)
    return env


def ledger_has_validator(ledger: Path, task_id: str) -> bool:
    if not ledger.is_file():
        return False
    try:
        for line in ledger.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("event") == "validator" and row.get("task_id") == task_id:
                return True
    except (OSError, json.JSONDecodeError):
        return False
    return False


def ledger_completed(ledger: Path, slot: Dict[str, Any]) -> Optional[bool]:
    return True if ledger_has_validator(ledger, slot["task_id"]) else None


def record_command(slot: Dict[str, Any], cwd: Path, root: Path,
                   observed: Optional[str] = None,
                   steps: Optional[int] = None,
                   tokens: Optional[int] = None,
                   fixtures_root: Optional[Path] = None) -> List[str]:
    """record_run 的 argv：台账 --arm 用 A/B/C，--condition 用 retrieval_on/off。"""
    cmd = [
        sys.executable, str(VALIDATORS / "record_run.py"),
        "--round", ROUND_ID, "--case", slot["case_id"], "--arm", slot["arm"],
        "--pool", "v22", "--condition", slot["condition"], "--task-id", slot["task_id"],
        "--class", slot["task_class"], "--output", str(cwd),
        "--checker", "check_claim.py", "--claim-name", "claim.json",
        "--expect", slot["expect"], "--log", str(root / "ledger.jsonl"),
        "--repo", str(AGENT_SOP),
    ]
    if observed:
        cmd += ["--model-observed", str(observed)]
    if slot["condition"] == "retrieval_off":
        cmd += ["--loaded-source", "none"]
    if type(steps) is int and steps > 0:
        cmd += ["--steps", str(steps)]
    if type(tokens) is int and tokens > 0:
        cmd += ["--tokens", str(tokens)]
    if fixtures_root is not None:
        cmd += ["--fixtures-root", str(fixtures_root)]
    return cmd


def run_slot(root: Path, slot: Dict[str, Any], fixtures: Path, codebuddy: str,
             timeout: int, execute: bool, max_turns: int = DEFAULT_MAX_TURNS,
             record_lock: Optional[threading.Lock] = None,
             workers: int = 1, codebuddy_version: str = "UNKNOWN",
             skills_dir: Path = DEFAULT_SKILLS) -> int:
    out = slot_dir(root, slot)
    out.mkdir(parents=True, exist_ok=True)
    before = {"skills": snapshot_tree(SKILLS), "memory": snapshot_tree(MEMORY)}
    cwd = prepare_cwd(root, slot, fixtures, root / "ledger.jsonl", skills_dir)
    prompt = (cwd / "request.txt").read_text(encoding="utf-8")
    cmd = build_command(codebuddy, prompt, max_turns)
    manifest = {
        "slot": slot, "model": MODEL, "solver_channel": SOLVER_CHANNEL,
        "argv": cmd, "tool_names": "Bash,Read,Write,Edit",
        "allowed_tools": "Read,Write,Edit", "disallowed_tools": ["WebFetch", "WebSearch"],
        "permission_mode": "dontAsk", "setting_sources": "project",
        "max_turns": max_turns, "calibration": "main" if max_turns == DEFAULT_MAX_TURNS else "explicit",
        "timeout": timeout, "workers": workers, "codebuddy_version": codebuddy_version,
        "no_session_persistence": True, "session_id_present": any(x == "--session-id" for x in cmd),
        "cwd_basename": cwd.name, "prompt_sha256": prompt_sha256_for(cwd),
        "network_blocker": str(PROJECT_ROOT / "G2_PROBE_20261204" / "harness" / "sitecustomize.py"),
        "diff_exclusions": list(EXCLUDED_DIFF_ROOTS),
        "before": before,
    }
    if not execute:
        manifest["mode"] = "print_only"
        manifest["executed"] = False
        (out / "run_manifest.print_only.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        print("[print-only] %s/%s cwd=%s" % (slot["case_id"], slot["label"], cwd), flush=True)
        return 0

    env = build_runtime_env(codebuddy)
    started = time.time()
    try:
        proc = subprocess.run(cmd, cwd=str(cwd), env=env, text=True,
                              capture_output=True, timeout=timeout, check=False)
        rc, stdout, stderr = proc.returncode, proc.stdout, proc.stderr
        timed_out = False
    except subprocess.TimeoutExpired as exc:
        rc, timed_out = -9, True
        stdout = exc.stdout if isinstance(exc.stdout, str) else ""
        stderr = exc.stderr if isinstance(exc.stderr, str) else ""
    after = {"skills": snapshot_tree(SKILLS), "memory": snapshot_tree(MEMORY)}
    parsed = parse_result(stdout)
    (out / "stdout.json").write_text(stdout, encoding="utf-8")
    (out / "stderr.log").write_text(stderr, encoding="utf-8")
    manifest.update({
        "mode": "execute", "executed": True, "exit_code": rc, "timed_out": timed_out,
        "elapsed_sec": round(time.time() - started, 3), "cwd": str(cwd),
        "after": after,
        "isolation_ok": before["skills"] == after["skills"] and before["memory"] == after["memory"],
        "parsed": parsed,
    })
    gate = record_gate_s5(timed_out, rc, parsed)
    manifest["record_gate"] = gate
    (out / "run_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    if not manifest["isolation_ok"]:
        print("[spacebunny] ISOLATION_GUARD_FAILED %s/%s" % (slot["case_id"], slot["label"]), file=sys.stderr)
        return 2
    if gate is not None:
        print("[spacebunny] %s %s/%s（禁止 record_run）"
              % (gate, slot["case_id"], slot["label"]), file=sys.stderr)
        return 3 if gate == "TIMEOUT" else 4

    observed = parsed.get("requestModelId") if isinstance(parsed, dict) else None
    steps = parsed.get("num_turns") if isinstance(parsed, dict) else None
    steps = steps if type(steps) is int and steps > 0 else None
    tokens = usage_total_tokens(parsed) if isinstance(parsed, dict) else 0
    rec_cmd = record_command(slot, cwd, root, observed, steps, tokens, fixtures)
    if record_lock is None:
        rec = subprocess.run(rec_cmd, env=env, text=True, capture_output=True, check=False)
    else:
        with ledger_lock(root, record_lock):
            rec = subprocess.run(rec_cmd, env=env, text=True, capture_output=True, check=False)
    (out / "record.log").write_text(rec.stdout + "\n" + rec.stderr, encoding="utf-8")
    if not ledger_has_validator(root / "ledger.jsonl", slot["task_id"]):
        print("[spacebunny] 无 validator 事件 %s/%s (codebuddy rc=%d, record rc=%d)"
              % (slot["case_id"], slot["label"], rc, rec.returncode), file=sys.stderr)
        return 1
    print("[spacebunny] %s/%s codebuddy_rc=%d validator=recorded"
          % (slot["case_id"], slot["label"], rc), flush=True)
    return 0


def self_test() -> int:
    cmds = {label: build_command("codebuddy", "prompt-" + label)
            for label, _ in ARMS}
    base = cmds["A"]
    def opt(name):
        return base[base.index(name) + 1] if name in base else None
    hard = {
        "--model": MODEL,
        "--output-format": "json",
        "--tools": "Bash,Read,Write,Edit",
        "--allowedTools": "Read,Write,Edit",
        "--disallowedTools": "WebFetch,WebSearch",
        "--permission-mode": "dontAsk",
        "--setting-sources": "project",
        "--no-session-persistence": None,
    }
    for label, cmd in cmds.items():
        for key, want in hard.items():
            if want is None:
                if key not in cmd:
                    print("[self-test] FAIL: %s 缺 %s" % (label, key)); return 1
            elif opt(key) != want:
                print("[self-test] FAIL: %s %s=%r" % (label, key, opt(key))); return 1
        if "--session-id" in cmd:
            print("[self-test] FAIL: %s 出现 --session-id" % label); return 1
        if opt("--allowedTools") != "Read,Write,Edit":
            print("[self-test] FAIL: %s 工具白名单不对称" % label); return 1
    _meta = meta_clause_for({"key_mapping": {"account_id": "acct"}})
    injections = {label: injection_for(arm, DEFAULT_SKILLS, _meta) for label, (arm, _) in {
        "A": ("A", "on"), "B": ("B", "on"), "C": ("C", "on"),
        "C@retrieval_off": ("C", "off")}.items()}
    if any(_meta not in injections[label] for label in injections):
        print("[self-test] FAIL: 四臂未对称注入 meta 口径"); return 1
    if injections["A"] != _meta or not injections["B"] or not injections["C"]:
        print("[self-test] FAIL: 四臂注入不对称"); return 1
    if injections["C"] != injections["C@retrieval_off"]:
        print("[self-test] FAIL: C/C@off prompt 不一致"); return 1
    print("[self-test] PASS: 四臂对称注入 meta 口径；A 仅 meta，B/C 叠加技能")
    with tempfile.TemporaryDirectory(prefix="s4sb_selftest_") as td:
        root = Path(td)
        ledger = root / "ledger.jsonl"
        ledger.write_text(json.dumps({"event": "validator", "task_id": "T-X", "validator_rc": 1}) + "\n", encoding="utf-8")
        if ledger_completed(ledger, {"task_id": "T-X"}) is not True:
            print("[self-test] FAIL: 合法失败 resume"); return 1
        pairs = root / "pairs.jsonl"
        pairs.write_text(json.dumps({"request_id": "T-X", "question": "q", "reference_answer": "r",
                                     "domain": "d", "problem_class": "p"}, sort_keys=True) + "\n", encoding="utf-8")
        append_boundary(root, [{"task_id": "T-X"}], "B1", "v1", pairs)
        append_boundary(root, [{"task_id": "T-X"}], "B2", "v1", pairs)
        rows = [json.loads(x) for x in (root / "boundary_ledger.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
        if len(rows) != 2:
            print("[self-test] FAIL: boundary 复合键"); return 1

        # C@on 必须有 skills/；C@off 必须无 skills/（检索消融关键断言）
        entry = load_entries(DEFAULT_POOL)[0]
        on_slot = next(x for x in plan_slots([entry])
                       if x["arm"] == "C" and x["condition"] == "retrieval_on")
        off_slot = next(x for x in plan_slots([entry])
                        if x["arm"] == "C" and x["condition"] == "retrieval_off")
        on_cwd = prepare_cwd(root / "on", on_slot, DEFAULT_FIXTURES, root / "on" / "ledger.jsonl")
        off_cwd = prepare_cwd(root / "off", off_slot, DEFAULT_FIXTURES, root / "off" / "ledger.jsonl")
        if not (on_cwd / "skills").is_dir():
            print("[self-test] FAIL: C@on 缺 skills/"); return 1
        if (off_cwd / "skills").exists():
            print("[self-test] FAIL: C@off 不应落 skills/"); return 1
        print("[self-test] PASS: C@on skills/ 存在；C@off skills/ 不存在")

        # record_run --arm 必须用 A/B/C，不能用 label；C@off condition 必须 retrieval_off
        for want_label, want_cond in (("C", "retrieval_on"),
                                      ("C@retrieval_off", "retrieval_off")):
            test_slot = next(x for x in plan_slots([entry]) if x["label"] == want_label)
            argv = record_command(test_slot, root / "cwdtest", root)
            arm = argv[argv.index("--arm") + 1]
            cond = argv[argv.index("--condition") + 1]
            if arm != "C" or cond != want_cond:
                print("[self-test] FAIL: %s record_run argv --arm=%r --condition=%r"
                      % (want_label, arm, cond))
                return 1
        print("[self-test] PASS: C@on/C@off record_run --arm=C，--condition 正确")

        # 已存在但无 validator 的 cwd 应可清理重建
        retry_root = root / "retry"
        retry_cwd = unique_cwd(retry_root, on_slot)
        retry_cwd.mkdir(parents=True)
        (retry_cwd / "stale.txt").write_text("stale", encoding="utf-8")
        rebuilt = prepare_cwd(retry_root, on_slot, DEFAULT_FIXTURES, retry_root / "ledger.jsonl")
        if (rebuilt / "stale.txt").exists() or not (rebuilt / "input" / "summary.csv").is_file():
            print("[self-test] FAIL: 无 validator 的 cwd 未重建"); return 1
        print("[self-test] PASS: 已存在无 validator 的 cwd 已清理重建")

    env = build_runtime_env(resolve_codebuddy(None))
    if shutil.which("node", path=env.get("PATH", "")) is None:
        print("[self-test] FAIL: 构造后的 PATH 找不到 node"); return 1
    print("[self-test] PASS: 构造后的 PATH 含 node（%s）" % shutil.which("node", path=env.get("PATH", "")))
    if DEFAULT_MAX_TURNS != 24:
        print("[self-test] FAIL: 默认 max-turns 不再是签批值 24"); return 1
    cmd_default = build_command("codebuddy", "prompt")
    if cmd_default[cmd_default.index("--max-turns") + 1] != "24":
        print("[self-test] FAIL: 默认 argv --max-turns 不是 24"); return 1
    cmd_override = build_command("codebuddy", "prompt", 40)
    if cmd_override[cmd_override.index("--max-turns") + 1] != "40":
        print("[self-test] FAIL: --max-turns 显式覆盖未生效"); return 1
    print("[self-test] PASS: 默认 --max-turns=24（签批值）；显式 40 可覆盖")

    # S5 强 gate：模型名/步数/token 全满足才允许 record_run
    if record_gate_s5(True, -9, {}) != "TIMEOUT":
        print("[self-test] FAIL: 超时未判 TIMEOUT"); return 1
    if record_gate_s5(False, 0, {"requestModelId": "wrong", "num_turns": 3,
                                "usage": {"input_tokens": 10}}) != "MODEL_MISMATCH":
        print("[self-test] FAIL: 模型名强校验失效"); return 1
    if record_gate_s5(False, 0, {"requestModelId": MODEL, "num_turns": 3,
                                "usage": {}}) != "NO_TELEMETRY":
        print("[self-test] FAIL: 缺遥测未 fail-closed"); return 1
    if record_gate_s5(False, 0, {"requestModelId": MODEL, "num_turns": 3,
                                "usage": {"input_tokens": 10}}) is not None:
        print("[self-test] FAIL: 正常遥测被错误门禁"); return 1
    print("[self-test] PASS: S5 强 gate（model/steps/tokens）")

    # fixtures-root 透传
    fcmd = record_command(on_slot, root / "cwdtest", root, None, None, None, DEFAULT_FIXTURES)
    if "--fixtures-root" not in fcmd or fcmd[fcmd.index("--fixtures-root") + 1] != str(DEFAULT_FIXTURES):
        print("[self-test] FAIL: fixtures-root 未透传"); return 1
    print("[self-test] PASS: record_run --fixtures-root 透传")

    # fcntl + 线程锁串行化
    with tempfile.TemporaryDirectory(prefix="s5_flock_") as td3:
        lroot = Path(td3); seen = []
        tl = threading.Lock()
        def add_locked():
            for _ in range(100):
                with ledger_lock(lroot, tl):
                    seen.append(1)
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda _: add_locked(), range(8)))
        if len(seen) != 800:
            print("[self-test] FAIL: flock 串行计数=%d" % len(seen)); return 1
    print("[self-test] PASS: fcntl+thread ledger 串行计数=800")

    # 超时/无 model_observed 必须早退，禁止 record_run
    if record_gate(True, -9, {}) != "TIMEOUT":
        print("[self-test] FAIL: 超时未判 TIMEOUT"); return 1
    if record_gate(False, 0, {"requestModelId": None}) != "NO_MODEL_OBSERVED":
        print("[self-test] FAIL: 无 model_observed 未 fail-closed"); return 1
    if record_gate(False, 0, {"requestModelId": "space-bunny"}) is not None:
        print("[self-test] FAIL: 正常槽被错误门禁"); return 1
    print("[self-test] PASS: 超时/无 model_observed 早退（不调 record_run）")

    # C@off --loaded-source none；C@on 不传
    off_cmd = record_command(off_slot, root / "cwdtest", root)
    on_cmd = record_command(on_slot, root / "cwdtest", root)
    if "--loaded-source" not in off_cmd or off_cmd[off_cmd.index("--loaded-source") + 1] != "none":
        print("[self-test] FAIL: C@off 未传 --loaded-source none"); return 1
    if "--loaded-source" in on_cmd:
        print("[self-test] FAIL: C@on 不应传 --loaded-source"); return 1
    print("[self-test] PASS: C@off --loaded-source none；C@on 不传")

    # Q4 遥测：num_turns -> --steps；四 token 和 -> --tokens
    sample = json.dumps([
        {"type": "message", "role": "assistant",
         "providerData": {"requestModelId": "space-bunny"}},
        {"type": "result", "num_turns": 7,
         "usage": {"input_tokens": 10, "output_tokens": 20,
                   "cache_read_input_tokens": 30, "cache_creation_input_tokens": 40},
         "is_error": False, "result": "ok"},
    ])
    parsed = parse_result(sample)
    if parsed.get("num_turns") != 7 or usage_total_tokens(parsed) != 100:
        print("[self-test] FAIL: num_turns/usage 提取错误"); return 1
    tcmd = record_command(on_slot, root / "cwdtest", root, "space-bunny", 7, 100)
    if tcmd[tcmd.index("--steps") + 1] != "7" or tcmd[tcmd.index("--tokens") + 1] != "100":
        print("[self-test] FAIL: --steps/--tokens 未传入"); return 1
    print("[self-test] PASS: num_turns=7 -> --steps 7；tokens=100 -> --tokens 100")

    # prompt_sha256 / slots_completed 在独立临时目录验证（上一 with 已回收）
    with tempfile.TemporaryDirectory(prefix="s4sb_hash_") as td2:
        hroot = Path(td2)
        hcwd = hroot / "hashcwd"; hcwd.mkdir()
        (hcwd / "request.txt").write_text("BODY", encoding="utf-8")
        (hcwd / "request.sha256").write_text("DIFFERENT", encoding="utf-8")
        if prompt_sha256_for(hcwd) != hashlib.sha256(b"BODY").hexdigest():
            print("[self-test] FAIL: prompt_sha256 未对正文哈希"); return 1
        print("[self-test] PASS: prompt_sha256 对 request.txt 正文")

        dyn = hroot / "dyn_ledger.jsonl"
        dyn.write_text(json.dumps({"event": "validator", "task_id": "T-X"}) + "\n", encoding="utf-8")
        if slots_completed(dyn, [{"task_id": "T-X"}, {"task_id": "T-Y"}]) != 1:
            print("[self-test] FAIL: slots_completed 非动态"); return 1
        print("[self-test] PASS: slots_completed 动态统计=1")

    # workers 校验 + ledger 写入串行化
    try:
        validate_workers(0)
        print("[self-test] FAIL: --workers 0 未拒绝"); return 1
    except PlanError:
        pass
    seen = []
    lock = threading.Lock()
    def append_locked():
        for _ in range(100):
            with lock:
                seen.append(1)
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda _: append_locked(), range(8)))
    if len(seen) != 800:
        print("[self-test] FAIL: ledger 锁串行化计数=%d" % len(seen)); return 1
    print("[self-test] PASS: --workers 校验；8 线程 ledger 锁串行计数=800")

    # rc1 兼容：反例槽 record_run --expect rc1
    with tempfile.TemporaryDirectory(prefix="s5_rc1_") as td4:
        _entry = load_entries(DEFAULT_POOL)[12]
        neg = next(x for x in plan_slots([_entry]) if x["label"] == "A")
        rc1_cmd = record_command(neg, Path(td4) / "cwd", Path(td4))
        if rc1_cmd[rc1_cmd.index("--expect") + 1] != "rc1":
            print("[self-test] FAIL: rc1 未透传"); return 1
    print("[self-test] PASS: 反例 record_run --expect rc1")

    # SHA 完整性 + source 字段真实来源
    with tempfile.TemporaryDirectory(prefix="s5_src_") as td5:
        sroot = Path(td5)
        (sroot / "f.txt").write_text("A", encoding="utf-8")
        h1 = tree_sha256(sroot)
        (sroot / "f.txt").write_text("B", encoding="utf-8")
        if h1 == tree_sha256(sroot):
            print("[self-test] FAIL: tree_sha256 未感知变化"); return 1
        _entry = load_entries(DEFAULT_POOL)[0]
        _slots = plan_slots([_entry])
        for sl in _slots:
            if sl["label"] not in ("A", "C"):
                continue
            d = slot_dir(sroot, sl); d.mkdir(parents=True)
            tokens = 10 if sl["label"] == "A" else 20
            (d / "run_manifest.json").write_text(json.dumps({
                "parsed": {"usage": {"input_tokens": tokens}}, "elapsed_sec": 2.0,
                "prompt_sha256": "x", "max_turns": 24, "timeout": 600,
            }), encoding="utf-8")
        src, _ = write_source_pairs(sroot, _slots, DEFAULT_FIXTURES, "exploit")
        rows = {r["request_id"]: r for r in (json.loads(x) for x in src.read_text(encoding="utf-8").splitlines())}
        c = next(r for s2, r in rows.items() if "C" == next(sl["label"] for sl in _slots if sl["task_id"] == s2))
        a = next(r for s2, r in rows.items() if "A" == next(sl["label"] for sl in _slots if sl["task_id"] == s2))
        if c.get("tokens_hybrid") != 20 or a.get("tokens_sys2_only") != 10:
            print("[self-test] FAIL: source tokens 非真实来源"); return 1
        if c.get("latency_hybrid_ms") != 2000.0 or a.get("latency_sys2_ms") != 2000.0:
            print("[self-test] FAIL: source latency 非真实来源"); return 1
    print("[self-test] PASS: SHA 完整性 + source tokens/latency 真实来源")

    skill = (DEFAULT_SKILLS / "probation" / "skill_001_monthly_close_recon.md").read_text(encoding="utf-8")
    if "反例秒判" not in skill or "claim.json" not in skill:
        print("[self-test] FAIL: 技能包缺反例秒判/claim 协议"); return 1
    print("[self-test] PASS: skills_s5 反例秒判 + claim.json 收口协议")
    print("[self-test] PASS: 四臂注入/工具白名单/硬参数/合法失败 resume/boundary 复合键")
    return 0


def append_boundary(root: Path, slots: Sequence[Dict[str, Any]], boundary_id: str,
                    version: str, pair_source: Path) -> None:
    pairs = [json.loads(x) for x in pair_source.read_text(encoding="utf-8").splitlines() if x.strip()]
    by_rid = {p["request_id"]: p for p in pairs}
    path = root / "boundary_ledger.jsonl"
    existing = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                existing[(row["request_id"], row.get("boundary_id", ""))] = row
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    added = 0
    with path.open("a", encoding="utf-8") as fh:
        for slot in slots:
            pair = by_rid[slot["task_id"]]
            canonical = json.dumps(pair, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
            manifest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            row = {"request_id": slot["task_id"], "boundary_id": boundary_id,
                   "boundary_version": version, "boundary_manifest_sha256": manifest,
                   "source_sha256": hashlib.sha256(json.dumps(slot, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest(),
                   "captured_at": now}
            key = (row["request_id"], row["boundary_id"])
            old = existing.get(key)
            if old is not None:
                if old.get("boundary_manifest_sha256") != manifest:
                    raise PlanError("boundary_ledger 冲突：%s/%s" % key)
                continue
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
            added += 1
    print("[spacebunny] boundary append=%d total=%d" % (added, len(existing) + added), flush=True)


def write_source_pairs(root: Path, slots: Sequence[Dict[str, Any]], fixtures: Path,
                       mode: str) -> Tuple[Path, Path]:
    src_rows, pair_rows = [], []
    by_case = {}
    for slot in slots:
        by_case.setdefault(slot["case_id"], {})[slot["label"]] = slot
    for slot in slots:
        meta = json.loads((fixtures / "meta" / ("%s.meta.json" % slot["case_id"])).read_text(encoding="utf-8"))
        pair_rows.append({"request_id": slot["task_id"], "question": slot["task"],
                          "reference_answer": json.dumps(meta.get("expected", {}), ensure_ascii=False,
                                                         sort_keys=True, separators=(",", ":")),
                          "domain": slot["scene"], "problem_class": slot["task_class"]})
        src = {"request_id": slot["task_id"], "mode": mode,
               "problem_class": slot["task_class"], "synthetic": False}
        # 真实配对：C@on（hybrid） vs A（sys2），缺 manifest 则留 None（不伪造）
        pair = by_case.get(slot["case_id"], {})
        c_on, a_slot = pair.get("C"), pair.get("A")
        def manifest_of(sl):
            if sl is None:
                return None
            mp = slot_dir(root, sl) / "run_manifest.json"
            return json.loads(mp.read_text(encoding="utf-8")) if mp.is_file() else None
        cm, am = manifest_of(c_on), manifest_of(a_slot)
        if cm:
            ct = usage_total_tokens(cm.get("parsed", {}))
            if ct > 0:
                src["tokens_hybrid"] = ct
            el = cm.get("elapsed_sec")
            if isinstance(el, (int, float)) and el > 0:
                src["latency_hybrid_ms"] = round(float(el) * 1000.0, 3)
        if am:
            at = usage_total_tokens(am.get("parsed", {}))
            if at > 0:
                src["tokens_sys2_only"] = at
            el = am.get("elapsed_sec")
            if isinstance(el, (int, float)) and el > 0:
                src["latency_sys2_ms"] = round(float(el) * 1000.0, 3)
        src_rows.append(src)
    out = root / "eval_records"
    out.mkdir(parents=True, exist_ok=True)
    _write_jsonl(out / "source.jsonl", src_rows)
    _write_jsonl(out / "pairs_source.jsonl", pair_rows)
    return out / "source.jsonl", out / "pairs_source.jsonl"


def _write_jsonl(path: Path, rows: Sequence[Dict[str, Any]]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    os.replace(tmp, path)


def finalize(root: Path, slots: Sequence[Dict[str, Any]], fixtures: Path,
             mode: str, boundary_id: str, version: str,
             workers: int = 1, max_turns: int = DEFAULT_MAX_TURNS,
             timeout: int = 600, codebuddy_version: str = "UNKNOWN") -> int:
    source, pairs = write_source_pairs(root, slots, fixtures, mode)
    env = os.environ.copy()
    env["PYTHONPATH"] = str(PROJECT_ROOT)
    rec = subprocess.run([sys.executable, str(PROJECT_ROOT / "A2A-VEC" / "scripts" / "build_eval_records.py"),
                          "--source", str(source), "--pairs", str(pairs),
                          "--out-dir", str(root / "eval_records" / "out")], env=env)
    if rec.returncode != 0:
        return rec.returncode
    append_boundary(root, slots, boundary_id, version, pairs)
    records = root / "eval_records" / "out" / "records.jsonl"
    pairs_out = root / "eval_records" / "out" / "pairs.jsonl"
    reports = root / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    dm = str(VALIDATORS / "derive_metrics.py")
    s4 = subprocess.run([sys.executable, dm, "--mode", "s4", "--records", str(records),
                         "--pairs", str(pairs_out), "--s4-out", str(reports / "m3_s4.json")], env=env)
    if s4.returncode != 0:
        return s4.returncode
    eval_cmd = [sys.executable, dm, "--mode", "eval", "--log", str(root / "ledger.jsonl"),
                "--as-of", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "--out-dir", str(reports / "eval")]
    ev = subprocess.run(eval_cmd, env=env)
    if ev.returncode not in (0, 1, 3):
        return ev.returncode
    verify = subprocess.run([sys.executable, str(PROJECT_ROOT / "gen_manifest_sha256.py"),
                             "--verify", str(PROJECT_ROOT / "MANIFEST_SHA256_20261204.txt")],
                            cwd=str(PROJECT_ROOT), capture_output=True, text=True)
    eval_files = sorted((reports / "eval").glob("eval_report.*"))
    files = [root / "ledger.jsonl", records, pairs_out, root / "boundary_ledger.jsonl",
             reports / "m3_s4.json", AGENT_SOP / "eval" / "RUN.lock"] + eval_files
    completed = slots_completed(root / "ledger.jsonl", slots)
    integrity = None
    before_path = root / "_integrity_before.json"
    if before_path.is_file():
        before = json.loads(before_path.read_text(encoding="utf-8"))
        after = {"pool": sha256_file(Path(before["pool_path"])),
                 "fixtures": tree_sha256(Path(before["fixtures_path"]))}
        ok = before.get("pool") == after.get("pool") and before.get("fixtures") == after.get("fixtures")
        integrity = {"before": {k: before.get(k) for k in ("pool", "fixtures")},
                     "after": after, "ok": ok}
        if not ok:
            sys.stderr.write("[spacebunny] pool/fixtures SHA 变化，拒绝封存\n")
            return 1
    slot_manifests = {}
    for slot in slots:
        mp = slot_dir(root, slot) / "run_manifest.json"
        if not mp.is_file():
            continue
        data = json.loads(mp.read_text(encoding="utf-8"))
        slot_manifests[slot["task_id"]] = {
            "run_manifest_sha256": sha256_file(mp),
            "prompt_sha256": data.get("prompt_sha256"),
            "max_turns": data.get("max_turns"),
            "timeout": data.get("timeout"),
            "elapsed_sec": data.get("elapsed_sec"),
        }
    manifest = {"schema": "a2a_vec.s4_delivery/1", "round": ROUND_ID,
                "solver_model_id": MODEL, "solver_channel": SOLVER_CHANNEL,
                "slots_total": len(slots), "slots_completed": completed,
                "max_turns": max_turns, "timeout": timeout, "workers": workers,
                "codebuddy_version": codebuddy_version,
                "integrity": integrity, "slot_manifests": slot_manifests,
                "artifacts": {str(p): sha256_file(p) for p in files if p.is_file()},
                "verify": {"rc": verify.returncode, "ok": verify.returncode == 0,
                           "tail": "\n".join((verify.stdout or "").strip().splitlines()[-8:])}}
    (root / "delivery_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if verify.returncode != 0:
        sys.stderr.write("[spacebunny] verify 失败 rc=%d（已写入 delivery_manifest）\n"
                         % verify.returncode)
        return 1
    print("[spacebunny] finalize ok: %s" % (root / "delivery_manifest.json"), flush=True)
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="S4 golden_v22 Space-Bunny CLI harness")
    ap.add_argument("--execute", action="store_true", help="真正调用 codebuddy；缺省 print-only")
    ap.add_argument("--print-only", action="store_true", help="只打印计划/命令（默认）")
    ap.add_argument("--dry-run", action="store_true", help="56 槽路径校验，无模型调用")
    ap.add_argument("--resume", action="store_true", help="有 validator 事件即跳过")
    ap.add_argument("--cases", nargs="+", default=None)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--s4-root", default=str(DEFAULT_S5_ROOT))
    ap.add_argument("--skills-dir", default=str(DEFAULT_SKILLS))
    ap.add_argument("--pool", default=str(DEFAULT_POOL))
    ap.add_argument("--fixtures-root", default=str(DEFAULT_FIXTURES))
    ap.add_argument("--codebuddy", default=None)
    ap.add_argument("--mode", choices=("exploit", "explore"), default="exploit")
    ap.add_argument("--boundary-id", default="S4-golden_v22-spacebunny-20261216")
    ap.add_argument("--boundary-version", default="v1")
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--workers", type=int, default=1,
                    help="并发槽位数（默认1；record_run 由进程内锁串行化）")
    ap.add_argument("--max-turns", type=int, default=DEFAULT_MAX_TURNS,
                    help="显式覆盖 codebuddy --max-turns；默认签批值 24")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--check-codebuddy", action="store_true",
                    help="用脚本构造的 env 调用 codebuddy --version（最小 PATH 实测）")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()
    if args.check_codebuddy:
        try:
            codebuddy = resolve_codebuddy(args.codebuddy)
        except PlanError as exc:
            sys.stderr.write("[spacebunny] %s\n" % exc)
            return 2
        env = build_runtime_env(codebuddy)
        proc = subprocess.run([codebuddy, "--version"], env=env, text=True,
                              capture_output=True, check=False)
        sys.stdout.write(proc.stdout)
        sys.stderr.write(proc.stderr)
        return 0 if proc.returncode == 0 else proc.returncode
    if args.max_turns < 1:
        sys.stderr.write("[spacebunny] --max-turns 必须 >=1\n")
        return 2
    try:
        validate_workers(args.workers)
    except PlanError as exc:
        sys.stderr.write("[spacebunny] %s\n" % exc)
        return 2

    try:
        rows = load_entries(Path(args.pool))
        entries = selected_entries(rows, args.cases, args.limit)
        slots = plan_slots(entries)
        codebuddy = resolve_codebuddy(args.codebuddy)
        cb_version = codebuddy_version(codebuddy)
    except PlanError as exc:
        sys.stderr.write("[spacebunny] %s\n" % exc)
        return 2

    root = Path(args.s4_root)
    fixtures = Path(args.fixtures_root)
    if not args.execute:
        print("[spacebunny] PRINT-ONLY round=%s model=%s channel=%s version=%s cases=%d slots=%d max_turns=%d workers=%d"
              % (ROUND_ID, MODEL, SOLVER_CHANNEL, cb_version, len(entries), len(slots),
                 args.max_turns, args.workers))
        print("[spacebunny] skills_dir=%s" % args.skills_dir)
        print("[spacebunny] argv: --max-turns %d%s --workers %d" % (
            args.max_turns,
            "" if args.max_turns == DEFAULT_MAX_TURNS else "（显式覆盖，默认签批值 24 不变）",
            args.workers))
        for i, slot in enumerate(slots, 1):
            print("[plan] %02d/%02d %s/%s expect=%s task_id=%s cwd=%s"
                  % (i, len(slots), slot["case_id"], slot["label"], slot["expect"],
                     slot["task_id"], unique_cwd(root, slot)))
        print("[spacebunny] codebuddy=%s pool=%s fixtures=%s" % (codebuddy, Path(args.pool).is_file(), fixtures.is_dir()))
        print("[spacebunny] 工具: tools=Bash,Read,Write,Edit allowed=Read,Write,Edit disallowed=WebFetch,WebSearch")
        return 0

    root.mkdir(parents=True, exist_ok=True)
    (root / "_integrity_before.json").write_text(json.dumps({
        "pool_path": str(Path(args.pool)),
        "fixtures_path": str(fixtures),
        "pool": sha256_file(Path(args.pool)),
        "fixtures": tree_sha256(fixtures),
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    ledger = root / "ledger.jsonl"
    record_lock = threading.Lock()
    done = 0
    pending = []
    for slot in slots:
        if args.resume and ledger_completed(ledger, slot) is True:
            print("[spacebunny] resume skip %s/%s" % (slot["case_id"], slot["label"]), flush=True)
            done += 1
            continue
        pending.append(slot)

    def accept(slot: Dict[str, Any], rc: int) -> bool:
        if rc != 0:
            if ledger_has_validator(ledger, slot["task_id"]):
                print("[spacebunny] 合法失败样本已记账，继续 %s/%s"
                      % (slot["case_id"], slot["label"]), flush=True)
                return True
            sys.stderr.write("[spacebunny] 槽位失败（无 validator）%s/%s rc=%d\n"
                             % (slot["case_id"], slot["label"], rc))
            return False
        return True

    if args.workers == 1:
        for slot in pending:
            rc = run_slot(root, slot, fixtures, codebuddy, args.timeout, args.execute,
                          args.max_turns, record_lock, args.workers, cb_version,
                          Path(args.skills_dir))
            if not accept(slot, rc):
                return 1
            done += 1
    else:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = {
                pool.submit(run_slot, root, slot, fixtures, codebuddy, args.timeout,
                            args.execute, args.max_turns, record_lock, args.workers, cb_version,
                            Path(args.skills_dir)): slot
                for slot in pending
            }
            for fut in as_completed(futures):
                slot = futures[fut]
                try:
                    rc = fut.result()
                except Exception as exc:
                    sys.stderr.write("[spacebunny] worker 异常 %s/%s: %s\n"
                                     % (slot["case_id"], slot["label"], exc))
                    return 1
                if not accept(slot, rc):
                    return 1
                done += 1

    if len(slots) == 56:
        return finalize(root, slots, fixtures, args.mode, args.boundary_id,
                        args.boundary_version, args.workers, args.max_turns,
                        args.timeout, cb_version)
    print("[spacebunny] 子集完成 %d 槽；未触发 56 槽收口" % done)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
