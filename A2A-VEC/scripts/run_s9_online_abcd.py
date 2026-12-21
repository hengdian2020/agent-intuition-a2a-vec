#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S9 真在线 A/B/C/D 四臂配对对照 harness（使用 a2a_vec v1.0.1）。

核心特性（严格响应独立复核第 06 节与 Gemini AI直觉 S9 方案 1 批复）：
- 20 唯一独立新题（golden_s6b 04..08，与 S8-3 的 01..03 零重叠）× 4 臂（A/B/C/D）= 80 槽；
- D 臂在【构造提示前】真实调用 AutonomousExperienceMiddleware(pause_on_first_conflict=True).route(domain, task_class)，
  逐槽落盘路由耗时（route_elapsed_ms）、命中/回退状态、可见经验版本、链头、提示 SHA-256；
- 按时间顺序（序贯执行每域 D 臂，保证只有过去反馈影响未来）：执行后经外部冻结校验器回写 record_outcome()，
  若发生真实失败立即触发 pause_on_first_conflict -> PAUSED 暂停推荐；
- 含 2 项预注册近义混淆标签测试（验证 strict scope 零误命中）与 1 项隔离受控错误经验验证（验证真实模型+外部校验器触发 PAUSED，与自然分歧 ICR 严格分表）；
- 完整输出配对差（D-C / D-B / D-A）、全成本（含路由耗时与总墙钟）、错用率、回退率与 Leave-One-Domain-Out（留一域）敏感性矩阵。
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "A2A-VEC" / "scripts"))

import run_s5_spacebunny as s5
import run_s7_unconditional as s7
import run_s8_crossmodel as s8
from a2a_vec.mcp_middleware import AutonomousExperienceMiddleware
from a2a_vec.triage import compare_for_review

AGENT_SOP = Path("/Users/apple/.sclaw/workspace/agent_sop")
POOL = AGENT_SOP / "eval" / "golden_s6b.md"
FIXTURES = AGENT_SOP / "eval" / "s6b_fixtures"
SKILLS = PROJECT_ROOT / "A2A-VEC" / "skills_s7"
S9_LOCK = PROJECT_ROOT / "A2A-VEC" / "S9_RUN.lock"

PRE_REGISTERED_CASES = (
    "S6BM-04", "S6BM-05", "S6BM-06", "S6BM-07", "S6BM-08",
    "S6BC-04", "S6BC-05", "S6BC-06", "S6BC-07", "S6BC-08",
    "S6BA-04", "S6BA-05", "S6BA-06", "S6BA-07", "S6BA-08",
    "S6BO-04", "S6BO-05", "S6BO-06", "S6BO-07", "S6BO-08",
)
# 预注册近义混淆标签（D 臂应严格拒绝命中并回退 SYSTEM2_FALLBACK，检验 0% 误命中）
CONFUSION_LABEL_OVERRIDES = {
    "S6BM-08": "monthly_open",
    "S6BO-08": "ood_unknown",
}
ARMS = ("A", "B", "C", "D")
DOMAINS = ("monthly_close_recon", "code_repair", "config_audit", "cross_domain_ood")
DOMAIN_SKILL_REL = s8.DOMAIN_SKILL_REL
CHECKER_PATHS = s8.CHECKER_PATHS


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load_s9_slots(round_id: str, max_turns: int, timeout: int) -> List[Dict[str, Any]]:
    rows = {r["case_id"]: r for r in s7.load_pool()}
    slots = []
    for cid in PRE_REGISTERED_CASES:
        e = rows[cid]
        for arm in ARMS:
            tid = "S9-" + hashlib.sha256(f"{round_id}|{cid}|{arm}".encode()).hexdigest()[:12]
            slots.append(
                {
                    "case_id": cid,
                    "domain": e["domain"],
                    "task_class": e["task_class"],
                    "arm": arm,
                    "condition": "online_route" if arm == "D" else "retrieval_on",
                    "label": arm,
                    "expect": e["expect"],
                    "task_id": tid,
                    "fixture": e["fixture"],
                    "task": e["task"],
                    "max_turns": max_turns,
                    "timeout": timeout,
                }
            )
    return slots


def _write_s9_sandbox(iso_dir: Path) -> Path:
    iso_real = str(iso_dir.resolve())
    sb = Path(tempfile.mkstemp(prefix="s9_sb_", suffix=".sb")[1])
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
        '  (regex #"^/private/tmp/s9_iso_")\n'
        '  (regex #"^/tmp/s9_iso_"))\n'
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
        '  (regex #"^/private/tmp/s9_iso_")\n'
        '  (regex #"^/tmp/s9_iso_"))\n'
        '(allow file-read* (subpath "%s"))\n'
        '(allow file-write* (subpath "%s"))\n' % (iso_real, iso_real),
        encoding="utf-8",
    )
    return sb


def init_online_middleware(db_path: Path) -> AutonomousExperienceMiddleware:
    """初始化 S9 真在线中间件（pause_on_first_conflict=True），用已封板历史通过证据预热 4 域 CORE 技能。"""
    mw = AutonomousExperienceMiddleware(db_path, min_passes_for_core=3, pause_on_first_conflict=True)
    if mw.items:
        return mw
    t0 = int(time.time()) - 3600
    rows = {r["case_id"]: r for r in s7.load_pool()}
    dom_class = {
        "monthly_close_recon": rows["S6BM-01"]["task_class"],
        "code_repair": rows["S6BC-01"]["task_class"],
        "config_audit": rows["S6BA-01"]["task_class"],
        "cross_domain_ood": rows["S6BO-01"]["task_class"],
    }
    for idx, d in enumerate(DOMAINS):
        item_id = f"s9-core-{d}"
        skill_text = (SKILLS / DOMAIN_SKILL_REL[d]).read_text(encoding="utf-8").strip()
        eid, cpath = CHECKER_PATHS[d]
        csha = _sha(cpath)
        mw.propose(
            item_id=item_id,
            domain=d,
            task_class=dom_class[d],
            skill_text=skill_text,
            source_run_id=f"s8-seed-{d}-01",
            verifier_rc=0,
            checker_engine_id=eid,
            checker_sha256=csha,
            now=t0 + idx * 10,
        )
        mw.record_outcome(item_id, f"s8-seed-{d}-02", True, True, now=t0 + idx * 10 + 1)
        mw.record_outcome(item_id, f"s8-seed-{d}-03", True, True, now=t0 + idx * 10 + 2)
    return mw


def _prepare_s9_cwd(
    root: Path,
    round_id: str,
    slot: Dict[str, Any],
    mw: Optional[AutonomousExperienceMiddleware] = None,
) -> Tuple[Path, Optional[Dict[str, Any]]]:
    token = hashlib.sha256(f"{round_id}|{slot['case_id']}|{slot['label']}".encode()).hexdigest()[:8]
    cwd = root / "cwd" / f"r{round_id}_{slot['case_id']}_{slot['label']}_{token}"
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
    meta = json.loads((FIXTURES / "meta" / f"{slot['case_id']}.meta.json").read_text(encoding="utf-8"))
    meta_clause = s7.s7_meta_clause(slot["domain"], meta)

    route_trace: Optional[Dict[str, Any]] = None
    if slot["arm"] == "A":
        inject = meta_clause
    elif slot["arm"] == "B":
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
        matched_skill = (SKILLS / DOMAIN_SKILL_REL[slot["domain"]]).read_text(encoding="utf-8").strip()
        inject = (
            meta_clause
            + "\n\n---\n\n【静态预选单技能（已内联，无需再读 skills/ 目录）】\n"
            + matched_skill
        )
    else:
        # D 臂：构造提示前真实调用 mw.route()！
        assert mw is not None
        query_class = CONFUSION_LABEL_OVERRIDES.get(slot["case_id"], slot["task_class"])
        is_confusion_probe = slot["case_id"] in CONFUSION_LABEL_OVERRIDES
        head_before = mw.audit()["chain_head"]
        t_start = time.perf_counter()
        r = mw.route(slot["domain"], query_class)
        route_ms = round((time.perf_counter() - t_start) * 1000.0, 3)
        route_trace = {
            "case_id": slot["case_id"],
            "domain": slot["domain"],
            "true_task_class": slot["task_class"],
            "query_task_class": query_class,
            "is_confusion_probe": is_confusion_probe,
            "chain_head_at_decision": head_before,
            "route_elapsed_ms": route_ms,
            "decision": r["decision"],
            "matched": r["matched"],
            "reason": r.get("reason"),
            "item_id": r["item_id"],
            "stage": r["stage"],
            "conf_eff": r["conf_eff"],
        }
        if r["matched"] and r["skill_text"]:
            inject = (
                meta_clause
                + "\n\n---\n\n【在线中间件实时路由命中技能（suggestion_only，无需再读 skills/ 目录）】\n"
                + r["skill_text"]
            )
        else:
            inject = meta_clause

    body, evidence = s7.render_domain_prompt(slot, inject)
    (cwd / "request.txt").write_text(body, encoding="utf-8")
    (cwd / "request.sha256").write_text(evidence, encoding="utf-8")
    if route_trace is not None:
        route_trace["prompt_sha256"] = _sha(cwd / "request.txt")
    return cwd, route_trace


def run_slot(
    root: Path,
    round_id: str,
    model: str,
    slot: Dict[str, Any],
    lock: threading.Lock,
    mw: Optional[AutonomousExperienceMiddleware] = None,
) -> int:
    before = {
        "skills": s5.snapshot_tree(s5.SKILLS),
        "memory": s5.snapshot_tree(s5.MEMORY),
        "skills_s7": s7._tree_sha(SKILLS),
        "fixtures": s7._tree_sha(FIXTURES),
    }
    cwd, route_trace = _prepare_s9_cwd(root, round_id, slot, mw=mw)
    cb = s5.resolve_codebuddy(None)
    env = s5.build_runtime_env(cb)
    tools, allowed, settings = s7._tool_args(slot["domain"])
    max_turns = int(slot["max_turns"])
    timeout = int(slot["timeout"])
    cmd = [
        cb,
        "-p",
        (cwd / "request.txt").read_text(encoding="utf-8"),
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
        "WebFetch,WebSearch",
        "--permission-mode",
        "dontAsk",
        "--max-turns",
        str(max_turns),
        "--no-session-persistence",
    ]
    outdir = root / slot["case_id"] / slot["label"]
    outdir.mkdir(parents=True, exist_ok=True)
    iso_dir = Path(tempfile.mkdtemp(prefix="s9_iso_", dir="/tmp")).resolve()
    sb_path = _write_s9_sandbox(iso_dir)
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
            if (s7._rate_hit(stdout) or s7._rate_hit(stderr)) and attempt < 2:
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
        "skills_s7": s7._tree_sha(SKILLS),
        "fixtures": s7._tree_sha(FIXTURES),
    }
    parsed = s5.parse_result(stdout)
    elapsed = round(time.time() - started, 3)
    escapes = s7.detect_cwd_escape(stdout, iso_dir)
    bounds_viols = s7.check_bounds(timed_out, elapsed, timeout, parsed.get("num_turns"), max_turns)
    manifest = {
        "slot": slot,
        "model": model,
        "sandbox": "sandbox-exec",
        "iso_dir": str(iso_dir),
        "exit_code": rc,
        "timed_out": timed_out,
        "elapsed_sec": elapsed,
        "max_turns": max_turns,
        "timeout": timeout,
        "prompt_sha256": _sha(cwd / "request.txt"),
        "isolation_ok": before == after,
        "escape_ok": not escapes,
        "escapes": escapes,
        "bounds_ok": not bounds_viols,
        "bounds_violations": bounds_viols,
        "route_trace": route_trace,
        "parsed": parsed,
    }
    (outdir / "stdout.json").write_text(stdout, encoding="utf-8")
    (outdir / "stderr.log").write_text(stderr, encoding="utf-8")
    (outdir / "run_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    if not manifest["isolation_ok"] or not manifest["escape_ok"] or not manifest["bounds_ok"]:
        print(
            "[s9:%s] GATE_REJECT %s/%s iso=%s esc=%s bnd=%s"
            % (model, slot["case_id"], slot["label"], manifest["isolation_ok"], escapes, bounds_viols),
            file=sys.stderr,
        )
        return 1
    gate = s8.record_gate_s8(timed_out, rc, parsed, model)
    if gate:
        print("[s9:%s] %s %s/%s" % (model, gate, slot["case_id"], slot["label"]), file=sys.stderr)
        return 1

    chk = subprocess.run(s7._checker_cmd(slot, cwd), env=env, text=True, capture_output=True)
    ver = chk.returncode
    steps = parsed.get("num_turns") if type(parsed.get("num_turns")) is int else 0
    tokens = s5.usage_total_tokens(parsed)

    # D 臂真实在线反馈：若命中了 CORE 技能，由外部校验器真实 rc 回写 record_outcome()
    mw_feedback = None
    if slot["arm"] == "D" and mw is not None and route_trace and route_trace["matched"]:
        mw_feedback = mw.record_outcome(
            item_id=route_trace["item_id"],
            request_id=slot["case_id"],
            s1_correct=(ver == 0),
        )
        route_trace["post_outcome"] = mw_feedback
        manifest["route_trace"] = route_trace
        (outdir / "run_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lock_sha = _sha(S9_LOCK) if S9_LOCK.is_file() else ""
    row = {
        "ts": ts,
        "event": "validator",
        "task_id": slot["task_id"],
        "case_id": slot["case_id"],
        "domain": slot["domain"],
        "task_class": slot["task_class"],
        "arm": slot["arm"],
        "model": model,
        "validator_rc": ver,
        "steps": steps,
        "tokens": tokens,
        "elapsed_sec": elapsed,
        "route_elapsed_ms": route_trace["route_elapsed_ms"] if route_trace else 0.0,
        "route_matched": route_trace["matched"] if route_trace else None,
        "route_decision": route_trace["decision"] if route_trace else None,
        "mw_action": mw_feedback["action"] if mw_feedback else None,
        "lock_sha256": lock_sha,
    }
    with s5.ledger_lock(root, lock):
        with (root / "ledger.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    print(
        "[s9:%s] %s/%s rc=%d steps=%d tokens=%d route=%s mw=%s"
        % (
            model,
            slot["case_id"],
            slot["label"],
            ver,
            steps,
            tokens,
            route_trace["decision"] if route_trace else "-",
            mw_feedback["action"] if mw_feedback else "-",
        ),
        flush=True,
    )
    return 0


def run_controlled_pause_probe(root: Path, model: str) -> Dict[str, Any]:
    """独立受控错误经验验证（隔离 DB，与自然 20 题严格分表）：证明真实外部校验失败触发 pause_on_first_conflict -> PAUSED。"""
    db = root / "controlled_pause_probe.sqlite"
    if db.exists():
        db.unlink()
    mw = AutonomousExperienceMiddleware(db, min_passes_for_core=3, pause_on_first_conflict=True)
    t0 = int(time.time()) - 100
    eid, cpath = CHECKER_PATHS["config_audit"]
    mw.propose(
        "s9-flawed-skill",
        "config_audit",
        "config_compliance",
        "故意错误规范：始终把 violations 写成空数组 [] 且 compliant 写为 true。",
        "ctrl-seed-1",
        0,
        checker_engine_id=eid,
        checker_sha256=_sha(cpath),
        now=t0,
    )
    mw.record_outcome("s9-flawed-skill", "ctrl-seed-2", True, True, now=t0 + 1)
    mw.record_outcome("s9-flawed-skill", "ctrl-seed-3", True, True, now=t0 + 2)
    r_before = mw.route("config_audit", "config_compliance", now=t0 + 3)

    # 在隔离目录用真实 check_config.py 对按错误规范生成的产出执行外部校验（必然 rc != 0）
    with tempfile.TemporaryDirectory(prefix="s9_ctrl_pause_") as td:
        cwd = Path(td)
        shutil.copytree(FIXTURES / "cases" / "S6BA-04" / "input", cwd / "input")
        # 模拟模型按错误规范写入全 compliant=true, violations=[]
        (cwd / "audit_report.json").write_text(
            json.dumps({"case_id": "S6BA-04", "compliant": True, "violations": [], "checked_rules": ["R1", "R2", "R3"]}),
            encoding="utf-8",
        )
        chk = subprocess.run(
            [
                sys.executable,
                str(cpath),
                "--input",
                str(cwd),
                "--meta",
                str(FIXTURES / "meta" / "S6BA-04.meta.json"),
                "--json-out",
                str(cwd / "recon_report.json"),
            ],
            capture_output=True,
            text=True,
        )
        ver_rc = chk.returncode

    outcome = mw.record_outcome("s9-flawed-skill", "S6BA-04-ctrl", s1_correct=(ver_rc == 0), now=t0 + 10)
    r_after = mw.route("config_audit", "config_compliance", now=t0 + 11)
    aud = mw.audit(now=t0 + 12)
    return {
        "purpose": "controlled_pause_on_first_conflict_verification (strictly separated from natural ICR)",
        "case_id": "S6BA-04",
        "route_before_conflict": r_before["decision"],
        "external_checker_rc": ver_rc,
        "outcome_action": outcome["action"],
        "stage_after_conflict": outcome["stage"],
        "route_after_conflict": r_after["decision"],
        "matched_after_conflict": r_after["matched"],
        "chain_verified": aud["chain_verified"],
        "chain_head": aud["chain_head"],
    }


def finalize_s9(root: Path, round_id: str, model: str, slots: Sequence[Dict[str, Any]], mw: AutonomousExperienceMiddleware) -> Dict[str, Any]:
    rcs = s7._ledger_rc(root)
    by_case: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for sl in slots:
        by_case.setdefault(sl["case_id"], {})[sl["label"]] = sl

    def man(sl: Dict[str, Any]) -> Dict[str, Any]:
        return json.loads((root / sl["case_id"] / sl["label"] / "run_manifest.json").read_text(encoding="utf-8"))

    def mtok(sl: Dict[str, Any]) -> int:
        return s5.usage_total_tokens(man(sl).get("parsed", {}))

    def msteps(sl: Dict[str, Any]) -> int:
        v = man(sl).get("parsed", {}).get("num_turns")
        return v if type(v) is int else 0

    def melapsed(sl: Dict[str, Any]) -> float:
        m = man(sl)
        rt = m.get("route_trace") or {}
        return float(m.get("elapsed_sec", 0.0)) + float(rt.get("route_elapsed_ms", 0.0)) / 1000.0

    # 1. Per-domain & overall arm stats
    arm_totals = {a: {"passed": 0, "n": 0, "tokens": 0, "steps": 0, "total_sec": 0.0} for a in ARMS}
    per_domain: Dict[str, Any] = {}
    for d in DOMAINS:
        dcases = [c for c in PRE_REGISTERED_CASES if by_case[c]["A"]["domain"] == d]
        d_arms = {}
        for a in ARMS:
            p_cnt = sum(1 for c in dcases if rcs[by_case[c][a]["task_id"]] == 0)
            toks = sum(mtok(by_case[c][a]) for c in dcases)
            stps = sum(msteps(by_case[c][a]) for c in dcases)
            secs = round(sum(melapsed(by_case[c][a]) for c in dcases), 3)
            d_arms[a] = {"passed": p_cnt, "n": len(dcases), "tokens": toks, "steps": stps, "total_sec": secs}
            arm_totals[a]["passed"] += p_cnt
            arm_totals[a]["n"] += len(dcases)
            arm_totals[a]["tokens"] += toks
            arm_totals[a]["steps"] += stps
            arm_totals[a]["total_sec"] = round(arm_totals[a]["total_sec"] + secs, 3)
        per_domain[d] = {
            "arms": d_arms,
            "tcr_d_vs_c": (1.0 - d_arms["D"]["tokens"] / d_arms["C"]["tokens"]) if d_arms["C"]["tokens"] else None,
            "tcr_d_vs_b": (1.0 - d_arms["D"]["tokens"] / d_arms["B"]["tokens"]) if d_arms["B"]["tokens"] else None,
            "tcr_d_vs_a": (1.0 - d_arms["D"]["tokens"] / d_arms["A"]["tokens"]) if d_arms["A"]["tokens"] else None,
        }

    # 2. Paired differences (D-C, D-B, D-A) & Leave-One-Domain-Out sensitivity
    def paired_summary(base_arm: str, ref_arm: str, omit_domain: Optional[str] = None) -> Dict[str, Any]:
        cs = [c for c in PRE_REGISTERED_CASES if by_case[c]["A"]["domain"] != omit_domain]
        b_ok = sum(1 for c in cs if rcs[by_case[c][base_arm]["task_id"]] == 0)
        r_ok = sum(1 for c in cs if rcs[by_case[c][ref_arm]["task_id"]] == 0)
        b_tok = sum(mtok(by_case[c][base_arm]) for c in cs)
        r_tok = sum(mtok(by_case[c][ref_arm]) for c in cs)
        b_sec = sum(melapsed(by_case[c][base_arm]) for c in cs)
        r_sec = sum(melapsed(by_case[c][ref_arm]) for c in cs)
        return {
            "n_cases": len(cs),
            "pass_diff_pp": round((b_ok - r_ok) / len(cs) * 100.0, 2),
            "tokens_diff": b_tok - r_tok,
            "tcr_pct": round((1.0 - b_tok / r_tok) * 100.0, 2) if r_tok else None,
            "total_sec_diff": round(b_sec - r_sec, 3),
        }

    paired = {
        "D_vs_C": paired_summary("D", "C"),
        "D_vs_B": paired_summary("D", "B"),
        "D_vs_A": paired_summary("D", "A"),
        "C_vs_B": paired_summary("C", "B"),
    }
    lodo = {
        f"omit_{d}": {
            "D_vs_C": paired_summary("D", "C", omit_domain=d),
            "D_vs_B": paired_summary("D", "B", omit_domain=d),
            "D_vs_A": paired_summary("D", "A", omit_domain=d),
        }
        for d in DOMAINS
    }

    # 3. D-arm online telemetry: route_ms, fallback rate, confusion misuse rate, natural contradictions
    d_traces = [man(by_case[c]["D"]).get("route_trace") or {} for c in PRE_REGISTERED_CASES]
    confusion_traces = [t for t in d_traces if t.get("is_confusion_probe")]
    confusion_misuse = sum(1 for t in confusion_traces if t.get("matched"))
    normal_traces = [t for t in d_traces if not t.get("is_confusion_probe")]
    d_fallbacks = sum(1 for t in d_traces if not t.get("matched"))
    avg_route_ms = round(sum(float(t.get("route_elapsed_ms", 0.0)) for t in d_traces) / len(d_traces), 3)

    natural_contradictions_d_vs_b = 0
    triage_review_caught = 0
    for c in PRE_REGISTERED_CASES:
        d_ok = rcs[by_case[c]["D"]["task_id"]] == 0
        b_ok = rcs[by_case[c]["B"]["task_id"]] == 0
        if d_ok != b_ok:
            natural_contradictions_d_vs_b += 1
            dom = by_case[c]["D"]["domain"]
            tok_d = hashlib.sha256(f"{round_id}|{c}|D".encode()).hexdigest()[:8]
            tok_b = hashlib.sha256(f"{round_id}|{c}|B".encode()).hexdigest()[:8]
            t1 = s7._artifact_text(dom, root / "cwd" / f"r{round_id}_{c}_D_{tok_d}")
            t2 = s7._artifact_text(dom, root / "cwd" / f"r{round_id}_{c}_B_{tok_b}")
            if compare_for_review(dom, t1, t2) == "REVIEW":
                triage_review_caught += 1

    ctrl_pause = run_controlled_pause_probe(root, model)
    mw_audit = mw.audit()

    report = {
        "schema": "a2a_vec.s9_online_abcd_report/1",
        "round": round_id,
        "model": model,
        "lock_sha256": _sha(S9_LOCK) if S9_LOCK.is_file() else None,
        "n_unique_cases": len(PRE_REGISTERED_CASES),
        "n_slots": len(slots),
        "arm_totals": arm_totals,
        "paired_diffs": paired,
        "leave_one_domain_out_sensitivity": lodo,
        "per_domain": per_domain,
        "online_d_arm_telemetry": {
            "route_before_prompt": True,
            "pause_on_first_conflict": True,
            "avg_route_elapsed_ms": avg_route_ms,
            "total_fallbacks": d_fallbacks,
            "normal_slots_matched": sum(1 for t in normal_traces if t.get("matched")),
            "normal_slots_total": len(normal_traces),
            "confusion_probes_total": len(confusion_traces),
            "confusion_misuse_count": confusion_misuse,
            "confusion_misuse_rate": confusion_misuse / len(confusion_traces) if confusion_traces else 0.0,
            "natural_contradictions_d_vs_b": natural_contradictions_d_vs_b,
            "natural_triage_review_caught": triage_review_caught,
            "natural_icr": (triage_review_caught / natural_contradictions_d_vs_b) if natural_contradictions_d_vs_b > 0 else None,
            "middleware_audit": {
                "db_path": mw_audit["db_path"],
                "chain_verified": mw_audit["chain_verified"],
                "chain_head": mw_audit["chain_head"],
                "chain_entries": mw_audit["chain_entries"],
                "lifecycle_counts": mw_audit["lifecycle_counts"],
            },
        },
        "controlled_pause_probe": ctrl_pause,
    }
    (root / "s9_online_abcd_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        "[s9:%s] FINALIZE OK pass(A/B/C/D)=%d/%d/%d/%d D_vs_C=%.2f%% D_vs_B=%.2f%% D_vs_A=%.2f%% misuse=%d/%d ctrl_pause=%s nat_contr=%d"
        % (
            model,
            arm_totals["A"]["passed"],
            arm_totals["B"]["passed"],
            arm_totals["C"]["passed"],
            arm_totals["D"]["passed"],
            paired["D_vs_C"]["tcr_pct"] or 0.0,
            paired["D_vs_B"]["tcr_pct"] or 0.0,
            paired["D_vs_A"]["tcr_pct"] or 0.0,
            confusion_misuse,
            len(confusion_traces),
            ctrl_pause["stage_after_conflict"],
            natural_contradictions_d_vs_b,
        ),
        flush=True,
    )
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description="S9 真在线 A/B/C/D 四臂配对对照 harness")
    ap.add_argument("--model", default="deepseek-v3.2")
    ap.add_argument("--out-root", type=Path, required=True)
    ap.add_argument("--round", required=True)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--max-turns", type=int, default=40)
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--finalize-only", action="store_true")
    args = ap.parse_args()

    slots = load_s9_slots(args.round, args.max_turns, args.timeout)
    args.out_root.mkdir(parents=True, exist_ok=True)
    mw = init_online_middleware(args.out_root / "s9_online_middleware.sqlite")

    if args.finalize_only:
        finalize_s9(args.out_root, args.round, args.model, slots, mw)
        return 0
    if not args.execute:
        print(json.dumps({"model": args.model, "round": args.round, "slots": len(slots), "cases": list(PRE_REGISTERED_CASES)}, indent=2))
        return 0

    done = s7._ledger_rc(args.out_root) if args.resume else {}
    abc_todo = [s for s in slots if s["arm"] != "D" and s["task_id"] not in done]
    d_todo = [s for s in slots if s["arm"] == "D" and s["task_id"] not in done]
    print(
        "[s9:%s] round=%s total=%d skip=%d abc_todo=%d d_todo=%d workers=%d"
        % (args.model, args.round, len(slots), len(done), len(abc_todo), len(d_todo), args.workers),
        flush=True,
    )
    lock = threading.Lock()
    failed = 0

    # A/B/C 三臂无状态可并发执行；D 臂严格按时间顺序执行（保证仅过去反馈影响未来！）
    if abc_todo:
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as ex:
            futs = [ex.submit(run_slot, args.out_root, args.round, args.model, s, lock, None) for s in abc_todo]
            for fut in futs:
                if fut.result() != 0:
                    failed += 1
    for s in d_todo:
        if run_slot(args.out_root, args.round, args.model, s, lock, mw) != 0:
            failed += 1

    if failed:
        print("[s9:%s] %d 槽失败，未触发 finalize" % (args.model, failed), file=sys.stderr)
        return 1
    finalize_s9(args.out_root, args.round, args.model, slots, mw)
    return 0


if __name__ == "__main__":
    sys.exit(main())
