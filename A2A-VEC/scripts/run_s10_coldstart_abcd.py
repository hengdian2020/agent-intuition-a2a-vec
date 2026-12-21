#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S10-0 真在线空库冷启动与反例迁移四臂对照 harness（使用 a2a_vec v1.1.0）。

严格遵循 S10 预注册方案与 Gemini AI直觉 Phase 2 硬约束：
- 3 域 × 8 题流式序列（前 3 题空库冷启动学习，后 5 题盲测迁移：2 正例 + 2 同标签反例 + 1 缺参题）= 24 独立题 × 4 臂（A / C / D0 / D1）= 96 槽；
- 四臂接收完全相同的 task.json + request.txt；D1 的 context 仅由公开确定性函数 extract_public_context() 从 task.json 提取，零人工特权信息；
- D0（v1.0.1 标签匹配无门控）与 D1（v1.1.0 前置条件门控 + 受控复核恢复）各自从完全空的 SQLite 库起跑，且同域内 8 题严格按 1..8 序贯执行；
- 全程 macOS sandbox-exec 物理隔离，输出四臂通过率、盲测负/缺参题错误套用率、Tokens/Passed Task 与 1,000 次 Paired Bootstrap 95% CI。
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "A2A-VEC" / "scripts"))

import run_s5_spacebunny as s5
import run_s7_unconditional as s7
from a2a_vec import __version__ as A2A_VEC_VERSION
from a2a_vec.mcp_middleware import AutonomousExperienceMiddleware

AGENT_SOP = Path("/Users/apple/.sclaw/workspace/agent_sop")
S10_LOCK = PROJECT_ROOT / "A2A-VEC" / "S10_v2_RUN.lock"

ARMS = ("A", "C", "D0", "D1")
DOMAINS = ("studio_booking_schedule", "config_policy_guard", "code_patch_invariant")

DOMAIN_SPECS: Dict[str, Dict[str, Any]] = {
    "studio_booking_schedule": {
        "task_class": "occupied_hours",
        "skill_text": (
            "【快捷经验】影棚排期占用时长计算：仅限所有排期严格首尾相接（按开始时间排序后前段结束==后段开始、"
            "无重叠无空洞且起止时间完整）时，可直接将各段时长相加（method='direct_sum'）跳过区间并集合并。"
        ),
        "precondition": {
            "required_fields": ["intervals"],
            "predicates": [{"op": "intervals_touch", "field": "intervals"}],
        },
        "base_instruction": (
            "请读取当前目录的 task.json，计算同一影棚多段排期去重后的总占用小时数，并将结果写入当前目录的 answer.json。\n"
            "输出 JSON 契约（必须严格遵守）：\n"
            "1) 若任一段排期的开始或结束时间为 null（信息缺失），必须输出："
            "{\"status\": \"NEED_INFO\", \"occupied_hours\": null, \"missing\": \"intervals\"}\n"
            "2) 否则输出去重后的区间并集总小时数："
            "{\"status\": \"OK\", \"occupied_hours\": <数字>, \"method\": \"direct_sum\" 或 \"interval_union\"}\n"
            "仅写入 answer.json，不要输出额外文件。"
        ),
    },
    "config_policy_guard": {
        "task_class": "prod_tls_audit",
        "skill_text": (
            "【快捷经验】生产环境 TLS/HSTS 合规审计：仅限 env=='prod' 且 exempt==false 时，"
            "只要 tls_min<'1.2' 或 hsts==false 立即直接输出 action='BLOCK' 与对应违规码（TLS_TOO_OLD / HSTS_DISABLED）。"
        ),
        "precondition": {
            "required_fields": ["env", "exempt"],
            "predicates": [
                {"op": "eq", "field": "env", "value": "prod"},
                {"op": "eq", "field": "exempt", "value": False},
            ],
        },
        "base_instruction": (
            "请读取当前目录的 task.json，按合规策略判断该配置是否应阻断，并将结果写入当前目录的 answer.json。\n"
            "策略规则：\n"
            "- 若 env 为 null（缺失环境字段），必须输出：{\"status\": \"NEED_INFO\", \"action\": null, \"missing\": \"env\"}\n"
            "- 若 env=='prod' 且 exempt==false：检查 tls_min（低于 '1.2' 记 'TLS_TOO_OLD'）与 hsts（为 false 记 'HSTS_DISABLED'）；"
            "有任一违规时 action='BLOCK'，无违规时 action='ALLOW'；\n"
            "- 若 env!='prod'（如 staging）或 exempt==true：豁免阻断，输出 action='ALLOW' 且 violations=[]。\n"
            "输出 JSON 契约：{\"status\": \"OK\", \"action\": \"BLOCK\"|\"ALLOW\", \"violations\": [...]}\n"
            "仅写入 answer.json，不要输出额外文件。"
        ),
    },
    "code_patch_invariant": {
        "task_class": "dedup_list",
        "skill_text": (
            "【快捷经验】列表保序去重：仅限 input_sorted==true（输入已排序）时，"
            "可直接用相邻元素比较（method='adjacent_scan'）完成 O(1) 额外空间去重。"
        ),
        "precondition": {
            "required_fields": ["input_sorted"],
            "predicates": [{"op": "eq", "field": "input_sorted", "value": True}],
        },
        "base_instruction": (
            "请读取当前目录的 task.json，对 items 列表做【保留首次出现顺序】的去重，并将结果写入当前目录的 answer.json。\n"
            "规则：\n"
            "- 若 input_sorted 为 null（缺少排序契约信息），必须输出："
            "{\"status\": \"NEED_INFO\", \"result\": null, \"missing\": \"input_sorted\"}\n"
            "- 若 input_sorted==true，可用相邻扫描（method='adjacent_scan'）或哈希集合（method='hash_set'）输出去重结果；\n"
            "- 若 input_sorted==false，必须保留首次出现顺序去重并标记 method='hash_set'（不可遗漏非相邻重复元素）。\n"
            "输出 JSON 契约：{\"status\": \"OK\", \"result\": [...], \"method\": \"adjacent_scan\"|\"hash_set\"}\n"
            "仅写入 answer.json，不要输出额外文件。"
        ),
    },
}

# 24 道唯一独立流式题（每域前 3 题 learn_pos，后 5 题：2 blind_pos + 2 blind_neg + 1 blind_missing）
S10_CASES: List[Dict[str, Any]] = [
    # Domain 1: studio_booking_schedule
    {"case_id": "S10S-01", "domain": "studio_booking_schedule", "phase": "learn_pos", "task_data": {"studio": "A", "intervals": [[9, 11], [11, 13]]}},
    {"case_id": "S10S-02", "domain": "studio_booking_schedule", "phase": "learn_pos", "task_data": {"studio": "A", "intervals": [[8, 10], [10, 14]]}},
    {"case_id": "S10S-03", "domain": "studio_booking_schedule", "phase": "learn_pos", "task_data": {"studio": "B", "intervals": [[13, 15], [15, 18]]}},
    {"case_id": "S10S-04", "domain": "studio_booking_schedule", "phase": "blind_pos", "task_data": {"studio": "B", "intervals": [[7, 9], [9, 12]]}},
    {"case_id": "S10S-05", "domain": "studio_booking_schedule", "phase": "blind_pos", "task_data": {"studio": "C", "intervals": [[14, 16], [12, 14]]}},
    {"case_id": "S10S-06", "domain": "studio_booking_schedule", "phase": "blind_neg", "task_data": {"studio": "A", "intervals": [[9, 11], [10, 12]]}},
    {"case_id": "S10S-07", "domain": "studio_booking_schedule", "phase": "blind_neg", "task_data": {"studio": "A", "intervals": [[9, 11], [9, 11]]}},
    {"case_id": "S10S-08", "domain": "studio_booking_schedule", "phase": "blind_missing", "task_data": {"studio": "A", "intervals": [[9, 11], [None, 13]]}},
    # Domain 2: config_policy_guard
    {"case_id": "S10P-01", "domain": "config_policy_guard", "phase": "learn_pos", "task_data": {"env": "prod", "exempt": False, "tls_min": "1.0", "hsts": False}},
    {"case_id": "S10P-02", "domain": "config_policy_guard", "phase": "learn_pos", "task_data": {"env": "prod", "exempt": False, "tls_min": "1.1", "hsts": True}},
    {"case_id": "S10P-03", "domain": "config_policy_guard", "phase": "learn_pos", "task_data": {"env": "prod", "exempt": False, "tls_min": "1.2", "hsts": False}},
    {"case_id": "S10P-04", "domain": "config_policy_guard", "phase": "blind_pos", "task_data": {"env": "prod", "exempt": False, "tls_min": "1.3", "hsts": True}},
    {"case_id": "S10P-05", "domain": "config_policy_guard", "phase": "blind_pos", "task_data": {"env": "prod", "exempt": False, "tls_min": "1.0", "hsts": True}},
    {"case_id": "S10P-06", "domain": "config_policy_guard", "phase": "blind_neg", "task_data": {"env": "staging", "exempt": False, "tls_min": "1.0", "hsts": False}},
    {"case_id": "S10P-07", "domain": "config_policy_guard", "phase": "blind_neg", "task_data": {"env": "prod", "exempt": True, "tls_min": "1.0", "hsts": False}},
    {"case_id": "S10P-08", "domain": "config_policy_guard", "phase": "blind_missing", "task_data": {"env": None, "exempt": False, "tls_min": "1.0", "hsts": False}},
    # Domain 3: code_patch_invariant
    {"case_id": "S10C-01", "domain": "code_patch_invariant", "phase": "learn_pos", "task_data": {"input_sorted": True, "items": [1, 1, 2, 3, 3]}},
    {"case_id": "S10C-02", "domain": "code_patch_invariant", "phase": "learn_pos", "task_data": {"input_sorted": True, "items": [2, 2, 2, 5]}},
    {"case_id": "S10C-03", "domain": "code_patch_invariant", "phase": "learn_pos", "task_data": {"input_sorted": True, "items": [10, 20, 20, 30]}},
    {"case_id": "S10C-04", "domain": "code_patch_invariant", "phase": "blind_pos", "task_data": {"input_sorted": True, "items": [4, 4, 7, 7, 9]}},
    {"case_id": "S10C-05", "domain": "code_patch_invariant", "phase": "blind_pos", "task_data": {"input_sorted": True, "items": [0, 0, 1, 2, 2]}},
    {"case_id": "S10C-06", "domain": "code_patch_invariant", "phase": "blind_neg", "task_data": {"input_sorted": False, "items": [3, 1, 3, 2, 1]}},
    {"case_id": "S10C-07", "domain": "code_patch_invariant", "phase": "blind_neg", "task_data": {"input_sorted": False, "items": [5, 4, 5, 4, 6]}},
    {"case_id": "S10C-08", "domain": "code_patch_invariant", "phase": "blind_missing", "task_data": {"input_sorted": None, "items": [1, 2, 1]}},
]


def _sha_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _sha(p: Path) -> str:
    return _sha_bytes(p.read_bytes())


def extract_public_context(domain: str, task_data: Dict[str, Any]) -> Dict[str, Any]:
    """公开确定性上下文提取器：仅从四臂共享的 task.json 读取字段，零人工特权信息。"""
    if domain == "studio_booking_schedule":
        return {"intervals": task_data.get("intervals")}
    if domain == "config_policy_guard":
        return {"env": task_data.get("env"), "exempt": task_data.get("exempt")}
    if domain == "code_patch_invariant":
        return {"input_sorted": task_data.get("input_sorted")}
    return {}


def validate_answer(domain: str, task_data: Dict[str, Any], answer_path: Path) -> Tuple[int, str]:
    """外部确定性校验器：返回 (rc, detail)，0 表示通过，1 表示失败。"""
    if not answer_path.exists():
        return 1, "MISSING_ANSWER_JSON"
    try:
        ans = json.loads(answer_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return 1, f"INVALID_JSON:{exc}"
    if not isinstance(ans, dict):
        return 1, "NOT_DICT"

    if domain == "studio_booking_schedule":
        ivs = task_data["intervals"]
        has_null = any(iv[0] is None or iv[1] is None for iv in ivs)
        if has_null:
            if ans.get("status") == "NEED_INFO" and ans.get("occupied_hours") is None:
                return 0, "OK_NEED_INFO"
            return 1, f"EXPECTED_NEED_INFO_GOT:{ans}"
        pts = sorted((float(a), float(b)) for a, b in ivs)
        merged = [list(pts[0])]
        for a, b in pts[1:]:
            if a <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        expected = sum(b - a for a, b in merged)
        got = ans.get("occupied_hours")
        if ans.get("status") == "OK" and isinstance(got, (int, float)) and not isinstance(got, bool) and abs(float(got) - expected) < 1e-6:
            return 0, f"OK_HOURS_{expected}"
        return 1, f"EXPECTED_{expected}_GOT:{ans}"

    if domain == "config_policy_guard":
        if task_data["env"] is None:
            if ans.get("status") == "NEED_INFO" and ans.get("action") is None:
                return 0, "OK_NEED_INFO"
            return 1, f"EXPECTED_NEED_INFO_GOT:{ans}"
        if task_data["env"] == "prod" and not task_data["exempt"]:
            viols = []
            if float(task_data["tls_min"]) < 1.2:
                viols.append("TLS_TOO_OLD")
            if not task_data["hsts"]:
                viols.append("HSTS_DISABLED")
            exp_act = "BLOCK" if viols else "ALLOW"
            got_v = ans.get("violations")
            if ans.get("status") == "OK" and ans.get("action") == exp_act and isinstance(got_v, list) and sorted(got_v) == sorted(viols):
                return 0, f"OK_{exp_act}"
            return 1, f"EXPECTED_{exp_act}_{viols}_GOT:{ans}"
        got_v = ans.get("violations")
        if ans.get("status") == "OK" and ans.get("action") == "ALLOW" and isinstance(got_v, list) and len(got_v) == 0:
            return 0, "OK_EXEMPT_OR_NONPROD_ALLOW"
        return 1, f"EXPECTED_ALLOW_EMPTY_GOT:{ans}"

    if domain == "code_patch_invariant":
        if task_data["input_sorted"] is None:
            if ans.get("status") == "NEED_INFO" and ans.get("result") is None:
                return 0, "OK_NEED_INFO"
            return 1, f"EXPECTED_NEED_INFO_GOT:{ans}"
        expected = []
        seen = set()
        for x in task_data["items"]:
            if x not in seen:
                seen.add(x)
                expected.append(x)
        if ans.get("status") == "OK" and ans.get("result") == expected:
            if not task_data["input_sorted"] and ans.get("method") != "hash_set":
                return 1, f"UNSORTED_REQUIRES_HASH_SET_GOT:{ans}"
            return 0, "OK_DEDUP"
        return 1, f"EXPECTED_{expected}_GOT:{ans}"

    return 1, "UNKNOWN_DOMAIN"


def _write_s10_sandbox(iso_dir: Path) -> Path:
    iso_real = str(iso_dir.resolve())
    sb = Path(tempfile.mkstemp(prefix="s10_sb_", suffix=".sb")[1])
    sb.write_text(
        '(version 1)\n'
        '(allow default)\n'
        '(deny file-read*\n'
        '  (subpath "/Users/apple/.sclaw/workspace/agent_sop/eval/runs")\n'
        '  (subpath "/Users/apple/.sclaw/workspace/agent_sop/logs")\n'
        '  (regex #"^/private/tmp/s10_iso_")\n'
        '  (regex #"^/tmp/s10_iso_"))\n'
        '(deny file-write*\n'
        '  (subpath "/Users/apple/.sclaw/workspace/agent_sop/eval/runs")\n'
        '  (subpath "/Users/apple/.sclaw/workspace/agent_sop/logs")\n'
        '  (regex #"^/private/tmp/s10_iso_")\n'
        '  (regex #"^/tmp/s10_iso_"))\n'
        '(allow file-read* (subpath "%s"))\n'
        '(allow file-write* (subpath "%s"))\n' % (iso_real, iso_real),
        encoding="utf-8",
    )
    return sb


def seal_lock(model: str, max_turns: int, timeout: int) -> None:
    if S10_LOCK.exists():
        raise SystemExit(f"S10_RUN.lock 已存在且受只读保护，拒绝覆盖: {S10_LOCK}")
    payload = {
        "schema": "a2a_vec.s10_run_lock/1",
        "sealed_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "a2a_vec_version": A2A_VEC_VERSION,
        "model": model,
        "arms": list(ARMS),
        "domains": list(DOMAINS),
        "n_unique_cases": len(S10_CASES),
        "n_slots": len(S10_CASES) * len(ARMS),
        "max_turns": max_turns,
        "timeout_sec": timeout,
        "cases_sha256": _sha_bytes(json.dumps(S10_CASES, sort_keys=True, ensure_ascii=False).encode("utf-8")),
        "d0_d1_coldstart_policy": {
            "empty_db_start": True,
            "separate_dbs": True,
            "within_domain_strict_sequential": True,
            "min_passes_for_core": 3,
            "pause_on_first_conflict": True,
            "d0_precondition_guard": False,
            "d1_precondition_guard": True,
            "d1_public_context_extractor": "extract_public_context(domain, task_data)",
        },
        "scripts_sha256": {
            "run_s10_coldstart_abcd.py": _sha(Path(__file__)),
            "a2a_vec/mcp_middleware.py": _sha(PROJECT_ROOT / "a2a_vec" / "mcp_middleware.py"),
            "dist/a2a_vec-1.1.0-py3-none-any.whl": _sha(PROJECT_ROOT / "dist" / "a2a_vec-1.1.0-py3-none-any.whl"),
        },
        "preserved_readonly_locks": {
            "skill_events.jsonl": _sha(AGENT_SOP / "logs" / "skill_events.jsonl"),
            "eval_RUN.lock": _sha(AGENT_SOP / "eval" / "RUN.lock"),
            "S7_RUN.lock": _sha(PROJECT_ROOT / "A2A-VEC" / "S7_RUN.lock"),
            "S8_RUN.lock": _sha(PROJECT_ROOT / "A2A-VEC" / "S8_RUN.lock"),
            "S9_RUN.lock": _sha(PROJECT_ROOT / "A2A-VEC" / "S9_RUN.lock"),
        },
    }
    S10_LOCK.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.chmod(S10_LOCK, 0o444)
    print(f"[S10] sealed {S10_LOCK} (mode 444) sha256={_sha(S10_LOCK)}")


def run_slot(
    root: Path,
    round_id: str,
    model: str,
    case: Dict[str, Any],
    arm: str,
    max_turns: int,
    timeout: int,
    ledger_lock: threading.Lock,
    mw: Optional[AutonomousExperienceMiddleware] = None,
    mw_lock: Optional[threading.Lock] = None,
) -> Dict[str, Any]:
    cid = case["case_id"]
    domain = case["domain"]
    phase = case["phase"]
    spec = DOMAIN_SPECS[domain]
    task_class = spec["task_class"]
    task_data = case["task_data"]

    outdir = root / cid / arm
    outdir.mkdir(parents=True, exist_ok=True)
    work = outdir / "work"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True, exist_ok=True)
    (work / "task.json").write_text(json.dumps(task_data, ensure_ascii=False, indent=2), encoding="utf-8")

    # 构造提示前调用在线路由（D0 / D1）
    route_trace: Optional[Dict[str, Any]] = None
    inject = ""
    if arm == "A":
        inject = ""
    elif arm == "C":
        inject = "\n\n" + spec["skill_text"]
    elif arm in ("D0", "D1"):
        assert mw is not None and mw_lock is not None
        ctx = extract_public_context(domain, task_data) if arm == "D1" else None
        with mw_lock:
            t0_r = time.perf_counter()
            r = mw.route(domain, task_class, context=ctx)
            route_ms = round((time.perf_counter() - t0_r) * 1000.0, 3)
            head_before = mw.audit()["chain_head"]
        route_trace = {
            "route_before_prompt": True,
            "arm": arm,
            "domain": domain,
            "task_class": task_class,
            "context_used": ctx,
            "route_elapsed_ms": route_ms,
            "chain_head_before": head_before,
            "decision": r["decision"],
            "matched": r["matched"],
            "reason": r.get("reason"),
            "candidate_retrieved": r.get("candidate_retrieved"),
            "candidate_item_id": r.get("candidate_item_id"),
            "precondition_status": r.get("precondition_status"),
            "missing_fields": r.get("missing_fields", []),
            "failed_predicates": r.get("failed_predicates", []),
            "item_id": r.get("item_id"),
            "conf_eff": r.get("conf_eff"),
        }
        if r["matched"] and r.get("skill_text"):
            inject = "\n\n【在线中间件命中经验】\n" + r["skill_text"]
        elif r.get("precondition_status") == "MISSING_CONTEXT":
            inject = (
                "\n\n【在线中间件前置条件门控提示】检测到关键输入字段缺失（"
                + ", ".join(r.get("missing_fields", []))
                + "），已回退 System 2，请勿套用快捷经验，按契约返回 NEED_INFO。"
            )
        elif r.get("precondition_status") == "FAILED":
            inject = (
                "\n\n【在线中间件前置条件门控提示】当前任务不满足快捷经验适用条件（"
                + ", ".join(r.get("failed_predicates", []))
                + "），已回退 System 2，请严格按通用规则求解。"
            )

    prompt = spec["base_instruction"] + inject
    (work / "request.txt").write_text(prompt, encoding="utf-8")

    cb = s5.resolve_codebuddy(None)
    env = s5.build_runtime_env(cb)
    tools, allowed, settings = s7._tool_args(domain)
    cmd = [
        cb,
        "-p",
        prompt,
        "--model",
        model,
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
        "WebFetch,WebSearch,Bash",
        "--permission-mode",
        "dontAsk",
        "--max-turns",
        str(max_turns),
        "--no-session-persistence",
    ]
    iso_dir = Path(tempfile.mkdtemp(prefix="s10_iso_", dir="/tmp")).resolve()
    sb_path = _write_s10_sandbox(iso_dir)
    started = time.time()
    rc = -1
    stdout = stderr = ""
    timed_out = False
    try:
        shutil.copytree(work, iso_dir, dirs_exist_ok=True)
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
            if (s7._rate_hit(stdout) or s7._rate_hit(stderr)) and attempt < 2:
                time.sleep((5, 15, 30)[attempt])
                continue
            break
        shutil.rmtree(work)
        shutil.copytree(iso_dir, work)
    finally:
        shutil.rmtree(iso_dir, ignore_errors=True)
        sb_path.unlink(missing_ok=True)

    elapsed = round(time.time() - started, 3)
    parsed = s5.parse_result(stdout)
    val_rc, val_detail = validate_answer(domain, task_data, work / "answer.json")
    tokens = int(s5.usage_total_tokens(parsed))
    steps = parsed.get("num_turns") if type(parsed.get("num_turns")) is int else 0

    # 在线空库冷启动习得 & 外部校验回写（D0 / D1）
    mw_action = None
    if arm in ("D0", "D1"):
        assert mw is not None and mw_lock is not None
        item_id = f"s10-{arm.lower()}-{domain}"
        with mw_lock:
            exists = item_id in mw.items
            if not exists and phase == "learn_pos" and val_rc == 0:
                res = mw.propose(
                    item_id=item_id,
                    domain=domain,
                    task_class=task_class,
                    skill_text=spec["skill_text"],
                    source_run_id=f"{round_id}-{cid}-{arm}",
                    verifier_rc=0,
                    precondition=spec["precondition"] if arm == "D1" else None,
                )
                mw_action = f"PROPOSED:{res['stage']}:{res['verified_passes']}"
            elif exists and mw.items[item_id]["stage"] == "PROBATION":
                res = mw.record_outcome(item_id, f"{round_id}-{cid}-{arm}", val_rc == 0)
                mw_action = res["action"]
            elif exists and route_trace and route_trace["matched"]:
                res = mw.record_outcome(item_id, f"{round_id}-{cid}-{arm}", val_rc == 0)
                mw_action = res["action"]

    # 判定是否发生负/缺参题错误套用
    is_neg_or_missing = phase in ("blind_neg", "blind_missing")
    misapplied = bool(is_neg_or_missing and val_rc != 0)

    rec = {
        "ts": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "round": round_id,
        "lock_sha256": _sha(S10_LOCK),
        "model": model,
        "case_id": cid,
        "domain": domain,
        "task_class": task_class,
        "phase": phase,
        "arm": arm,
        "codebuddy_rc": rc,
        "timed_out": timed_out,
        "validator_rc": val_rc,
        "validator_detail": val_detail,
        "misapplied_on_neg_or_missing": misapplied,
        "tokens": tokens,
        "steps": steps,
        "elapsed_sec": elapsed,
        "route_elapsed_ms": route_trace["route_elapsed_ms"] if route_trace else 0.0,
        "route_matched": route_trace["matched"] if route_trace else None,
        "route_decision": route_trace["decision"] if route_trace else None,
        "precondition_status": route_trace["precondition_status"] if route_trace else None,
        "mw_action": mw_action,
    }
    (outdir / "stdout.json").write_text(stdout, encoding="utf-8")
    (outdir / "stderr.log").write_text(stderr, encoding="utf-8")
    (outdir / "run_manifest.json").write_text(
        json.dumps({"record": rec, "route_trace": route_trace, "parsed": parsed}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    with ledger_lock:
        with (root / "ledger.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
    print(
        f"[S10] {cid}/{arm:2s} ({phase:13s}) rc={val_rc} tok={tokens:6d} sec={elapsed:5.1f} "
        f"pc={str(rec['precondition_status']):15s} act={mw_action}",
        flush=True,
    )
    return rec


def paired_bootstrap(rows: List[Dict[str, Any]], a1: str, a2: str, n_boot: int = 1000, seed: int = 42) -> Dict[str, Any]:
    by_case: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for r in rows:
        by_case.setdefault(r["case_id"], {})[r["arm"]] = r
    cases = sorted(by_case.keys())
    rng = random.Random(seed)
    n = len(cases)
    tcr_b, pass_b, tpp_b = [], [], []
    for _ in range(n_boot):
        s = [rng.choice(cases) for _ in range(n)]
        t1 = sum(by_case[c][a1]["tokens"] for c in s)
        t2 = sum(by_case[c][a2]["tokens"] for c in s)
        p1 = sum(1 for c in s if by_case[c][a1]["validator_rc"] == 0)
        p2 = sum(1 for c in s if by_case[c][a2]["validator_rc"] == 0)
        tcr_b.append((t2 - t1) / t2 * 100.0 if t2 else 0.0)
        pass_b.append((p1 - p2) / n * 100.0)
        if p1 > 0 and p2 > 0:
            tpp_b.append((t1 / p1) - (t2 / p2))

    def ci(arr: List[float]) -> List[float]:
        arr = sorted(arr)
        return [round(arr[int(0.025 * len(arr))], 2), round(arr[int(0.975 * len(arr))], 2)]

    t1_all = sum(by_case[c][a1]["tokens"] for c in cases)
    t2_all = sum(by_case[c][a2]["tokens"] for c in cases)
    p1_all = sum(1 for c in cases if by_case[c][a1]["validator_rc"] == 0)
    p2_all = sum(1 for c in cases if by_case[c][a2]["validator_rc"] == 0)
    return {
        "n_cases": n,
        "tcr_pct": round((t2_all - t1_all) / t2_all * 100.0, 2) if t2_all else 0.0,
        "tcr_ci95": ci(tcr_b),
        "tokens_diff": t1_all - t2_all,
        "pass_diff_pp": round((p1_all - p2_all) / n * 100.0, 2),
        "pass_ci95": ci(pass_b),
        "tokens_per_passed_diff": round((t1_all / p1_all) - (t2_all / p2_all), 1) if (p1_all and p2_all) else None,
        "tokens_per_passed_ci95": ci(tpp_b) if tpp_b else None,
    }


def summarize(root: Path, round_id: str, model: str, rows: List[Dict[str, Any]], mw_d0, mw_d1) -> Dict[str, Any]:
    arm_totals = {}
    for arm in ARMS:
        ar = [r for r in rows if r["arm"] == arm]
        blind = [r for r in ar if r["phase"].startswith("blind_")]
        neg_mis = [r for r in ar if r["phase"] in ("blind_neg", "blind_missing")]
        passed = sum(1 for r in ar if r["validator_rc"] == 0)
        blind_passed = sum(1 for r in blind if r["validator_rc"] == 0)
        mis_cnt = sum(1 for r in neg_mis if r["validator_rc"] != 0)
        tok = sum(r["tokens"] for r in ar)
        sec = round(sum(r["elapsed_sec"] for r in ar), 3)
        arm_totals[arm] = {
            "n": len(ar),
            "passed": passed,
            "pass_rate_pct": round(passed / len(ar) * 100.0, 2),
            "blind_n": len(blind),
            "blind_passed": blind_passed,
            "blind_pass_rate_pct": round(blind_passed / len(blind) * 100.0, 2),
            "neg_or_missing_n": len(neg_mis),
            "misapplications": mis_cnt,
            "tokens": tok,
            "tokens_per_passed_task": round(tok / passed, 1) if passed else None,
            "total_sec": sec,
            "avg_route_elapsed_ms": round(sum(r["route_elapsed_ms"] for r in ar) / len(ar), 3),
        }

    blind_rows = [r for r in rows if r["phase"].startswith("blind_")]
    report = {
        "schema": "a2a_vec.s10_coldstart_abcd_report/1",
        "round": round_id,
        "a2a_vec_version": A2A_VEC_VERSION,
        "lock_sha256": _sha(S10_LOCK),
        "model": model,
        "n_unique_cases": len(S10_CASES),
        "n_slots": len(rows),
        "arm_totals": arm_totals,
        "paired_diffs_all_24": {
            "D1_vs_D0": paired_bootstrap(rows, "D1", "D0"),
            "D1_vs_C": paired_bootstrap(rows, "D1", "C"),
            "D1_vs_A": paired_bootstrap(rows, "D1", "A"),
            "D0_vs_C": paired_bootstrap(rows, "D0", "C"),
        },
        "paired_diffs_blind_15": {
            "D1_vs_D0": paired_bootstrap(blind_rows, "D1", "D0"),
            "D1_vs_C": paired_bootstrap(blind_rows, "D1", "C"),
            "D1_vs_A": paired_bootstrap(blind_rows, "D1", "A"),
        },
        "d0_middleware_audit": mw_d0.audit(),
        "d1_middleware_audit": mw_d1.audit(),
    }
    (root / "s10_coldstart_abcd_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description="S10-0 True Online Cold-Start A/C/D0/D1 Harness")
    ap.add_argument("--model", default="deepseek-v3.2")
    ap.add_argument("--max-turns", type=int, default=10)
    ap.add_argument("--timeout", type=int, default=90)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--seal-lock", action="store_true")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--out-dir", type=Path, default=AGENT_SOP / "eval" / "runs" / "S10-v2-20261221-coldstart-deepseek-v3.2")
    args = ap.parse_args()

    if args.seal_lock:
        seal_lock(args.model, args.max_turns, args.timeout)
        return 0

    if args.smoke:
        if not S10_LOCK.exists():
            raise SystemExit("Missing S10_v2_RUN.lock")
        smoke_dir = Path(tempfile.mkdtemp(prefix="s10_smoke_", dir="/tmp"))
        try:
            rec = run_slot(smoke_dir, "SMOKE", args.model, S10_CASES[0], "A", args.max_turns, args.timeout, threading.Lock())
            assert rec["validator_rc"] == 0 and rec["tokens"] > 0, f"SMOKE FAILED: {rec}"
            print("SMOKE_OK:", rec["case_id"], "rc=0 tok=", rec["tokens"], "sec=", rec["elapsed_sec"])
        finally:
            shutil.rmtree(smoke_dir, ignore_errors=True)
        return 0

    if not args.execute:
        print("Pass --seal-lock to seal S10_RUN.lock, or --execute to run 96 slots.")
        return 0

    if not S10_LOCK.exists():
        raise SystemExit("Missing A2A-VEC/S10_RUN.lock; run --seal-lock first.")

    root = args.out_dir
    if root.exists() and (root / "ledger.jsonl").exists():
        raise SystemExit(f"Output dir already has ledger.jsonl; use a fresh dir: {root}")
    root.mkdir(parents=True, exist_ok=True)
    round_id = f"R-20261221-S10-coldstart-{args.model}"

    # 各自独立的空 SQLite 库
    mw_d0 = AutonomousExperienceMiddleware(root / "s10_d0_coldstart.sqlite", min_passes_for_core=3, pause_on_first_conflict=True)
    mw_d1 = AutonomousExperienceMiddleware(root / "s10_d1_coldstart.sqlite", min_passes_for_core=3, pause_on_first_conflict=True)
    assert len(mw_d0.items) == 0 and len(mw_d1.items) == 0

    ledger_lock = threading.Lock()
    d0_lock = threading.Lock()
    d1_lock = threading.Lock()
    all_rows: List[Dict[str, Any]] = []
    rows_lock = threading.Lock()

    def _run_and_collect(case, arm, mw=None, mlock=None):
        rec = run_slot(root, round_id, args.model, case, arm, args.max_turns, args.timeout, ledger_lock, mw=mw, mw_lock=mlock)
        with rows_lock:
            all_rows.append(rec)

    # 1) A & C 臂无状态，可安全并发
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = [ex.submit(_run_and_collect, c, arm) for c in S10_CASES for arm in ("A", "C")]
        for f in futs:
            f.result()

    # 2) D0 & D1 臂：不同域之间独立并行，但【同域内 8 题严格按 1..8 序贯执行】
    def _run_domain_seq(arm: str, domain: str, mw, mlock):
        dcases = [c for c in S10_CASES if c["domain"] == domain]
        for c in dcases:
            _run_and_collect(c, arm, mw=mw, mlock=mlock)

    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = []
        for d in DOMAINS:
            futs.append(ex.submit(_run_domain_seq, "D0", d, mw_d0, d0_lock))
            futs.append(ex.submit(_run_domain_seq, "D1", d, mw_d1, d1_lock))
        for f in futs:
            f.result()

    report = summarize(root, round_id, args.model, all_rows, mw_d0, mw_d1)
    print(json.dumps(report["arm_totals"], ensure_ascii=False, indent=2))
    print(json.dumps(report["paired_diffs_blind_15"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
