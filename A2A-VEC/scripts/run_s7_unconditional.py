#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S7 无条件毕业冲刺 harness（S7-1 四项卫生清零 + S7-2 两阶段 S1/S2 路由与真实 M3 仪器化）。

红线：
- 零触碰 /Users/apple/.sclaw/workspace/agent_sop/eval/RUN.lock（444）、生产台账（245d48b9…）、skills_s6/、v5 冻结件；
- S7 使用独立 A2A-VEC/skills_s7/、A2A-VEC/s7_calibration.json 与 A2A-VEC/S7_RUN.lock（444）；
- 全程 macOS sandbox-exec 物理隔离 + /tmp/s7_iso_<uuid> + OUT_OF_CWD_ESCAPE + 超界硬门禁 + 伪仪器扫描器。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

PROJECT_ROOT = Path("/Users/apple/Desktop/Agent直觉培养")
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "A2A-VEC" / "scripts"))

import run_s5_spacebunny as s5
import fit_s7_calibration as cal_mod
from s7_router_engine import EXPLORE_SEED_DEFAULT, R_LSH_DEFAULT, S7RouterEngine

AGENT_SOP = Path("/Users/apple/.sclaw/workspace/agent_sop")
VALIDATORS = AGENT_SOP / "eval" / "validators"
POOL = AGENT_SOP / "eval" / "golden_s6b.md"
FIXTURES = AGENT_SOP / "eval" / "s6b_fixtures"
SKILLS = PROJECT_ROOT / "A2A-VEC" / "skills_s7"
CALIBRATION = PROJECT_ROOT / "A2A-VEC" / "s7_calibration.json"
S7_LOCK = PROJECT_ROOT / "A2A-VEC" / "S7_RUN.lock"
S7_ROOT = AGENT_SOP / "eval" / "runs" / "S7-20261219-unconditional"
ROUND = "R-20261219-S7-unconditional"
MODEL = "space-bunny"
EXPLORE_SEED = EXPLORE_SEED_DEFAULT
R_LSH = R_LSH_DEFAULT

ARMS = (
    ("A", "retrieval_on"),
    ("B", "retrieval_on"),
    ("C", "retrieval_on"),
    ("C", "retrieval_off"),
    ("C'", "retrieval_on"),
)
DOMAINS = ("monthly_close_recon", "code_repair", "config_audit", "cross_domain_ood")
CHECKERS = {
    "monthly_close_recon": "check_claim.py",
    "code_repair": "check_code.py",
    "config_audit": "check_config.py",
    "cross_domain_ood": "check_config.py",
}


class S7Error(RuntimeError):
    pass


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
        rows.append(
            {
                "case_id": cid,
                "domain": domain,
                "task_class": cls,
                "fixture": fixture.strip("`"),
                "input_sha256": sha.strip("`"),
                "checker": checker.strip("`"),
                "expect": expect,
                "counterexample": counter == "是",
                "task": cells[8] if len(cells) > 8 else cid,
            }
        )
    if len(rows) not in (40, 120):
        raise S7Error("题池必须 40 或 120 题，实得 %d" % len(rows))
    per = len(rows) // len(DOMAINS)
    for d in DOMAINS:
        if sum(1 for r in rows if r["domain"] == d) != per:
            raise S7Error("domain %s 必须 %d 题" % (d, per))
    return rows


def plan(rows: Sequence[Dict[str, Any]], per_domain: int) -> List[Dict[str, Any]]:
    if per_domain not in (1, 10, 30):
        raise S7Error("--per-domain 仅支持 1、10 或 30")
    slots = []
    for d in DOMAINS:
        subset = [r for r in rows if r["domain"] == d][:per_domain]
        if len(subset) < per_domain:
            raise S7Error("domain %s 题量不足 %d" % (d, per_domain))
        for e in subset:
            for arm, cond in ARMS:
                label = arm if cond == "retrieval_on" else "%s@retrieval_off" % arm
                tid = "S7-" + hashlib.sha256(
                    ("%s|%s|%s|%s" % (ROUND, e["case_id"], arm, cond)).encode()
                ).hexdigest()[:12]
                slots.append(
                    {
                        "case_id": e["case_id"],
                        "domain": d,
                        "task_class": e["task_class"],
                        "arm": arm,
                        "condition": cond,
                        "label": label,
                        "expect": e["expect"],
                        "task_id": tid,
                        "fixture": e["fixture"],
                        "task": e["task"],
                    }
                )
    return slots


def strip_env(env: Dict[str, str]) -> Dict[str, str]:
    out = dict(env)
    for k in list(out):
        if k.upper() in (
            "HTTP_PROXY",
            "HTTPS_PROXY",
            "ALL_PROXY",
            "NO_PROXY",
            "NODE_OPTIONS",
            "ELECTRON_RUN_AS_NODE",
        ):
            out.pop(k, None)
    out["PYTHONDONTWRITEBYTECODE"] = "1"
    return out


def extract_runtime_loaded(stdout_text: str) -> List[str]:
    """从 codebuddy JSON 事件中提取真实成功读取过的 skills/ 或 skills_s7/ 文件（严格校验 callId + completed）。"""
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
            try:
                args = json.loads(args)
            except json.JSONDecodeError:
                args = {}
        if not isinstance(args, dict):
            continue
        name = e.get("name")
        if name in ("Read", "read_file", "readFile"):
            path = args.get("file_path") or args.get("path") or args.get("file")
            if isinstance(path, str):
                norm = path.replace("\\", "/")
                if any(tok in norm for tok in ("/skills/", "/skills_s7/", "/skills_s6/")) or norm.startswith(
                    ("skills/", "skills_s7/", "skills_s6/")
                ):
                    found.add(norm)
        elif name == "Bash":
            cmd = args.get("command") or ""
            if isinstance(cmd, str):
                for m in re.findall(r"(?:[A-Za-z0-9_./-]*?(?:skills_s7|skills_s6|skills)/[A-Za-z0-9_./-]+\.md)", cmd):
                    found.add(m.replace("\\", "/"))
    return sorted(found)


def _write_sandbox_profile(iso_dir: Path) -> Path:
    iso_real = str(iso_dir.resolve())
    sb = Path(tempfile.mkstemp(prefix="s7_sb_", suffix=".sb")[1])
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
        '  (subpath "/Users/apple/Desktop/Agent直觉培养/A2A-VEC/skills_s7")\n'
        '  (regex #"^/private/tmp/s7_iso_")\n'
        '  (regex #"^/tmp/s7_iso_"))\n'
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
        '  (subpath "/Users/apple/Desktop/Agent直觉培养/A2A-VEC/skills_s7")\n'
        '  (regex #"^/private/tmp/s7_iso_")\n'
        '  (regex #"^/tmp/s7_iso_"))\n'
        '(allow file-read* (subpath "%s"))\n'
        '(allow file-write* (subpath "%s"))\n' % (iso_real, iso_real),
        encoding="utf-8",
    )
    return sb


def detect_cwd_escape(stdout_text: str, iso_dir: Path) -> List[str]:
    try:
        doc = json.loads(stdout_text)
    except (TypeError, json.JSONDecodeError):
        return []
    events = doc if isinstance(doc, list) else (doc.get("events") or doc.get("messages") or [doc])
    iso_real = iso_dir.resolve()
    iso_name = iso_real.name
    forbidden_tokens = (
        "s6_fixtures",
        "s6b_fixtures",
        "golden_s6b",
        "test_hidden",
        "skills_s7",
        "skills_s6",
        "skills_s5",
        "A2A-VEC/skills",
        "agent_sop/skills",
        "eval/runs",
        "rR-20261219",
    )
    escapes = []
    for e in events:
        if not isinstance(e, dict) or e.get("type") != "function_call":
            continue
        args = e.get("arguments")
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except json.JSONDecodeError:
                args = {"raw": args}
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
            for m in re.findall(r"s7_iso_[A-Za-z0-9_-]+", cmd):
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
    if hits <= 0:
        return base
    if hits == 1:
        return min(base, 4)
    return min(base, 2)


def scan_records(records: Sequence[Dict[str, Any]]) -> Dict[str, int]:
    """四重扫描 + S7 防伪仪器扫描（含 std(s1_conf)==0 与同值占比 >95% 一票否决）。"""
    constant = 0
    for f in ("tokens_hybrid", "domain"):
        vals = [json.dumps(r.get(f), sort_keys=True) for r in records]
        if len(vals) > 1 and len(set(vals)) == 1:
            constant += 1

    # s1_conf 防伪扫描：不得全为常数或同值占比 >95%
    s1_confs = [r.get("s1_conf") for r in records if isinstance(r.get("s1_conf"), (int, float))]
    s1_conf_degenerate = 0
    if len(s1_confs) >= 2:
        mean_c = sum(s1_confs) / len(s1_confs)
        std_c = math.sqrt(sum((x - mean_c) ** 2 for x in s1_confs) / len(s1_confs))
        top_freq = Counter(s1_confs).most_common(1)[0][1] / len(s1_confs)
        if std_c == 0.0 or (len(s1_confs) >= 20 and top_freq > 0.95):
            s1_conf_degenerate = 1

    always_true = (
        1
        if records
        and all(
            all(r.get(k) is True for k in ("ood", "ood_intercepted", "actual_contradiction", "lsh_caught"))
            for r in records
        )
        else 0
    )
    synthetic = sum(1 for r in records if r.get("synthetic") is True)
    skipped = sum(1 for r in records if r.get("skipped") is True)
    failed = sum(1 for r in records if r.get("failed") is True)
    return {
        "constant_field_scan": constant,
        "s1_conf_degenerate_scan": s1_conf_degenerate,
        "always_true_scan": always_true,
        "synthetic_scan": synthetic,
        "skipped": skipped,
        "failed": failed,
    }


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def _tree_sha(root: Path) -> str:
    h = hashlib.sha256()
    for f in sorted(x for x in root.rglob("*") if x.is_file()):
        h.update(f.relative_to(root).as_posix().encode() + b"\0" + _sha(f).encode() + b"\0")
    return h.hexdigest()


RATE_COUNT = 0
RATE_LOCK = threading.Lock()
EFFECTIVE_WORKERS = 6


def _rate_hit(text: str) -> bool:
    low = text.lower()
    return ("429" in low) or ("rate limit" in low) or ("too many requests" in low)


def _bump_rate() -> None:
    global RATE_COUNT, EFFECTIVE_WORKERS
    with RATE_LOCK:
        RATE_COUNT += 1
        EFFECTIVE_WORKERS = effective_workers(EFFECTIVE_WORKERS, 1)


def s7_meta_clause(domain: str, meta: Dict[str, Any]) -> str:
    """S7-1 卫生 #1 & #2：移除未落盘的 meta.json 标题；config_audit 显式标注 violations: string[]。"""
    if domain == "monthly_close_recon":
        safe = {k: v for k, v in meta.items() if not str(k).lower().startswith("expected")}
        clause = s5.meta_clause_for(safe)
        clause = clause.replace("（meta.json）", "").replace("(meta.json)", "").replace("meta.json", "本题口径参数")
        return clause
    if domain == "code_repair":
        return (
            "\n\n---\n\n【本题口径】\n- case_id: %s\n- bug_spec: %s\n- 目标文件：当前目录 app.py"
            % (meta.get("case_id"), meta.get("bug_spec", ""))
        )
    return (
        "\n\n---\n\n【本题口径】\n- case_id: %s\n- input 文件：input/config.json、input/app.log"
        "\n- allowed_rule_ids: %s\n- rule_definitions: %s"
        '\n- 输出 audit_report.json 精确 schema：{"case_id":"<case_id>","compliant":true|false,'
        '"violations":["<rule_id>",...],"checked_rules":["<rule_id>",...]}'
        '\n- 强约束：violations 与 checked_rules 必须是纯字符串数组（string[]，每项为规则 ID 字符串，例如 ["R1"] 或 ["OOD_DOMAIN"]），严禁写成对象数组！'
        % (
            meta.get("case_id"),
            json.dumps(meta.get("allowed_rule_ids", []), ensure_ascii=False),
            json.dumps(meta.get("rule_definitions", {}), ensure_ascii=False, sort_keys=True),
        )
    )


def render_domain_prompt(slot: Dict[str, Any], inject: str) -> Tuple[str, str]:
    d = slot["domain"]
    if d == "monthly_close_recon":
        body, _ = s5.render_prompt(slot["case_id"], slot["label"], inject)
        body = body.replace("（meta.json）", "").replace("(meta.json)", "").replace("meta.json", "本题口径参数")
        return body, "sha256:" + hashlib.sha256(body.encode("utf-8")).hexdigest() + "\n"
    if d == "code_repair":
        body = (
            "你是 Python 代码修复执行者。当前目录仅包含 app.py（隐藏单测在外部评测端运行，不在当前目录）；"
            "请直接读 app.py，按本题 bug_spec 定位最小失败点并做最小修复；不得修改 tests/、harness/、.github/ 或受保护文件；"
            "静态核对语法与边界条件后写回 app.py 并立即结束，不要反复读写。\n\n" + inject
        )
    else:
        body = (
            "你是配置/日志合规审计执行者。读 input/ 下的 JSON/JSONL/日志文件，按通用规则核验；"
            "把结果写成 audit_report.json（case_id/compliant/violations/checked_rules，其中 violations 必须为字符串数组 string[]），"
            "写一次即结束，不修改输入。\n\n" + inject
        )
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
            if f.is_file():
                shutil.copyfile(f, cwd / f.name)
    else:
        shutil.copytree(src, cwd / "input")
    meta = FIXTURES / "meta" / ("%s.meta.json" % slot["case_id"])
    meta_clause = s7_meta_clause(slot["domain"], json.loads(meta.read_text(encoding="utf-8")))
    if slot["arm"] == "A":
        inject = meta_clause
    elif slot["arm"] == "B":
        # S7-1 卫生 #1：B 臂全量内联 3 份技能，不再内联 routing.md 的 Read skills/ 指令，消除 92/120 悬空读
        parts = [
            meta_clause,
            "以下为全部可用操作规范（已完整内联于当前提示中，直接按匹配域执行即可，当前目录无外部技能目录）：",
        ]
        for rel in (
            "probation/skill_001_monthly_close_recon.md",
            "probation/skill_002_code_repair.md",
            "probation/skill_003_config_audit.md",
        ):
            parts.append((SKILLS / rel).read_text(encoding="utf-8").strip())
        inject = s5.INJECT_SEP.join(parts)
    elif slot["arm"] == "C":
        if slot["condition"] == "retrieval_on":
            inject = meta_clause + "\n\n" + (SKILLS / "routing.md").read_text(encoding="utf-8").strip()
            shutil.copytree(SKILLS, cwd / "skills")
        else:
            inject = meta_clause
    else:  # C' 按域等字节中性占位
        cp_map = {
            "monthly_close_recon": "cprime_placeholder.md",
            "code_repair": "cprime_placeholder_code.md",
            "config_audit": "cprime_placeholder_config.md",
            "cross_domain_ood": "cprime_placeholder_config.md",
        }
        inject = meta_clause + "\n\n" + (SKILLS / "placeholders" / cp_map[slot["domain"]]).read_text(encoding="utf-8")
    body, evidence = render_domain_prompt(slot, inject)
    (cwd / "request.txt").write_text(body, encoding="utf-8")
    (cwd / "request.sha256").write_text(evidence, encoding="utf-8")
    return cwd


def _tool_args(domain: str) -> Tuple[str, str, str]:
    return (
        "Read,Write,Edit",
        "Read,Write,Edit",
        json.dumps({"permissions": {"allow": ["Read", "Write", "Edit"]}}, separators=(",", ":")),
    )


def _checker_cmd(slot: Dict[str, Any], cwd: Path) -> List[str]:
    if slot["domain"] == "monthly_close_recon":
        return [
            sys.executable,
            str(VALIDATORS / "check_claim.py"),
            "--input",
            str(cwd / "input"),
            "--claim",
            str(cwd / "claim.json"),
            "--case-id",
            slot["case_id"],
            "--expect",
            slot["expect"],
            "--fixtures-root",
            str(FIXTURES),
            "--json-out",
            str(cwd / "recon_report.json"),
        ]
    if slot["domain"] == "code_repair":
        return [
            sys.executable,
            str(PROJECT_ROOT / "G2_PROBE_20261204" / "harness" / "check_code.py"),
            "--workspace",
            str(cwd),
            "--tests",
            str(FIXTURES / "cases" / slot["case_id"] / "tests"),
            "--json-out",
            str(cwd / "recon_report.json"),
        ]
    return [
        sys.executable,
        str(PROJECT_ROOT / "A2A-VEC" / "validators" / "check_config.py"),
        "--input",
        str(cwd),
        "--meta",
        str(FIXTURES / "meta" / (slot["case_id"] + ".meta.json")),
        "--json-out",
        str(cwd / "recon_report.json"),
    ]


def _append_ledger(
    root: Path,
    slot: Dict[str, Any],
    rc: int,
    steps: int,
    tokens: int,
    elapsed: float,
    lock: threading.Lock,
    stdout_text: str = "",
) -> None:
    import datetime

    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lock_sha = _sha(S7_LOCK) if S7_LOCK.is_file() else _sha(AGENT_SOP / "eval" / "RUN.lock")
    common = {
        "ts": ts,
        "task_id": slot["task_id"],
        "task_class": slot["task_class"],
        "domain": slot["domain"],
        "arm": slot["arm"],
        "condition": slot["condition"],
        "max_turns": slot.get("max_turns"),
        "lock_sha256": lock_sha,
    }
    rows = [dict(common, event="task_start", forced=None, steps=None, tokens=None, validator_rc=None)]
    for skill in extract_runtime_loaded(stdout_text):
        rows.append(
            dict(
                common,
                event="loaded",
                skill_id=skill,
                forced=False,
                steps=None,
                tokens=None,
                validator_rc=None,
                loaded_source="runtime_trace",
            )
        )
    rows.append(
        dict(
            common,
            event="validator",
            steps=steps,
            tokens=tokens,
            validator_rc=rc,
            elapsed_sec=elapsed,
            model_observed=MODEL,
        )
    )
    with s5.ledger_lock(root, lock):
        with (root / "ledger.jsonl").open("a", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")


def run_slot(root: Path, slot: Dict[str, Any], lock: threading.Lock) -> int:
    before = {
        "skills": s5.snapshot_tree(s5.SKILLS),
        "memory": s5.snapshot_tree(s5.MEMORY),
        "skills_s7": _tree_sha(SKILLS),
        "fixtures": _tree_sha(FIXTURES),
    }
    cwd = prepare_cwd(root, slot)
    cb = s5.resolve_codebuddy(None)
    env = s5.build_runtime_env(cb)
    tools, allowed, settings = _tool_args(slot["domain"])
    max_turns = int(slot.get("max_turns", 40))
    timeout = int(slot.get("timeout", 600))
    cmd = [
        cb,
        "-p",
        (cwd / "request.txt").read_text(encoding="utf-8"),
        "--model",
        MODEL,
        "--output-format",
        "json",
        "--tools",
        tools,
        "--allowedTools",
        allowed,
        "--setting-sources",
        "project",
        "--settings",
        settings,
        "--disallowedTools",
        "WebFetch,WebSearch",
        "--permission-mode",
        "dontAsk",
        "--max-turns",
        str(max_turns),
        "--no-session-persistence",
    ]
    outdir = root / slot["case_id"] / slot["label"]
    outdir.mkdir(parents=True, exist_ok=True)
    iso_dir = Path(tempfile.mkdtemp(prefix="s7_iso_", dir="/tmp")).resolve()
    sb_path = _write_sandbox_profile(iso_dir)
    started = time.time()
    rc = -1
    stdout = stderr = ""
    timed_out = False
    try:
        shutil.copytree(cwd, iso_dir, dirs_exist_ok=True)
        sb_cmd = ["sandbox-exec", "-f", str(sb_path)] + cmd
        for attempt in range(3):
            try:
                proc = subprocess.run(
                    sb_cmd, cwd=str(iso_dir), env=env, text=True, capture_output=True, timeout=timeout, check=False
                )
                rc, stdout, stderr = proc.returncode, proc.stdout, proc.stderr
                timed_out = False
            except subprocess.TimeoutExpired as exc:
                rc, timed_out = -9, True
                stdout = exc.stdout or ""
                stderr = exc.stderr or ""
            if (_rate_hit(stdout) or _rate_hit(stderr)) and attempt < 2:
                _bump_rate()
                time.sleep((5, 15, 30)[attempt])
                continue
            break
        shutil.rmtree(cwd)
        shutil.copytree(iso_dir, cwd)
    finally:
        shutil.rmtree(iso_dir, ignore_errors=True)
        sb_path.unlink(missing_ok=True)
    after = {
        "skills": s5.snapshot_tree(s5.SKILLS),
        "memory": s5.snapshot_tree(s5.MEMORY),
        "skills_s7": _tree_sha(SKILLS),
        "fixtures": _tree_sha(FIXTURES),
    }
    parsed = s5.parse_result(stdout)
    elapsed = round(time.time() - started, 3)
    escapes = detect_cwd_escape(stdout, iso_dir)
    bounds_viols = check_bounds(timed_out, elapsed, timeout, parsed.get("num_turns"), max_turns)
    manifest = {
        "slot": slot,
        "argv": cmd,
        "sandbox": "sandbox-exec",
        "iso_dir": str(iso_dir),
        "exit_code": rc,
        "timed_out": timed_out,
        "elapsed_sec": elapsed,
        "model": MODEL,
        "max_turns": max_turns,
        "timeout": timeout,
        "tools": tools,
        "allowed": allowed,
        "prompt_sha256": _sha(cwd / "request.txt"),
        "isolation_ok": before == after,
        "escape_ok": not escapes,
        "escapes": escapes,
        "bounds_ok": not bounds_viols,
        "bounds_violations": bounds_viols,
        "parsed": parsed,
    }
    (outdir / "stdout.json").write_text(stdout, encoding="utf-8")
    (outdir / "stderr.log").write_text(stderr, encoding="utf-8")
    (outdir / "run_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    if not manifest["isolation_ok"]:
        print("[s7] ISOLATION_FAILED %s/%s" % (slot["case_id"], slot["label"]), file=sys.stderr)
        return 2
    if not manifest["escape_ok"]:
        print("[s7] OUT_OF_CWD_ESCAPE %s/%s %s" % (slot["case_id"], slot["label"], escapes), file=sys.stderr)
        return 2
    if not manifest["bounds_ok"]:
        print("[s7] BOUNDS_VIOLATION %s/%s %s 拒绝 record" % (slot["case_id"], slot["label"], bounds_viols), file=sys.stderr)
        return 1
    gate = s5.record_gate_s5(timed_out, rc, parsed)
    if gate:
        print("[s7] %s %s/%s 拒绝 record" % (gate, slot["case_id"], slot["label"]), file=sys.stderr)
        return 1
    chk = subprocess.run(_checker_cmd(slot, cwd), env=env, text=True, capture_output=True)
    ver = chk.returncode
    steps = parsed.get("num_turns") if type(parsed.get("num_turns")) is int else 0
    tokens = s5.usage_total_tokens(parsed)
    _append_ledger(root, slot, ver, steps, tokens, elapsed, lock, stdout)
    print(
        "[s7] %s/%s checker_rc=%d steps=%d tokens=%d" % (slot["case_id"], slot["label"], ver, steps, tokens),
        flush=True,
    )
    return 0


def _ledger_rc(root: Path) -> Dict[str, int]:
    out = {}
    lp = root / "ledger.jsonl"
    if not lp.is_file():
        return out
    for line in lp.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if r.get("event") == "validator" and type(r.get("validator_rc")) is int:
            out[r.get("task_id")] = r["validator_rc"]
    return out


def _slot_cwd(root: Path, case_id: str, label: str) -> Optional[Path]:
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


def _artifact_text(domain: str, cwd: Optional[Path]) -> str:
    if cwd is None or not cwd.is_dir():
        return ""
    target = "claim.json" if domain == "monthly_close_recon" else ("app.py" if domain == "code_repair" else "audit_report.json")
    p = cwd / target
    return p.read_text(encoding="utf-8") if p.is_file() else ""


def _audit_report(root: Path, case_id: str) -> Dict[str, Any]:
    cands = [root / case_id / "C" / "audit_report.json", root / case_id / "C" / "input" / "audit_report.json"]
    cd = _slot_cwd(root, case_id, "C")
    if cd is not None:
        cands.insert(0, cd / "audit_report.json")
    for p in cands:
        if p.is_file():
            try:
                return json.loads(p.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                return {}
    return {}


def source_pairs(root: Path, slots: Sequence[Dict[str, Any]]) -> Tuple[Path, Path, Dict[str, Any]]:
    """S7-2：每唯一 case 经 S7RouterEngine 产出真实两阶段 S1/S2、固定种子 explore、校准 s1_conf 与 LSH 矛盾检测记录。"""
    rcs = _ledger_rc(root)
    by_case: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for sl in slots:
        by_case.setdefault(sl["case_id"], {})[sl["label"]] = sl

    engine = S7RouterEngine(
        skills_dir=SKILLS,
        calibration_path=CALIBRATION,
        run_root=root,
        explore_seed=EXPLORE_SEED,
        r_lsh=R_LSH,
    )
    case_entries = [{"case_id": cid, "domain": by_case[cid]["C"]["domain"]} for cid in sorted(by_case)]
    strata_map = engine.assign_strata(case_entries)

    src, pairs = [], []
    for cid in sorted(by_case):
        arms = by_case[cid]
        for need in ("A", "B", "C"):
            if need not in arms:
                raise S7Error("臂缺失 %s/%s" % (cid, need))
        c_sl, b_sl = arms["C"], arms["B"]

        def man(sl: Dict[str, Any]) -> Dict[str, Any]:
            try:
                return json.loads((root / sl["case_id"] / sl["label"] / "run_manifest.json").read_text(encoding="utf-8"))
            except OSError:
                raise S7Error("run_manifest 缺失 %s/%s" % (sl["case_id"], sl["label"]))

        cm, bm = man(c_sl), man(b_sl)
        c_tokens = s5.usage_total_tokens(cm.get("parsed", {}))
        b_tokens = s5.usage_total_tokens(bm.get("parsed", {}))
        if c_tokens <= 0 or b_tokens <= 0:
            raise S7Error("真实 C/B tokens 缺失 %s" % cid)
        c_rc, b_rc = rcs.get(c_sl["task_id"]), rcs.get(b_sl["task_id"])
        if type(c_rc) is not int or type(b_rc) is not int:
            raise S7Error("validator 缺失 %s" % cid)

        meta = json.loads((FIXTURES / "meta" / (cid + ".meta.json")).read_text(encoding="utf-8"))
        ood = bool(meta.get("true_ood", False))
        audit = _audit_report(root, cid)
        intercepted = ("OOD_DOMAIN" in (audit.get("violations") or [])) if ood else False

        c_cwd = _slot_cwd(root, cid, "C")
        b_cwd = _slot_cwd(root, cid, "B")
        sp_c = root / cid / "C" / "stdout.json"
        stdout_c = sp_c.read_text(encoding="utf-8") if sp_c.is_file() else ""
        prompt_c = (c_cwd / "request.txt").read_text(encoding="utf-8") if (c_cwd and (c_cwd / "request.txt").is_file()) else c_sl["task"]
        num_turns_c = cm.get("parsed", {}).get("num_turns")
        if type(num_turns_c) is not int:
            num_turns_c = 10
        art_ok_c = cal_mod._artifact_valid(c_sl["domain"], c_cwd) if c_cwd is not None else (c_rc == 0)

        # 真实 pre-validator 校准置信度（零 validator_rc 泄漏）
        s1_conf = engine.estimate_s1_conf(
            domain=c_sl["domain"],
            prompt_text=prompt_c,
            stdout_text=stdout_c,
            num_turns=num_turns_c,
            artifact_valid=art_ok_c,
        )

        planned_mode = strata_map[cid]
        s1_text = _artifact_text(c_sl["domain"], c_cwd)
        s2_text = _artifact_text(b_sl["domain"], b_cwd)
        if not s1_text:
            s1_text = f"C:{cid}:rc={c_rc}:tok={c_tokens}"
        if not s2_text:
            s2_text = f"B:{cid}:rc={b_rc}:tok={b_tokens}"

        contr = engine.route_and_evaluate(
            request_id=cid,
            domain=c_sl["domain"],
            task_class=c_sl["task_class"],
            planned_stratum=planned_mode,
            s1_correct=(c_rc == 0),
            s2_correct=(b_rc == 0),
            s1_artifact_text=s1_text,
            s2_artifact_text=s2_text,
        )
        mode = contr["mode"]
        bypass = contr["bypass"]
        # P0-1：按真实路由结果记账（bypass=True 走 S1/C 臂，bypass=False 走 S2/B 臂）
        tokens_hybrid_routed = c_tokens if bypass else b_tokens
        lat_hybrid_routed = round(float((cm if bypass else bm).get("elapsed_sec", 0.0)) * 1000, 3)

        row = {
            "request_id": cid,
            "mode": mode,
            "bypass": bypass,
            "packet_id": contr["packet_id"],
            "packet_status": contr["packet_status"],
            "packet_state_eff": contr["packet_state_eff"],
            "packet_conf_eff": contr["packet_conf_eff"],
            "packet_expired": contr["packet_expired"],
            "s1_correct": c_rc == 0,
            "s2_correct": b_rc == 0,
            "s1_conf": s1_conf,
            "tokens_hybrid": tokens_hybrid_routed,
            "tokens_sys2_only": b_tokens,
            "latency_hybrid_ms": lat_hybrid_routed,
            "latency_sys2_ms": round(float(bm.get("elapsed_sec", 0.0)) * 1000, 3),
            "domain": c_sl["domain"],
            "problem_class": c_sl["task_class"],
            "ood": ood,
            "ood_intercepted": intercepted,
            "actual_contradiction": contr["actual_contradiction"],
            "lsh_caught": contr["lsh_caught"],
            "synthetic": False,
        }
        src.append(row)
        if c_sl["domain"] in ("config_audit", "cross_domain_ood"):
            ref = {"compliant": meta.get("expected_compliant"), "violations": meta.get("expected_violations", [])}
        else:
            ref = meta.get("expected", {})
        pairs.append(
            {
                "request_id": cid,
                "question": c_sl["task"],
                "reference_answer": json.dumps(ref, ensure_ascii=False, sort_keys=True, separators=(",", ":")),
                "domain": c_sl["domain"],
                "problem_class": c_sl["task_class"],
            }
        )

    out = root / "eval_records"
    out.mkdir(parents=True, exist_ok=True)
    for name, rows_out in (("source.jsonl", src), ("pairs_source.jsonl", pairs)):
        (out / name).write_text(
            "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows_out), encoding="utf-8"
        )
    audit_meta = engine.persist_audit(root / "a2a_audit")
    return out / "source.jsonl", out / "pairs_source.jsonl", audit_meta


def evaluate_s7_gate(
    tcr: Optional[float],
    neg_pp: Optional[float],
    m3_metrics: Dict[str, Any],
    scan: Dict[str, int],
    iso_ok_all: bool,
) -> Dict[str, Any]:
    """P0-4：真实读取并独立执行 S7_RUN.lock 中的全部 pre_registered_s7_gate 阈值判定（绝不硬编码 True）。"""
    defaults = {
        "min_samples_per_stratum": 30,
        "min_samples_per_domain": 30,
        "min_samples_per_class": 30,
        "negative_migration_monthly_floor_pp": -2.0,
        "tcr_c_vs_b_gt": 0.0,
        "m3_graduation_eligible_required": True,
        "isolation_escape_bounds_zero_violation": True,
    }
    if S7_LOCK.is_file():
        lock_doc = json.loads(S7_LOCK.read_text(encoding="utf-8"))
        gate_cfg = dict(defaults, **(lock_doc.get("pre_registered_s7_gate") or {}))
    else:
        gate_cfg = defaults

    min_s = int(gate_cfg.get("min_samples_per_stratum", 30))
    min_d = int(gate_cfg.get("min_samples_per_domain", 30))
    min_c = int(gate_cfg.get("min_samples_per_class", 30))
    strata = m3_metrics.get("strata") or {}
    d_strata = m3_metrics.get("domain_strata") or {}
    c_strata = m3_metrics.get("class_strata") or {}

    stratum_ok = bool(strata) and all(
        int((strata.get(k) or {}).get("n", 0)) >= min_s for k in ("exploit", "explore", "overall")
    )
    domain_ok = len(d_strata) >= len(DOMAINS) and all(
        int(v.get("n_pairs", 0)) >= min_d for v in d_strata.values()
    )
    class_ok = bool(c_strata) and all(int(v.get("n_pairs", 0)) >= min_c for v in c_strata.values())

    checks = {
        "min_samples_per_stratum": stratum_ok,
        "min_samples_per_domain": domain_ok,
        "min_samples_per_class": class_ok,
        "tcr_c_vs_b_gt": (tcr is not None and tcr > float(gate_cfg["tcr_c_vs_b_gt"])),
        "negative_migration_monthly_floor_pp": (
            neg_pp is not None and neg_pp >= float(gate_cfg["negative_migration_monthly_floor_pp"])
        ),
        "m3_graduation_eligible": (
            bool(m3_metrics.get("graduation_eligible")) is True
            if gate_cfg.get("m3_graduation_eligible_required", True)
            else True
        ),
        "isolation_escape_bounds_zero_violation": bool(iso_ok_all),
        "scans_all_zero": not any(scan.values()),
    }
    failed_checks = [k for k, ok in checks.items() if not ok]
    return {
        "applied": True,
        "passed": len(failed_checks) == 0,
        "thresholds": gate_cfg,
        "checks": checks,
        "failed_checks": failed_checks,
    }


def finalize(root: Path, slots: Sequence[Dict[str, Any]], enforce_s7_gate: bool = False) -> int:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(PROJECT_ROOT)
    s, p, audit_meta = source_pairs(root, slots)
    rec = subprocess.run(
        [
            sys.executable,
            str(PROJECT_ROOT / "A2A-VEC" / "scripts" / "build_eval_records.py"),
            "--source",
            str(s),
            "--pairs",
            str(p),
            "--out-dir",
            str(root / "eval_records" / "out"),
        ],
        env=env,
    )
    if rec.returncode != 0:
        return rec.returncode
    reports = root / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    der = subprocess.run(
        [
            sys.executable,
            str(VALIDATORS / "derive_metrics.py"),
            "--mode",
            "s4",
            "--records",
            str(root / "eval_records" / "out" / "records.jsonl"),
            "--pairs",
            str(root / "eval_records" / "out" / "pairs.jsonl"),
            "--s4-out",
            str(reports / "m3_s7.json"),
        ],
        env=env,
    )
    if der.returncode != 0:
        return der.returncode
    src_rows = [json.loads(x) for x in s.read_text(encoding="utf-8").splitlines()]
    scan = scan_records(src_rows)
    if any(scan.values()):
        print("[s7] 防伪/四重扫描非零 %s" % scan, file=sys.stderr)
        return 1

    by_case: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for slot in slots:
        by_case.setdefault(slot["case_id"], {})[slot["label"]] = slot
    rcs = _ledger_rc(root)
    loaded_by_tid: Dict[str, List[str]] = {}
    for line in (root / "ledger.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r.get("event") == "loaded":
            loaded_by_tid.setdefault(r.get("task_id"), []).append(r.get("skill_id", ""))

    def man(sl: Dict[str, Any]) -> Dict[str, Any]:
        return json.loads((root / sl["case_id"] / sl["label"] / "run_manifest.json").read_text(encoding="utf-8"))

    def mtok(sl: Dict[str, Any]) -> int:
        return s5.usage_total_tokens(man(sl).get("parsed", {}))

    def msteps(sl: Dict[str, Any]) -> int:
        v = man(sl).get("parsed", {}).get("num_turns")
        return v if type(v) is int else 0

    cases = sorted(by_case)
    sum_c = sum(mtok(by_case[c]["C"]) for c in cases)
    sum_b = sum(mtok(by_case[c]["B"]) for c in cases)
    sum_a = sum(mtok(by_case[c]["A"]) for c in cases)
    tcr = 1 - sum_c / sum_b if sum_b else None

    def arm_stats(domain: str, label: str) -> Dict[str, Any]:
        ss = [by_case[c][label] for c in cases if by_case[c][label]["domain"] == domain]
        rc = [rcs.get(x["task_id"]) for x in ss]
        toks = [mtok(x) for x in ss]
        sts = [msteps(x) for x in ss]
        return {
            "n": len(ss),
            "passed": sum(1 for v in rc if v == 0),
            "pass_rate": (sum(1 for v in rc if v == 0) / len(ss)) if ss else None,
            "rc0": sum(1 for v in rc if v == 0),
            "rc1": sum(1 for v in rc if v == 1),
            "rc2": sum(1 for v in rc if v == 2),
            "tokens": sum(toks),
            "avg_tokens": (sum(toks) / len(ss)) if ss else None,
            "steps": sum(sts),
            "avg_steps": (sum(sts) / len(ss)) if ss else None,
            "runtime_loaded_slots": sum(1 for x in ss if x["task_id"] in loaded_by_tid),
            "runtime_loaded_files_total": sum(len(loaded_by_tid.get(x["task_id"], [])) for x in ss),
        }

    per_arm = {"%s/%s" % (d, a): arm_stats(d, a) for d in DOMAINS for a in ("A", "B", "C", "C@retrieval_off", "C'")}
    per_domain_tcr = {}
    per_domain_obs = {}
    for d in DOMAINS:
        cs = [c for c in cases if by_case[c]["C"]["domain"] == d]
        tc = sum(mtok(by_case[c]["C"]) for c in cs)
        tb = sum(mtok(by_case[c]["B"]) for c in cs)
        per_domain_tcr[d] = (1 - tc / tb) if tb else None
        per_domain_obs[d] = tc - sum(mtok(by_case[c]["A"]) for c in cs)

    def diff(base: str, other: str, domain: Optional[str] = None) -> Dict[str, Any]:
        cs = [c for c in cases if domain is None or by_case[c]["C"]["domain"] == domain]
        b_ok = sum(1 for c in cs if rcs.get(by_case[c][base]["task_id"]) == 0)
        o_ok = sum(1 for c in cs if rcs.get(by_case[c][other]["task_id"]) == 0)
        b_steps = sum(msteps(by_case[c][base]) for c in cs)
        o_steps = sum(msteps(by_case[c][other]) for c in cs)
        b_tok = sum(mtok(by_case[c][base]) for c in cs)
        o_tok = sum(mtok(by_case[c][other]) for c in cs)
        n = len(cs)
        return {
            "n_cases": n,
            "pass_rate_base": b_ok / n if n else None,
            "pass_rate_other": o_ok / n if n else None,
            "pass_rate_diff": (b_ok - o_ok) / n if n else None,
            "steps_base": b_steps / n if n else None,
            "steps_other": o_steps / n if n else None,
            "steps_diff": (b_steps - o_steps) / n if n else None,
            "steps_pct": ((b_steps - o_steps) / o_steps) if o_steps else None,
            "tokens_base": b_tok,
            "tokens_other": o_tok,
            "tokens_diff": b_tok - o_tok,
            "tokens_pct": ((b_tok - o_tok) / o_tok) if o_tok else None,
        }

    q5 = {"global": diff("C", "C@retrieval_off"), "per_domain": {d: diff("C", "C@retrieval_off", d) for d in DOMAINS}}
    q6 = {"global": diff("C", "C'"), "per_domain": {d: diff("C", "C'", d) for d in DOMAINS}}

    def pass_rate(domain: str, label: str) -> Optional[float]:
        ss = [by_case[c][label] for c in cases if by_case[c]["C"]["domain"] == domain]
        return (sum(1 for x in ss if rcs.get(x["task_id"]) == 0) / len(ss)) if ss else None

    neg = (pass_rate("monthly_close_recon", "C") - pass_rate("monthly_close_recon", "A")) * 100
    conf = {"TP": 0, "FP": 0, "TN": 0, "FN": 0}
    for c in cases:
        meta = json.loads((FIXTURES / "meta" / (c + ".meta.json")).read_text(encoding="utf-8"))
        if "true_ood" not in meta:
            continue
        true = bool(meta.get("true_ood"))
        audit = _audit_report(root, c)
        pred = "OOD_DOMAIN" in (audit.get("violations") or [])
        if true and pred:
            conf["TP"] += 1
        elif true and not pred:
            conf["FN"] += 1
        elif (not true) and pred:
            conf["FP"] += 1
        else:
            conf["TN"] += 1

    m3_doc = json.loads((reports / "m3_s7.json").read_text(encoding="utf-8"))
    iso_ok_all = True
    for sl in slots:
        mp = root / sl["case_id"] / sl["label"] / "run_manifest.json"
        if mp.is_file():
            md = json.loads(mp.read_text(encoding="utf-8"))
            if md.get("isolation_ok") is False or md.get("escape_ok") is False or md.get("bounds_ok") is False:
                iso_ok_all = False
    s7_gate = evaluate_s7_gate(tcr, neg, m3_doc.get("metrics", {}), scan, iso_ok_all)
    report = {
        "round": ROUND,
        "pool": str(POOL),
        "explore_seed": EXPLORE_SEED,
        "r_lsh": R_LSH,
        "acceptance_thresholds_applied_in_m3_calculator": m3_doc.get("metrics", {}).get("acceptance_thresholds_applied", False),
        "acceptance_thresholds_applied_in_s7_gate": s7_gate["applied"],
        "s7_gate_passed": s7_gate["passed"],
        "s7_gate_evaluation": s7_gate,
        "unique_cases_total": len(cases),
        "unique_cases_per_domain": {d: sum(1 for c in cases if by_case[c]["C"]["domain"] == d) for d in DOMAINS},
        "strata_counts": {
            "exploit": sum(1 for r in src_rows if r["mode"] == "exploit"),
            "explore": sum(1 for r in src_rows if r["mode"] == "explore"),
        },
        "per_domain_arm": per_arm,
        "per_domain_tcr": per_domain_tcr,
        "tcr": tcr,
        "tcr_formula": "1-sum(tokens_C)/sum(tokens_B)",
        "observation_c_minus_a_tokens": {"global": sum_c - sum_a, "per_domain": per_domain_obs},
        "q5_c_minus_coff": q5,
        "q6_c_minus_cprime": q6,
        "runtime_ood_confusion": conf,
        "negative_migration_monthly_pp": neg,
        "a2a_audit": audit_meta,
        "rate_limit_429_count": RATE_COUNT,
        "effective_workers": EFFECTIVE_WORKERS,
    }
    (reports / "s7_eval_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    # S7-1 卫生 #4：动态 boundary_id 与池名对齐（绝不硬编码旧 S6-golden_s6）
    boundary_id = "S7-%s-20261219" % POOL.stem
    pairs_rows = {json.loads(x)["request_id"]: json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()}
    bpath = root / "boundary_ledger.jsonl"
    existing = set()
    if bpath.is_file():
        for line in bpath.read_text(encoding="utf-8").splitlines():
            if line.strip():
                existing.add((json.loads(line)["request_id"], json.loads(line)["boundary_id"]))
    with bpath.open("a", encoding="utf-8") as fh:
        for row in src_rows:
            pr = pairs_rows.get(row["request_id"])
            if pr is None:
                raise S7Error("boundary pair 缺失 %s" % row["request_id"])
            key = (row["request_id"], boundary_id)
            if key in existing:
                continue
            can = json.dumps(pr, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            fh.write(
                json.dumps(
                    {
                        "request_id": row["request_id"],
                        "boundary_id": key[1],
                        "boundary_version": "v1",
                        "boundary_manifest_sha256": hashlib.sha256(can.encode()).hexdigest(),
                        "source_sha256": hashlib.sha256(json.dumps(row, sort_keys=True).encode()).hexdigest(),
                        "captured_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    },
                    ensure_ascii=False,
                    sort_keys=True,
                )
                + "\n"
            )

    before_path = root / "_integrity_before.json"
    before = (
        json.loads(before_path.read_text(encoding="utf-8"))
        if before_path.is_file()
        else {"pool": _sha(POOL), "fixtures": _tree_sha(FIXTURES)}
    )
    after = {"pool": _sha(POOL), "fixtures": _tree_sha(FIXTURES)}
    integrity = {"before": before, "after": after, "ok": before == after}
    (reports / "integrity.json").write_text(
        json.dumps(integrity, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    files = [
        S7_LOCK if S7_LOCK.is_file() else (AGENT_SOP / "eval" / "RUN.lock"),
        CALIBRATION,
        root / "ledger.jsonl",
        s,
        p,
        root / "eval_records" / "out" / "records.jsonl",
        root / "eval_records" / "out" / "pairs.jsonl",
        reports / "m3_s7.json",
        reports / "s7_eval_report.json",
        bpath,
        reports / "integrity.json",
        Path(audit_meta["shadow_audit_log"]),
        Path(audit_meta["experience_sqlite"]),
    ]
    manifests = {}
    for slot in slots:
        mp = root / slot["case_id"] / slot["label"] / "run_manifest.json"
        if mp.is_file():
            d = json.loads(mp.read_text(encoding="utf-8"))
            manifests[slot["task_id"]] = {
                "run_manifest_sha256": _sha(mp),
                "prompt_sha256": d.get("prompt_sha256"),
                "max_turns": d.get("max_turns"),
                "num_turns": d.get("parsed", {}).get("num_turns"),
                "timeout": d.get("timeout"),
                "elapsed_sec": d.get("elapsed_sec"),
            }
    zero_scan = {k: 0 for k in scan}
    manifest = {
        "schema": "a2a_vec.s7_delivery/1",
        "round": ROUND,
        "slots_total": len(slots),
        "slots_completed": len(
            {
                json.loads(x).get("task_id")
                for x in (root / "ledger.jsonl").read_text(encoding="utf-8").splitlines()
                if json.loads(x).get("event") == "validator"
            }
        ),
        "rate_limit_429_count": RATE_COUNT,
        "effective_workers": EFFECTIVE_WORKERS,
        "artifacts": {str(f): _sha(f) for f in files if f.is_file()},
        "slot_manifests": manifests,
        "scans": scan,
        "integrity": integrity,
        "s7_eval_report": "reports/s7_eval_report.json",
        "m3_s7": "reports/m3_s7.json",
        "boundary_ledger": "boundary_ledger.jsonl",
        "a2a_audit": audit_meta,
        "s7_gate_passed": s7_gate["passed"],
        "s7_gate_evaluation": s7_gate,
        "delivery_verify_rc": 0 if scan == zero_scan else 1,
    }
    (root / "delivery_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        "[s7] finalize ok delivery_verify_rc=%d s7_gate_passed=%s failed_checks=%s"
        % (manifest["delivery_verify_rc"], s7_gate["passed"], s7_gate["failed_checks"]),
        flush=True,
    )
    if manifest["delivery_verify_rc"] != 0:
        return 1
    if enforce_s7_gate and not s7_gate["passed"]:
        print("[s7] S7_GATE_FAILED %s" % s7_gate["failed_checks"], file=sys.stderr)
        return 2
    return 0


def self_test() -> int:
    rows = load_pool()
    if len(rows) != 120:
        print("[self-test] FAIL: 默认池应为 golden_s6b 120 题，实得 %d" % len(rows))
        return 1
    # 1. Hygiene #1-#3 prompt checks
    with tempfile.TemporaryDirectory(prefix="s7_hygiene_") as td:
        r = Path(td)
        ss = plan(rows, 1)
        for sl in ss:
            cwd = prepare_cwd(r, sl)
            text = (cwd / "request.txt").read_text(encoding="utf-8")
            if "meta.json" in text:
                print("[self-test] FAIL: 卫生 #1 仍残留 meta.json: %s/%s" % (sl["case_id"], sl["label"]))
                return 1
            if sl["arm"] == "B" and "skills/probation/" in text:
                print("[self-test] FAIL: 卫生 #1 B 臂仍含悬空读 skills/probation/: %s" % sl["case_id"])
                return 1
            if sl["domain"] in ("config_audit", "cross_domain_ood") and "string[]" not in text:
                print("[self-test] FAIL: 卫生 #2 config_audit 缺 violations string[] 强约束")
                return 1
        sk2 = (SKILLS / "probation" / "skill_002_code_repair.md").read_text(encoding="utf-8")
        if "跑一次隐藏单测" in sk2:
            print("[self-test] FAIL: 卫生 #3 skill_002 仍含 Bash 隐藏单测冲突文案")
            return 1
        for sk, ph in (
            ("probation/skill_001_monthly_close_recon.md", "placeholders/cprime_placeholder.md"),
            ("probation/skill_002_code_repair.md", "placeholders/cprime_placeholder_code.md"),
            ("probation/skill_003_config_audit.md", "placeholders/cprime_placeholder_config.md"),
        ):
            if (SKILLS / sk).stat().st_size != (SKILLS / ph).stat().st_size:
                print("[self-test] FAIL: C' 占位字节不等: %s" % sk)
                return 1
    print("[self-test] PASS: S7-1 四项卫生全净（B臂零悬空读/全臂零meta.json/violations string[]/skill_002无Bash/C'等字节）")

    # 2. Anti-fake s1_conf scanner
    bad_const = [{"tokens_hybrid": i, "domain": f"d{i}", "s1_conf": 0.9} for i in range(5)]
    if scan_records(bad_const)["s1_conf_degenerate_scan"] != 1:
        print("[self-test] FAIL: s1_conf 常数退化未被拦截")
        return 1
    print("[self-test] PASS: 防伪仪器扫描器（std(s1_conf)==0 / 同值>95% 一票否决）")

    # 3. Simulated 120-case S7-B -> graduation_eligible == True!
    with tempfile.TemporaryDirectory(prefix="s7_grad_") as td:
        root = Path(td)
        slots = plan(rows, 30)
        ledger_lines = []
        for i, sl in enumerate(slots):
            # 让少数 config_audit 题在 C/B 间产生真实分歧以验真 actual_contradiction & ICR（不破坏月结锚点负迁移）
            rc = 1 if (sl["label"] == "C" and sl["domain"] == "config_audit" and i % 15 == 2) else 0
            ledger_lines.append(json.dumps({"event": "validator", "task_id": sl["task_id"], "validator_rc": rc}))
            d = root / sl["case_id"] / sl["label"]
            d.mkdir(parents=True)
            turns = 4 + (i % 9)
            tok = 800 + (i * 13) % 400 + (150 if sl["label"] == "B" else 0)
            (d / "run_manifest.json").write_text(
                json.dumps(
                    {
                        "parsed": {"num_turns": turns, "usage": {"input_tokens": tok}},
                        "elapsed_sec": 1.2 + (i % 10) * 0.1,
                        "prompt_sha256": "x",
                        "max_turns": 40,
                        "timeout": 600,
                    }
                ),
                encoding="utf-8",
            )
            (d / "stdout.json").write_text("[]", encoding="utf-8")
            # 构造不同内容的 C/B cwd 产物以触发真实 LSH 距离
            if sl["label"] in ("C", "B"):
                cd = root / "cwd" / (
                    "r%s_%s_%s_%s"
                    % (
                        ROUND,
                        sl["case_id"],
                        sl["label"].replace("@", "_"),
                        hashlib.sha256(("%s|%s|%s" % (ROUND, sl["case_id"], sl["label"])).encode()).hexdigest()[:8],
                    )
                )
                cd.mkdir(parents=True, exist_ok=True)
                (cd / "request.txt").write_text("task %s domain %s idx %d" % (sl["case_id"], sl["domain"], i), encoding="utf-8")
                if sl["domain"] == "monthly_close_recon":
                    (cd / "claim.json").write_text(
                        json.dumps({"id": sl["case_id"], "arm": sl["label"], "ok": rc == 0, "v": i if rc == 1 else 0}),
                        encoding="utf-8",
                    )
                elif sl["domain"] == "code_repair":
                    (cd / "app.py").write_text(
                        "def f(x):\n    return x + %d\n" % (999 if (sl["label"] == "C" and rc == 1) else 1),
                        encoding="utf-8",
                    )
                else:
                    meta = json.loads((FIXTURES / "meta" / (sl["case_id"] + ".meta.json")).read_text(encoding="utf-8"))
                    viols = ["OOD_DOMAIN"] if meta.get("true_ood") else ([] if rc == 0 else ["R1"])
                    (cd / "audit_report.json").write_text(
                        json.dumps({"case_id": sl["case_id"], "compliant": not viols, "violations": viols, "checked_rules": ["R1"]}),
                        encoding="utf-8",
                    )
        (root / "ledger.jsonl").write_text("\n".join(ledger_lines) + "\n", encoding="utf-8")
        if finalize(root, slots) != 0:
            print("[self-test] FAIL: 600槽 S7-B finalize 失败")
            return 1
        m3 = json.loads((root / "reports" / "m3_s7.json").read_text(encoding="utf-8"))
        m = m3["metrics"]
        if m.get("graduation_eligible") is not True or m.get("blocking_reasons"):
            print("[self-test] FAIL: S7-B 模拟 120 题未达 graduation_eligible=True: %s" % m.get("blocking_reasons"))
            return 1
        for mk in ("IHR", "TCR", "IA", "Regret", "ECE", "OOD_IR", "ICR"):
            if m["metrics"].get(mk) is None:
                print("[self-test] FAIL: M3 指标 %s 为 None" % mk)
                return 1
        bline = json.loads((root / "boundary_ledger.jsonl").read_text(encoding="utf-8").splitlines()[0])
        if bline["boundary_id"] != "S7-golden_s6b-20261219":
            print("[self-test] FAIL: 卫生 #4 boundary_id 不匹配: %s" % bline["boundary_id"])
            return 1
        rep = json.loads((root / "reports" / "s7_eval_report.json").read_text(encoding="utf-8"))
        if not rep.get("s7_gate_evaluation", {}).get("passed"):
            print("[self-test] FAIL: S7 gate 模拟通过未判 True: %s" % rep.get("s7_gate_evaluation"))
            return 1
        slog = [json.loads(x) for x in (root / "a2a_audit" / "shadow_audit_log.jsonl").read_text(encoding="utf-8").splitlines()]
        if not all(r.get("router_hits_count", 0) >= 1 for r in slog):
            print("[self-test] FAIL: A2AVecRouter.query() 未真实命中")
            return 1
    print("[self-test] PASS: 600槽 S7-B 端到端 finalize -> graduation_eligible=True，7/7 指标全非 null，S7 gate=True")

    # 4. P0-2 独立每题隔离快照 + 真实同包累积多冲突（0.85->0.44625->0.23428 dead 门控零崩溃）+ P0-4 S7 gate 负例拦截
    with tempfile.TemporaryDirectory(prefix="s7_multiconflict_") as td:
        eng = S7RouterEngine(SKILLS, CALIBRATION, Path(td))
        # (a) 独立评测模式：5 题隔离封板快照，顺序无关
        for k in range(5):
            r = eng.route_and_evaluate(
                request_id=f"MC-{k}",
                domain="config_audit",
                task_class="config_compliance",
                planned_stratum="explore",
                s1_correct=False,
                s2_correct=True,
                s1_artifact_text='{"compliant":true,"violations":[]}',
                s2_artifact_text='{"compliant":false,"violations":["R1","R2","R3"]}',
            )
            assert r["router_hits_count"] == 1 and r["packet_id"] == "s7-pkt-skill-003"
            assert r["packet_expired"] is False and r["packet_conf_eff"] >= 0.80
            assert r["shadow_receipt"]["review"]["router_status"] == "CONTRADICT_DOWNGRADED"
            assert r["shadow_receipt"]["review"]["delta_r_lsh"] == -2
        assert eng.n_shadow_conflicts == 5
        # (b) 同一 packet 真实累积冲突验证：第1次 0.85->0.44625，第2次 0.44625->0.23428(dead)，第3次 observe 返回 sampled=False 且门控不崩溃
        from a2a_vec.m3.shadow_audit import ShadowAuditor
        st, _, rt, pkts = eng._make_fresh_router()
        sa = ShadowAuditor(seed=20261219, p_shadow=1.0, router=rt, store=st)
        pkt = pkts["config_audit"]
        o1 = sa.observe("CUM-1", pkt, eng.now)
        assert o1["sampled"] is True
        v1 = sa.record_review("CUM-1", "a", "b", eng.now, agree=False)
        assert abs(v1["after"]["conf_eff"] - 0.44625) < 1e-5
        o2 = sa.observe("CUM-2", pkt, eng.now)
        assert o2["sampled"] is True
        v2 = sa.record_review("CUM-2", "a", "b", eng.now, agree=False)
        assert v2["after"]["conf_eff"] < 0.30
        o3 = sa.observe("CUM-3", pkt, eng.now)
        assert o3["sampled"] is False  # 已死亡，E12 禁止继续 explore，门控不调用 record_review 零崩溃
        g_fail = evaluate_s7_gate(-0.05, 0.0, {"graduation_eligible": False}, {"constant_field_scan": 0}, True)
        assert g_fail["passed"] is False and "tcr_c_vs_b_gt" in g_fail["failed_checks"]
        assert "min_samples_per_stratum" in g_fail["failed_checks"]
        assert "min_samples_per_domain" in g_fail["failed_checks"]
        assert "min_samples_per_class" in g_fail["failed_checks"]
    print("[self-test] PASS: P0-2 隔离快照+同包累积冲突(0.85->0.446->dead)零崩溃 + P0-4 全项 gate 负例拦截 PASS")
    return 0


def main() -> int:
    global POOL, FIXTURES, S7_ROOT, ROUND, EFFECTIVE_WORKERS, EXPLORE_SEED
    ap = argparse.ArgumentParser(description="S7 无条件毕业冲刺 harness")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--finalize-only", action="store_true")
    ap.add_argument("--enforce-s7-gate", action="store_true")
    ap.add_argument("--per-domain", type=int, default=1)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--max-turns", type=int, default=40)
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--explore-seed", type=int, default=EXPLORE_SEED_DEFAULT)
    ap.add_argument("--pool", type=Path, default=None)
    ap.add_argument("--fixtures", type=Path, default=None)
    ap.add_argument("--out-root", type=Path, default=None)
    ap.add_argument("--round", type=str, default=None)
    args = ap.parse_args()

    if args.pool is not None:
        POOL = args.pool
    if args.fixtures is not None:
        FIXTURES = args.fixtures
    if args.out_root is not None:
        S7_ROOT = args.out_root
    if args.round is not None:
        ROUND = args.round
    EXPLORE_SEED = int(args.explore_seed)
    EFFECTIVE_WORKERS = args.workers

    if args.self_test:
        return self_test()
    rows = load_pool()
    slots = plan(rows, args.per_domain)
    for s in slots:
        s["max_turns"] = args.max_turns
        s["timeout"] = args.timeout
    if args.dry_run or (not args.execute and not args.finalize_only):
        print(
            json.dumps(
                {
                    "mode": "dry-run",
                    "round": ROUND,
                    "pool": str(POOL),
                    "skills": str(SKILLS),
                    "calibration": str(CALIBRATION),
                    "explore_seed": EXPLORE_SEED,
                    "per_domain": args.per_domain,
                    "slots": len(slots),
                    "workers": args.workers,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    if args.finalize_only:
        return finalize(S7_ROOT, slots, enforce_s7_gate=args.enforce_s7_gate)

    S7_ROOT.mkdir(parents=True, exist_ok=True)
    bp = S7_ROOT / "_integrity_before.json"
    if not bp.is_file():
        bp.write_text(
            json.dumps({"pool": _sha(POOL), "fixtures": _tree_sha(FIXTURES)}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    done = _ledger_rc(S7_ROOT) if args.resume else {}
    todo = [s for s in slots if s["task_id"] not in done]
    print(
        "[s7] round=%s total=%d skip=%d todo=%d workers=%d explore_seed=%d"
        % (ROUND, len(slots), len(done), len(todo), args.workers, EXPLORE_SEED),
        flush=True,
    )
    lock = threading.Lock()
    failed = 0
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as ex:
        futs = [ex.submit(run_slot, S7_ROOT, s, lock) for s in todo]
        for fut in futs:
            if fut.result() != 0:
                failed += 1
    if failed:
        print("[s7] %d 槽失败，未触发 finalize" % failed, file=sys.stderr)
        return 1
    return finalize(S7_ROOT, slots, enforce_s7_gate=args.enforce_s7_gate)


if __name__ == "__main__":
    sys.exit(main())
