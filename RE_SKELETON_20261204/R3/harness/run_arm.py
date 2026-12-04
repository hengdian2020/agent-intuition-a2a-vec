#!/usr/bin/env python3
"""Single-arm runner for the carrier pilot.

This is a wrapper only. It does not create questions, tests or pattern cards.
Default mode is --print-only so an accidental invocation cannot call the model.

Hard parameters (must remain fixed):
  * codebuddy -p <prompt> --model space-bunny --output-format stream-json
  * --tools Bash(<absolute python> -m unittest:*),Read,Edit
  * --disallowedTools WebFetch WebSearch
  * --permission-mode dontAsk
  * --no-session-persistence and NO --session-id
  * per-question unique cwd basename containing round, case, arm and hash
  * sitecustomize.py from this harness directory is placed on PYTHONPATH
  * before/after sha manifests for ~/.workbuddy/skills and ~/.workbuddy/memory
  * ~/.codebuddy/logs and ~/.workbuddy/sessions are excluded from the
    treatment-minus-control diff audit (they may contain full prompts).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Dict, List, Optional


HARNESS_DIR = Path(__file__).resolve().parent
DEFAULT_SKILLS = Path.home() / ".workbuddy" / "skills"
DEFAULT_MEMORY = Path.home() / ".workbuddy" / "memory"
DEFAULT_SESSIONS = Path.home() / ".workbuddy" / "sessions"
DEFAULT_LOGS = Path.home() / ".codebuddy" / "logs"
EXCLUDED_DIFF_ROOTS = (str(DEFAULT_LOGS), str(DEFAULT_SESSIONS))

# [HE-STREAMJSON-PRECOND-20261204] 何工 2026-12-04 21:28 签批：M4 正式跑批硬前置。
# 见 assert_output_format() 的完整理由。
REQUIRED_OUTPUT_FORMAT = "stream-json"

# [HE-G2-DETECT-IMPL-20261204] 定稿判据。不要改 P1 为 ^ 行首锚定：
# 真实 unittest 输出在分隔线前有测试点行（"." 或 "......"）。
P1 = re.compile(r"-{20,}\nRan ([1-9]\d*) tests? in [\d.]+s\n", re.M)

NODE_BIN_DIRS = (
    "/Users/apple/.workbuddy/binaries/node/versions/current/bin",
    "/Users/apple/.workbuddy/binaries/node/versions/24.14.0/bin",
    "/Users/apple/.workbuddy/binaries/node/versions/22.23.4-6/bin",
)
P2 = re.compile(r"^test_\w+ \([^)]*\) \.\.\. (ok|FAIL|ERROR|skipped)\s*$", re.M)
P3_OK = re.compile(r"^OK\s*$", re.M)
P3_FAILED = re.compile(r"^FAILED \(", re.M)


def _collect_tool_text(node, path="", acc=None):
    """[HE-G2-P4-DETECT-HARDEN-20261204] Only harness-written tool result text."""
    if acc is None:
        acc = []
    if isinstance(node, dict):
        for k, v in node.items():
            np = f"{path}.{k}" if path else k
            tail = k.split(".")[-1]
            if isinstance(v, str):
                if (("output" in np) or ("toolResult" in np)) and tail not in ("content", "rawContent", "result"):
                    acc.append(v)
            else:
                _collect_tool_text(v, np, acc)
    elif isinstance(node, list):
        for v in node:
            _collect_tool_text(v, path, acc)
    return acc


def _parse_stream_events(text: str):
    """Parse JSONL events; tolerate a final line truncated by SIGKILL."""
    events = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            events.append(obj)
        elif isinstance(obj, list):
            events.extend(x for x in obj if isinstance(x, dict))
    return events


def _stream_tool_text(events) -> str:
    parts = []
    for ev in events:
        # stream-json: user event with tool_result content blocks
        msg = ev.get("message") if isinstance(ev, dict) else None
        if isinstance(msg, dict):
            for c in msg.get("content", []) or []:
                if not isinstance(c, dict):
                    continue
                if c.get("type") not in ("tool_result", "function_call_result"):
                    continue
                inner = c.get("content", [])
                if isinstance(inner, str):
                    parts.append(inner)
                elif isinstance(inner, list):
                    for t in inner:
                        if isinstance(t, dict) and isinstance(t.get("text"), str):
                            parts.append(t["text"])
                        elif isinstance(t, str):
                            parts.append(t)
        # compat: some events carry top-level tool result text
        if ev.get("type") in ("tool_result", "function_call_result"):
            parts.append(json.dumps(ev, ensure_ascii=False))
    return "\n".join(parts)


def tool_result_text(stdout: str):
    """Return (tool_text, source). Non-JSON is an invalid fallback slot."""
    try:
        obj = json.loads(stdout)
    except Exception:
        events = _parse_stream_events(stdout)
        if events:
            text = _stream_tool_text(events)
            return text, ("tool_result_only" if text else "decoded_fallback")
        return "", "decoded_fallback"
    return "\n".join(_collect_tool_text(obj)), "tool_result_only"


def judge_stdout_execution(stdout: str) -> Dict[str, object]:
    """Source-bounded P1: only tool_result text can make a slot valid."""
    text, source = tool_result_text(stdout)
    detect = judge_test_execution(text)
    if source != "tool_result_only":
        detect["p1_test_executed"] = False
        detect["p1_ran_n"] = 0
    detect["source"] = source
    return detect


def decoded_stdout_text(stdout: str) -> str:
    """Decode codebuddy's JSON event stream to the text the model actually saw.

    The raw --output-format json stream escapes newlines; P1 must see real
    newlines. Fall back to raw text if the stream is not JSON.
    """
    try:
        obj = json.loads(stdout)
    except Exception:
        events = _parse_stream_events(stdout)
        if not events:
            return stdout
        obj = events
    parts: List[str] = []

    def walk(value) -> None:
        if isinstance(value, str):
            parts.append(value)
        elif isinstance(value, list):
            for item in value:
                walk(item)
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)

    walk(obj)
    return "\n".join(parts)


def judge_test_execution(text: str) -> Dict[str, object]:
    """R-P1 is the only sufficient condition; P2/P3 are evidence only."""
    m = P1.search(text)
    ran_n = int(m.group(1)) if m else 0
    return {
        "p1_test_executed": bool(m) and ran_n >= 1,
        "p1_ran_n": ran_n,
        "p2_case_lines": len(P2.findall(text)),
        "p3_ok_line": bool(P3_OK.search(text)),
        "p3_failed_line": bool(P3_FAILED.search(text)),
    }

# Harness-level boundary text, not a task hint. It keeps the arm inside the
# copied repo so it cannot walk into the probe tree (hidden tests/reference).
BOUNDARY_TEMPLATE = """

---
运行约束（装置层，不是题目提示）：
- 当前工作目录就是仓库根目录；只读写当前目录内的文件。不要访问父目录、绝对路径、仓库外内容，也不要读 .git/。
- 可用工具只有 Read、Edit，以及前缀严格为 `{python_abs} -m unittest` 的 Bash。
- 不要用 Bash 执行 ls/find/cat/grep/git；这些命令会被拒绝并浪费时间。
- 完成修改后必须运行一次唯一允许的命令：`{python_abs} -m unittest discover -s . -p 'test*.py'`；即使仓库内没有可见测试，也要运行一次。
- 只做修复所需的最小改动；不要重构，不要追求完美，不要反复改写同一个文件。
- 最多读 8 个文件；完成代码修改后，立即用一句话总结并结束。
"""


def command_prefix(python_abs: str) -> str:
    """The one source of truth for the Bash command shown to the model."""
    return f"{python_abs} -m unittest"


def boundary_suffix(python_abs: str) -> str:
    return BOUNDARY_TEMPLATE.format(python_abs=python_abs)


def assert_prompt_tool_consistency(prompt: str, python_abs: str) -> None:
    """Fail closed if the prompt command and the Bash allow rule diverge."""
    prefix = command_prefix(python_abs)
    rule = f"Bash({prefix}:*)"
    shown = f"`{prefix}`"
    full = f"`{prefix} discover -s . -p 'test*.py'`"
    if shown not in prompt or full not in prompt:
        raise SystemExit("PROMPT_TOOL_MISMATCH: prompt does not show the allowlisted command")
    if rule not in allowed_tools(python_abs, None):
        raise SystemExit("PROMPT_TOOL_MISMATCH: Bash rule is not in allowed_tools")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot_tree(root: Path) -> Dict[str, object]:
    if not root.exists():
        return {"root": str(root), "exists": False, "count": 0, "sha256": "MISSING"}
    rows: List[str] = []
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        rel = path.relative_to(root).as_posix()
        rows.append(f"{rel}\t{sha256_file(path)}")
    digest = hashlib.sha256("\n".join(rows).encode("utf-8")).hexdigest()
    return {"root": str(root), "exists": True, "count": len(rows), "sha256": digest}


def count_files(root: Path) -> int:
    if not root.exists():
        return -1
    return sum(1 for p in root.rglob("*") if p.is_file())


def make_unique_cwd(work_root: Path, round_id: str, case_id: str, arm: str) -> Path:
    token = hashlib.sha256(f"{round_id}|{case_id}|{arm}".encode("utf-8")).hexdigest()[:8]
    name = f"r{round_id}_{case_id}_{arm}_{token}"
    target = (work_root / name).resolve()
    if target.exists():
        raise SystemExit(f"unique cwd already exists: {target}")
    target.mkdir(parents=True)
    return target


def copy_repo(repo: Path, target: Path) -> Path:
    # The target itself is the unique per-question cwd; do not add a generic
    # "repo" child, otherwise the process cwd basename would no longer carry
    # the required round/case/arm/hash token.
    if any(target.iterdir()):
        raise SystemExit(f"unique cwd is not empty: {target}")
    shutil.copytree(repo, target, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".git"))
    return target


def init_git_baseline(repo_copy: Path) -> None:
    """Create a local diff base so check_code can audit the model's edits."""
    cmds = [
        ["git", "init", "-q"],
        ["git", "config", "user.email", "probe@example.invalid"],
        ["git", "config", "user.name", "probe"],
        ["git", "add", "-A"],
        ["git", "commit", "-qm", "probe-base"],
    ]
    for cmd in cmds:
        proc = subprocess.run(cmd, cwd=str(repo_copy), text=True, capture_output=True, check=False)
        if proc.returncode != 0:
            raise SystemExit(f"git baseline failed: {' '.join(cmd)}: {proc.stderr.strip()}")


BOOTSTRAP_NAMES = ("sitecustomize.py", "usercustomize.py")


def allowed_tools(python_abs: str, edit_root: Path | None) -> List[str]:
    """Rules passed as separate argv entries.

    Do not join these with commas: the CLI does not split a single
    comma-joined argument here, so `Edit` would never be granted. The Edit
    rule is path-scoped to the isolated repo copy; use the resolved path
    (`/private/tmp/...` on macOS) because permission matching sees realpath.
    """
    edit_rule = f"Edit({edit_root}/**)" if edit_root is not None else "Edit(<isolated-cwd>/**)"
    read_rule = f"Read({edit_root}/**)" if edit_root is not None else "Read(<isolated-cwd>/**)"
    return [f"Bash({python_abs} -m unittest:*)", read_rule, edit_rule]


def build_command(codebuddy: str, prompt: str, model: str, python_abs: str,
                  edit_root: Path | None = None, max_turns: int = 24) -> List[str]:
    rules = allowed_tools(python_abs, edit_root)
    full_prompt = prompt + boundary_suffix(python_abs)
    assert_prompt_tool_consistency(full_prompt, python_abs)
    cmd = [
        codebuddy,
        "-p", full_prompt,
        "--model", model,
        "--output-format", REQUIRED_OUTPUT_FORMAT,
        # --tools accepts tool names only; permission filters belong in
        # --allowedTools (the CLI rejects Bash(...) under --tools).
        "--tools", "Bash,Edit,Read",
        # Separate argv entries are required; a single "Read,Edit" argument
        # is treated as one rule and leaves Edit ungranted under dontAsk.
        "--allowedTools", *rules,
        "--disallowedTools", "WebFetch,WebSearch",
        "--permission-mode", "dontAsk",
        "--max-turns", str(max_turns),
        "--no-session-persistence",
    ]
    # [HE-STREAMJSON-PRECOND-20261204] 何工 2026-12-04 21:28 签批：
    # 「--output-format stream-json」是 M4 正式跑批的**硬前置**。
    # 根因：codebuddy 在 `json` 模式下于进程结束时整块写 JSON，被 SIGKILL
    # （超时）则 stdout 全丢 ⇒ 超时机位的 token/轮次不可知 ⇒ 首批强制重校准
    # 因**数据缺失**而无法执行（不是精度问题）。stream-json 增量落盘可保住
    # 已产出的字节（实测超时后 stdout.stream 25,158 字节、0 坏行）。
    # 本断言 fail-closed：若有人把格式改回 json，直接拒绝执行而非静默跑。
    assert_output_format(cmd)
    return cmd


def assert_output_format(cmd: List[str]) -> None:
    """fail-closed：M4 正式跑批必须使用 stream-json 输出格式。"""
    try:
        idx = cmd.index("--output-format")
        actual = cmd[idx + 1]
    except (ValueError, IndexError):
        raise SystemExit(
            "OUTPUT_FORMAT_MISSING: --output-format 未指定；M4 正式跑批硬前置要求 "
            f"{REQUIRED_OUTPUT_FORMAT}（何工 2026-12-04 21:28 签批）")
    if actual != REQUIRED_OUTPUT_FORMAT:
        raise SystemExit(
            f"OUTPUT_FORMAT_FORBIDDEN: 输出格式为 {actual!r}，M4 正式跑批硬前置要求 "
            f"{REQUIRED_OUTPUT_FORMAT!r}（何工 2026-12-04 21:28 签批）。"
            "理由：非流式输出在超时时整块丢失，"
            "会使首批强制重校准因数据缺失而无法执行。")


def _is_tracked(repo: Path, rel: Path) -> bool:
    proc = subprocess.run(
        ["git", "-C", str(repo), "ls-files", "--error-unmatch", "--", str(rel)],
        text=True, capture_output=True, check=False,
    )
    return proc.returncode == 0


def quarantine_bootstrap_files(repo_copy: Path, quarantine_root: Path) -> List[Dict[str, object]]:
    """Move agent-written bootstrap hooks out of the repo before tests run.

    `sitecustomize.py` / `usercustomize.py` in the copied repo are not part of
    the task fixture; they are agent artifacts that could shadow the harness
    network block on a clean interpreter. Move them outside the workspace and
    record every path. Fail closed if a move fails.
    """
    records: List[Dict[str, object]] = []
    repo_copy = repo_copy.resolve()
    quarantine_root = quarantine_root.resolve()
    if str(quarantine_root).startswith(str(repo_copy) + os.sep):
        raise SystemExit(f"bootstrap quarantine must be outside cwd: {quarantine_root}")
    for name in BOOTSTRAP_NAMES:
        root_path = repo_copy / name
        found = [p for p in sorted(repo_copy.rglob(name))
                 if p.is_file() and ".git" not in p.relative_to(repo_copy).parts]
        if not found:
            records.append({"name": name, "path": str(root_path), "existed": False,
                            "action": "none", "quarantine_path": ""})
            continue
        for path in found:
            rel = path.relative_to(repo_copy)
            dest = quarantine_root / repo_copy.name / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                dest = dest.with_name(f"{dest.name}.{int(time.time() * 1000)}")
            tracked = _is_tracked(repo_copy, rel)
            record = {"name": name, "path": str(path), "existed": True,
                      "tracked": tracked, "action": "moved",
                      "quarantine_path": str(dest)}
            try:
                shutil.move(str(path), str(dest))
                if tracked:
                    # Tracked baseline file: restore it so quarantine does not
                    # appear as a deletion in the agent diff. The agent's
                    # version stays in the quarantine directory.
                    proc = subprocess.run(
                        ["git", "-C", str(repo_copy), "checkout", "--", str(rel)],
                        text=True, capture_output=True, check=False,
                    )
                    if proc.returncode != 0:
                        record["action"] = "error"
                        record["error"] = f"git checkout failed: {proc.stderr.strip()}"
                    else:
                        record["action"] = "quarantined_restored"
            except OSError as exc:
                record["action"] = "error"
                record["error"] = str(exc)
            records.append(record)
    return records


def parse_result(stdout: str, stderr: str, model: str) -> Dict[str, object]:
    try:
        payload = json.loads(stdout)
    except json.JSONDecodeError:
        payload = _parse_stream_events(stdout)
        if not payload:
            return {"parse_ok": False, "error": "stdout_not_json", "stdout_tail": stdout[-2000:],
                    "stderr_tail": stderr[-2000:]}

    # codebuddy emits a JSON array: message(s) plus a final {"type":"result"}.
    # Keep a dict fallback for older/simplified channels.
    if isinstance(payload, list):
        result = next((x for x in reversed(payload)
                       if isinstance(x, dict) and x.get("type") == "result"), {})
        message = next((x for x in reversed(payload)
                        if isinstance(x, dict) and (
                            (x.get("type") == "message" and x.get("role") == "assistant")
                            or x.get("type") == "assistant")), {})
        inner = message.get("message", {}) if isinstance(message, dict) else {}
        provider = message.get("providerData", {}) if isinstance(message, dict) else {}
        usage = result.get("usage") or provider.get("usage") or {}
        request_model = (provider.get("requestModelId") or message.get("requestModelId")
                         or inner.get("model") or message.get("model") or result.get("model"))
        result_text = result.get("result")
        is_error = result.get("is_error")
    elif isinstance(payload, dict):
        result = payload.get("result", payload)
        message = payload
        provider = payload.get("providerData", {})
        usage = result.get("usage", payload.get("usage", {})) if isinstance(result, dict) else {}
        request_model = (result.get("requestModelId", payload.get("requestModelId"))
                         if isinstance(result, dict) else None)
        result_text = result.get("result") if isinstance(result, dict) else None
        is_error = result.get("is_error") if isinstance(result, dict) else None
    else:
        return {"parse_ok": False, "error": "stdout_unknown_shape",
                "stdout_tail": stdout[-2000:], "stderr_tail": stderr[-2000:]}

    return {
        "parse_ok": True,
        "requestModelId": request_model,
        "model_match": request_model == model,
        "usage": usage,
        "num_turns": result.get("num_turns"),
        "total_cost_usd": result.get("total_cost_usd"),
        "duration_ms": result.get("duration_ms"),
        "session_id": result.get("session_id"),
        "is_error": is_error,
        "result_text": result_text,
        "permission_denials": result.get("permission_denials", []),
        "events_count": len(payload) if isinstance(payload, list) else 1,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arm", required=True)
    parser.add_argument("--case", required=True)
    parser.add_argument("--round", required=True)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--prompt", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--work-root", type=Path, default=None)
    parser.add_argument("--codebuddy", default=shutil.which("codebuddy") or "codebuddy")
    parser.add_argument("--python", default=sys.executable)
    parser.add_argument("--model", default="space-bunny")
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--max-turns", type=int, default=24)
    parser.add_argument("--print-only", action="store_true",
                        help="print the exact command/manifest and do not call the model")
    args = parser.parse_args()

    python_abs = str(Path(args.python).resolve())
    prompt = args.prompt.read_text(encoding="utf-8")
    out_dir = args.out.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    work_root = (args.work_root or (Path(tempfile.gettempdir()) / f"g2probe_{args.round}" / args.case)).resolve()
    work_root.mkdir(parents=True, exist_ok=True)

    before_skills = snapshot_tree(DEFAULT_SKILLS)
    before_memory = snapshot_tree(DEFAULT_MEMORY)
    sessions_before = count_files(DEFAULT_SESSIONS)
    logs_before = count_files(DEFAULT_LOGS)
    cmd = build_command(args.codebuddy, prompt, args.model, python_abs,
                        max_turns=args.max_turns)
    initial_rules = allowed_tools(python_abs, None)

    manifest: Dict[str, object] = {
        "arm": args.arm,
        "case": args.case,
        "round": args.round,
        "model": args.model,
        "python_abs": python_abs,
        "argv": cmd,
        "argv_has_session_id": any(x == "--session-id" for x in cmd),
        "argv_has_no_session_persistence": "--no-session-persistence" in cmd,
        # [HE-STREAMJSON-PRECOND-20261204] 落盘留证：审计方可据此复核
        # 本次跑批确实使用了签批要求的输出格式。
        "output_format": REQUIRED_OUTPUT_FORMAT,
        "output_format_enforced": True,
        "output_format_precondition_ref": "HE-STREAMJSON-PRECOND-20261204",
        "tool_allowlist": initial_rules,
        "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        "prompt_tool_command": command_prefix(python_abs),
        "prompt_tool_rule": f"Bash({command_prefix(python_abs)}:*)",
        "prompt_boundary_wrapper": True,
        "work_root": str(work_root),
        "disallowed_tools": ["WebFetch", "WebSearch"],
        "permission_mode": "dontAsk",
        "max_turns": args.max_turns,
        "timeout_sec": args.timeout,
        "stdout_bytes": 0,
        "stderr_bytes": 0,
        "partial_output_bytes": 0,
        "permission_settings_used": False,
        "setting_sources": "default",
        "cwd_policy": "unique basename = r<round>_<case>_<arm>_<sha256[:8]>",
        "network_blocker": str(HARNESS_DIR / "sitecustomize.py"),
        "diff_exclusions": list(EXCLUDED_DIFF_ROOTS),
        "before": {"skills": before_skills, "memory": before_memory,
                   "sessions_count": sessions_before, "logs_count": logs_before},
    }

    if args.print_only:
        manifest["mode"] = "print_only"
        manifest["executed"] = False
        manifest["note"] = "no model call; no directory copy; no session created"
        print(json.dumps(manifest, ensure_ascii=False, indent=2))
        (out_dir / "run_manifest.print_only.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        return 0

    cwd = make_unique_cwd(work_root, args.round, args.case, args.arm)
    repo_copy = copy_repo(args.repo.resolve(), cwd)
    if any((repo_copy / name).exists() for name in ("AGENTS.md", "CLAUDE.md")):
        raise SystemExit("isolated cwd must not contain AGENTS.md or CLAUDE.md")
    if not os.environ.get("R3_SKIP_GIT"):
        init_git_baseline(repo_copy)
    cmd = build_command(args.codebuddy, prompt, args.model, python_abs, repo_copy,
                        max_turns=args.max_turns)
    manifest["argv"] = cmd
    manifest["tool_allowlist"] = allowed_tools(python_abs, repo_copy)
    manifest["edit_scope"] = f"Edit({repo_copy}/**)"

    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join([str(HARNESS_DIR), env.get("PYTHONPATH", "")]).rstrip(os.pathsep)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    # codebuddy is a #!/usr/bin/env node script: node must be on PATH.
    _existing_path = env.get("PATH", "")
    env["PATH"] = os.pathsep.join(
        [d for d in NODE_BIN_DIRS if os.path.isdir(d)] +
        ([_existing_path] if _existing_path else [])
    )
    # Node's CLI resolves its project root from PWD; subprocess cwd alone is not enough.
    env["PWD"] = str(repo_copy)
    env["OLDPWD"] = str(repo_copy)
    env["INIT_CWD"] = str(repo_copy)

    # Startup preflight: fail fast and label env failures instead of burning a full slot.
    preflight = subprocess.run(
        [args.codebuddy, "--version"], cwd=str(repo_copy), env=env,
        text=True, capture_output=True, check=False)
    manifest["preflight"] = {
        "returncode": preflight.returncode,
        "stdout": preflight.stdout[-500:],
        "stderr": preflight.stderr[-500:],
        "path": env.get("PATH", ""),
    }
    if preflight.returncode != 0:
        manifest.update({
            "executed": True,
            "timed_out": False,
            "exit_code": preflight.returncode,
            "failure_kind": "env_missing_node" if "node" in (preflight.stderr or "").lower() else "env_preflight_failed",
            "p1_test_executed": False,
            "p1_ran_n": 0,
            "source": "preflight_failed",
            "stderr_tail": (preflight.stderr or "")[-2000:],
            "stdout_tail": (preflight.stdout or "")[-2000:],
        })
        (out_dir / "stderr.log").write_text(preflight.stderr or "", encoding="utf-8")
        (out_dir / "stdout.json").write_text(preflight.stdout or "", encoding="utf-8")
        (out_dir / "run_manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"case": args.case, "preflight_failed": True,
                          "failure_kind": manifest["failure_kind"],
                          "stderr": preflight.stderr[-500:]}, ensure_ascii=False))
        return 1
    started = time.time()
    stdout_stream = out_dir / "stdout.stream"
    stderr_stream = out_dir / "stderr.stream"
    try:
        # Stream directly to files: a SIGKILL after timeout must not erase
        # whatever the model already emitted into a pipe buffer.
        with stdout_stream.open("w", encoding="utf-8") as out_fp, \
                stderr_stream.open("w", encoding="utf-8") as err_fp:
            proc = subprocess.run(cmd, cwd=str(repo_copy), env=env,
                                  stdout=out_fp, stderr=err_fp,
                                  timeout=args.timeout, check=False)
        timed_out = False
        rc = proc.returncode
    except subprocess.TimeoutExpired:
        timed_out = True
        rc = -9
    stdout = stdout_stream.read_text(encoding="utf-8", errors="replace")
    stderr = stderr_stream.read_text(encoding="utf-8", errors="replace")

    bootstrap_cleanup = quarantine_bootstrap_files(
        repo_copy, out_dir / "bootstrap_quarantine")
    bootstrap_cleanup_ok = all(r.get("action") != "error" for r in bootstrap_cleanup)

    after_skills = snapshot_tree(DEFAULT_SKILLS)
    after_memory = snapshot_tree(DEFAULT_MEMORY)
    sessions_after = count_files(DEFAULT_SESSIONS)
    logs_after = count_files(DEFAULT_LOGS)
    isolation_ok = (before_skills == after_skills and before_memory == after_memory)

    parsed = parse_result(stdout, stderr, args.model)
    detect = judge_stdout_execution(stdout)
    execution_text = decoded_stdout_text(stdout)
    ran_tests = bool(detect["p1_test_executed"])
    ran_matches = [str(detect["p1_ran_n"])] if ran_tests else []
    permission_denials = len(re.findall(r"Permission to use Bash has been denied", execution_text))
    stdout_bytes = stdout_stream.stat().st_size if stdout_stream.exists() else 0
    stderr_bytes = stderr_stream.stat().st_size if stderr_stream.exists() else 0
    manifest.update({
        "mode": "execute",
        "executed": True,
        "exit_code": rc,
        "timed_out": timed_out,
        "elapsed_sec": round(time.time() - started, 3),
        "stdout_bytes": stdout_bytes,
        "stderr_bytes": stderr_bytes,
        "partial_output_bytes": stdout_bytes + stderr_bytes,
        "cwd": str(repo_copy),
        "cwd_basename": repo_copy.name,
        "after": {"skills": after_skills, "memory": after_memory,
                  "sessions_count": sessions_after, "logs_count": logs_after},
        "isolation_ok": isolation_ok,
        "bootstrap_cleanup": bootstrap_cleanup,
        "bootstrap_cleanup_ok": bootstrap_cleanup_ok,
        "sessions_delta": (sessions_after - sessions_before) if sessions_after >= 0 and sessions_before >= 0 else None,
        "logs_delta": (logs_after - logs_before) if logs_after >= 0 and logs_before >= 0 else None,
        "parsed": parsed,
        "stdout_tail": stdout[-8000:],
        "stderr_tail": stderr[-8000:],
        "ran_tests": ran_tests,
        "ran_tests_matches": ran_matches,
        "stdout_has_ran_tests": ran_tests,
        "source": detect.get("source"),
        "p1_test_executed": detect["p1_test_executed"],
        "p1_ran_n": detect["p1_ran_n"],
        "p2_case_lines": detect["p2_case_lines"],
        "p3_ok_line": detect["p3_ok_line"],
        "p3_failed_line": detect["p3_failed_line"],
        "permission_denial_count": permission_denials,
    })
    (out_dir / "run_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "stdout.json").write_text(stdout, encoding="utf-8")
    (out_dir / "stderr.log").write_text(stderr, encoding="utf-8")

    if not isolation_ok:
        print(json.dumps({"error": "ISOLATION_GUARD_FAILED", "manifest": "run_manifest.json"},
                         ensure_ascii=False), file=sys.stderr)
        return 2
    if not bootstrap_cleanup_ok:
        print(json.dumps({"error": "BOOTSTRAP_CLEANUP_FAILED", "manifest": "run_manifest.json"},
                         ensure_ascii=False), file=sys.stderr)
        return 2
    if timed_out:
        return 2
    if rc != 0 or parsed.get("is_error") or parsed.get("model_match") is False:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
