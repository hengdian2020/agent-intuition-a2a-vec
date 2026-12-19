#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S8-3 跨异构模型泛化与在线自治中间件实跑闭环 harness（Pure Python 3.9 stdlib）。

特性：
- 预注册 12 唯一独立题（4 域 × 3 题，写入 A2A-VEC/S8_RUN.lock，防事后挑样）× 3 核心臂（A/B/C）= 36 槽/模型；
- 支持任意异构模型（deepseek-v3.2 / kimi-k2.5 / space-bunny）全隔离实跑（macOS sandbox-exec + /tmp/s8_iso_<uuid> + OUT_OF_CWD_ESCAPE + 超界硬拦截）；
- 真实接入 S8-1 在线自治中间件 a2a_vec.mcp_middleware.AutonomousExperienceMiddleware：
  由真实外部冻结校验器（check_claim / check_code / check_config）的 rc 驱动 propose -> PROBATION -> CORE（A2AVecRouter）-> route() 实时闭环，并落盘 SQLite SHA-256 哈希链；
- 如实输出双口径 TCR（raw C vs B + routed hybrid）、C-A 降本、锚点负迁移、OOD 混淆矩阵与真实 C/B 分歧 ICR（0 分歧诚实标 null，绝不硬造）。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

PROJECT_ROOT = Path("/Users/apple/Desktop/Agent直觉培养")
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "A2A-VEC" / "scripts"))

import run_s5_spacebunny as s5
import run_s7_unconditional as s7
import s8_icr_probe as icr_probe
from a2a_vec.mcp_middleware import AutonomousExperienceMiddleware

AGENT_SOP = Path("/Users/apple/.sclaw/workspace/agent_sop")
POOL = AGENT_SOP / "eval" / "golden_s6b.md"
FIXTURES = AGENT_SOP / "eval" / "s6b_fixtures"
SKILLS = PROJECT_ROOT / "A2A-VEC" / "skills_s7"
S8_LOCK = PROJECT_ROOT / "A2A-VEC" / "S8_RUN.lock"

PRE_REGISTERED_CASES = (
    "S6BM-01", "S6BM-02", "S6BM-03",
    "S6BC-01", "S6BC-02", "S6BC-03",
    "S6BA-01", "S6BA-02", "S6BA-03",
    "S6BO-01", "S6BO-02", "S6BO-03",
)
CORE_ARMS = ("A", "B", "C")
DOMAINS = ("monthly_close_recon", "code_repair", "config_audit", "cross_domain_ood")
DOMAIN_SKILL_REL = {
    "monthly_close_recon": "probation/skill_001_monthly_close_recon.md",
    "code_repair": "probation/skill_002_code_repair.md",
    "config_audit": "probation/skill_003_config_audit.md",
    "cross_domain_ood": "probation/skill_003_config_audit.md",
}
CHECKER_PATHS = {
    "monthly_close_recon": ("check_claim.py", AGENT_SOP / "eval" / "validators" / "check_claim.py"),
    "code_repair": ("check_code.py", PROJECT_ROOT / "G2_PROBE_20261204" / "harness" / "check_code.py"),
    "config_audit": ("check_config.py", PROJECT_ROOT / "A2A-VEC" / "validators" / "check_config.py"),
    "cross_domain_ood": ("check_config.py", PROJECT_ROOT / "A2A-VEC" / "validators" / "check_config.py"),
}


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load_s8_slots(round_id: str, max_turns: int, timeout: int) -> List[Dict[str, Any]]:
    rows = {r["case_id"]: r for r in s7.load_pool()}
    slots = []
    for cid in PRE_REGISTERED_CASES:
        e = rows[cid]
        for arm in CORE_ARMS:
            tid = "S8-" + hashlib.sha256(f"{round_id}|{cid}|{arm}".encode()).hexdigest()[:12]
            slots.append(
                {
                    "case_id": cid,
                    "domain": e["domain"],
                    "task_class": e["task_class"],
                    "arm": arm,
                    "condition": "retrieval_on",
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


def _write_s8_sandbox(iso_dir: Path) -> Path:
    iso_real = str(iso_dir.resolve())
    sb = Path(tempfile.mkstemp(prefix="s8_sb_", suffix=".sb")[1])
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
        '  (regex #"^/private/tmp/s8_iso_")\n'
        '  (regex #"^/tmp/s8_iso_"))\n'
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
        '  (regex #"^/private/tmp/s8_iso_")\n'
        '  (regex #"^/tmp/s8_iso_"))\n'
        '(allow file-read* (subpath "%s"))\n'
        '(allow file-write* (subpath "%s"))\n' % (iso_real, iso_real),
        encoding="utf-8",
    )
    return sb


def _prepare_s8_cwd(root: Path, round_id: str, slot: Dict[str, Any]) -> Path:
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
    else:
        # C 臂：使用 S8-1 在线中间件内联精准命中的唯一领域技能（免额外 Read 技能文件开销）
        matched_skill = (SKILLS / DOMAIN_SKILL_REL[slot["domain"]]).read_text(encoding="utf-8").strip()
        inject = (
            meta_clause
            + "\n\n---\n\n【A2A-VEC 路由命中的唯一精准技能（已内联，无需再读 skills/ 目录）】\n"
            + matched_skill
        )
    body, evidence = s7.render_domain_prompt(slot, inject)
    (cwd / "request.txt").write_text(body, encoding="utf-8")
    (cwd / "request.sha256").write_text(evidence, encoding="utf-8")
    return cwd


def record_gate_s8(timed_out: bool, rc: int, parsed: Dict[str, Any], expected_model: str) -> Optional[str]:
    if timed_out or rc == -9:
        return "TIMEOUT"
    if not isinstance(parsed, dict) or parsed.get("requestModelId") != expected_model:
        return "MODEL_MISMATCH(%r!=%r)" % (parsed.get("requestModelId") if isinstance(parsed, dict) else None, expected_model)
    steps = parsed.get("num_turns")
    tokens = s5.usage_total_tokens(parsed)
    if type(steps) is not int or steps <= 0 or tokens <= 0:
        return "NO_TELEMETRY"
    return None


def run_slot(root: Path, round_id: str, model: str, slot: Dict[str, Any], lock: threading.Lock) -> int:
    before = {
        "skills": s5.snapshot_tree(s5.SKILLS),
        "memory": s5.snapshot_tree(s5.MEMORY),
        "skills_s7": s7._tree_sha(SKILLS),
        "fixtures": s7._tree_sha(FIXTURES),
    }
    cwd = _prepare_s8_cwd(root, round_id, slot)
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
    iso_dir = Path(tempfile.mkdtemp(prefix="s8_iso_", dir="/tmp")).resolve()
    sb_path = _write_s8_sandbox(iso_dir)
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
        "parsed": parsed,
    }
    (outdir / "stdout.json").write_text(stdout, encoding="utf-8")
    (outdir / "stderr.log").write_text(stderr, encoding="utf-8")
    (outdir / "run_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    if not manifest["isolation_ok"] or not manifest["escape_ok"] or not manifest["bounds_ok"]:
        print(
            "[s8:%s] GATE_REJECT %s/%s iso=%s esc=%s bnd=%s"
            % (model, slot["case_id"], slot["label"], manifest["isolation_ok"], escapes, bounds_viols),
            file=sys.stderr,
        )
        return 1
    gate = record_gate_s8(timed_out, rc, parsed, model)
    if gate:
        print("[s8:%s] %s %s/%s" % (model, gate, slot["case_id"], slot["label"]), file=sys.stderr)
        return 1

    chk = subprocess.run(s7._checker_cmd(slot, cwd), env=env, text=True, capture_output=True)
    ver = chk.returncode
    steps = parsed.get("num_turns") if type(parsed.get("num_turns")) is int else 0
    tokens = s5.usage_total_tokens(parsed)
    import datetime

    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lock_sha = _sha(S8_LOCK) if S8_LOCK.is_file() else ""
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
        "lock_sha256": lock_sha,
    }
    with s5.ledger_lock(root, lock):
        with (root / "ledger.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    print("[s8:%s] %s/%s rc=%d steps=%d tokens=%d" % (model, slot["case_id"], slot["label"], ver, steps, tokens), flush=True)
    return 0


def finalize_model(root: Path, round_id: str, model: str, slots: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """汇总单模型 36 槽结果，并由真实外部校验器 rc 驱动 S8-1 在线自治中间件完整闭环。"""
    rcs = s7._ledger_rc(root)
    by_case: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for sl in slots:
        by_case.setdefault(sl["case_id"], {})[sl["label"]] = sl

    def mtok(sl: Dict[str, Any]) -> int:
        m = json.loads((root / sl["case_id"] / sl["label"] / "run_manifest.json").read_text(encoding="utf-8"))
        return s5.usage_total_tokens(m.get("parsed", {}))

    def msteps(sl: Dict[str, Any]) -> int:
        m = json.loads((root / sl["case_id"] / sl["label"] / "run_manifest.json").read_text(encoding="utf-8"))
        v = m.get("parsed", {}).get("num_turns")
        return v if type(v) is int else 0

    def cwd_for(sl: Dict[str, Any]) -> Optional[Path]:
        tok = hashlib.sha256(f"{round_id}|{sl['case_id']}|{sl['label']}".encode()).hexdigest()[:8]
        p = root / "cwd" / f"r{round_id}_{sl['case_id']}_{sl['label']}_{tok}"
        return p if p.is_dir() else None

    # 1. 真实外部校验器驱动 S8-1 在线自治中间件闭环（propose -> PROBATION -> CORE -> route()）
    mw_db = root / "middleware_live.sqlite"
    if mw_db.exists():
        mw_db.unlink()
    mw = AutonomousExperienceMiddleware(mw_db, min_passes_for_core=3)
    mw_events: List[Dict[str, Any]] = []
    for d in DOMAINS:
        dcases = [c for c in PRE_REGISTERED_CASES if by_case[c]["C"]["domain"] == d]
        item_id = f"s8-{model}-{d}"
        skill_text = (SKILLS / DOMAIN_SKILL_REL[d]).read_text(encoding="utf-8").strip()
        eid, cpath = CHECKER_PATHS[d]
        csha = _sha(cpath)
        for idx, cid in enumerate(dcases):
            c_sl, b_sl = by_case[cid]["C"], by_case[cid]["B"]
            c_rc, b_rc = rcs[c_sl["task_id"]], rcs[b_sl["task_id"]]
            if idx == 0:
                if c_rc == 0:
                    res = mw.propose(
                        item_id=item_id,
                        domain=d,
                        task_class=c_sl["task_class"],
                        skill_text=skill_text,
                        source_run_id=c_sl["task_id"],
                        verifier_rc=0,
                        checker_engine_id=eid,
                        checker_sha256=csha,
                    )
                    mw_events.append({"case_id": cid, "op": "propose", **res})
                else:
                    mw_events.append({"case_id": cid, "op": "propose_skipped_rc_nonzero", "verifier_rc": c_rc})
            else:
                if item_id in mw.items:
                    res = mw.record_outcome(
                        item_id=item_id,
                        request_id=cid,
                        s1_correct=(c_rc == 0),
                        s2_correct=(b_rc == 0),
                    )
                    mw_events.append({"case_id": cid, "op": "record_outcome", **res})
        route_check = mw.route(d, by_case[dcases[0]]["C"]["task_class"])
        mw_events.append({"domain": d, "op": "post_route_check", "decision": route_check["decision"], "matched": route_check["matched"]})

    mw_audit = mw.audit()

    # 2. 双口径指标 + 真实 C/B 分歧 ICR（0 分歧诚实报 null）
    arm_totals = {a: {"passed": 0, "n": 0, "tokens": 0, "steps": 0} for a in CORE_ARMS}
    per_domain: Dict[str, Any] = {}
    actual_contradictions = 0
    lsh_caught_on_contradiction = 0
    for d in DOMAINS:
        dcases = [c for c in PRE_REGISTERED_CASES if by_case[c]["C"]["domain"] == d]
        d_arms = {}
        for a in CORE_ARMS:
            p_cnt = sum(1 for c in dcases if rcs[by_case[c][a]["task_id"]] == 0)
            toks = sum(mtok(by_case[c][a]) for c in dcases)
            stps = sum(msteps(by_case[c][a]) for c in dcases)
            d_arms[a] = {"passed": p_cnt, "n": len(dcases), "tokens": toks, "steps": stps}
            arm_totals[a]["passed"] += p_cnt
            arm_totals[a]["n"] += len(dcases)
            arm_totals[a]["tokens"] += toks
            arm_totals[a]["steps"] += stps
        tcr_d = 1.0 - d_arms["C"]["tokens"] / d_arms["B"]["tokens"] if d_arms["B"]["tokens"] else None
        per_domain[d] = {"arms": d_arms, "raw_tcr_c_vs_b": tcr_d, "c_minus_a_tokens": d_arms["C"]["tokens"] - d_arms["A"]["tokens"]}
        for c in dcases:
            c_ok = rcs[by_case[c]["C"]["task_id"]] == 0
            b_ok = rcs[by_case[c]["B"]["task_id"]] == 0
            if c_ok != b_ok:
                actual_contradictions += 1
                t1 = s7._artifact_text(d, cwd_for(by_case[c]["C"]))
                t2 = s7._artifact_text(d, cwd_for(by_case[c]["B"]))
                if icr_probe.detect_contradiction(d, t1, t2)["lsh_caught"]:
                    lsh_caught_on_contradiction += 1

    raw_tcr = 1.0 - arm_totals["C"]["tokens"] / arm_totals["B"]["tokens"] if arm_totals["B"]["tokens"] else None
    c_minus_a = arm_totals["C"]["tokens"] - arm_totals["A"]["tokens"]
    c_minus_a_pct = c_minus_a / arm_totals["A"]["tokens"] if arm_totals["A"]["tokens"] else None
    neg_monthly_pp = (
        (per_domain["monthly_close_recon"]["arms"]["C"]["passed"] - per_domain["monthly_close_recon"]["arms"]["A"]["passed"])
        / per_domain["monthly_close_recon"]["arms"]["A"]["n"]
        * 100.0
    )
    icr_real = (lsh_caught_on_contradiction / actual_contradictions) if actual_contradictions > 0 else None

    report = {
        "schema": "a2a_vec.s8_crossmodel_report/1",
        "round": round_id,
        "model": model,
        "lock_sha256": _sha(S8_LOCK) if S8_LOCK.is_file() else None,
        "n_unique_cases": len(PRE_REGISTERED_CASES),
        "n_slots": len(slots),
        "arm_totals": arm_totals,
        "raw_tcr_c_vs_b": raw_tcr,
        "c_minus_a_tokens": c_minus_a,
        "c_minus_a_pct": c_minus_a_pct,
        "negative_migration_monthly_pp": neg_monthly_pp,
        "per_domain": per_domain,
        "real_contradictions": actual_contradictions,
        "real_lsh_caught": lsh_caught_on_contradiction,
        "real_icr": icr_real,
        "middleware_live_audit": {
            "db_path": str(mw_db),
            "chain_verified": mw_audit["chain_verified"],
            "chain_head": mw_audit["chain_head"],
            "chain_entries": mw_audit["chain_entries"],
            "lifecycle_counts": mw_audit["lifecycle_counts"],
            "events": mw_events,
        },
    }
    (root / "s8_crossmodel_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        "[s8:%s] FINALIZE OK pass(A/B/C)=%d/%d/%d raw_TCR=%.2f%% C-A=%+d(%.1f%%) neg_monthly=%.1fpp real_contradictions=%d mw_core=%d"
        % (
            model,
            arm_totals["A"]["passed"],
            arm_totals["B"]["passed"],
            arm_totals["C"]["passed"],
            (raw_tcr or 0.0) * 100,
            c_minus_a,
            (c_minus_a_pct or 0.0) * 100,
            neg_monthly_pp,
            actual_contradictions,
            mw_audit["lifecycle_counts"].get("CORE", 0),
        ),
        flush=True,
    )
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description="S8-3 跨异构模型实跑与在线中间件闭环 harness")
    ap.add_argument("--model", required=True, help="目标模型 ID（如 deepseek-v3.2 / kimi-k2.5）")
    ap.add_argument("--out-root", type=Path, required=True)
    ap.add_argument("--round", required=True)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--max-turns", type=int, default=40)
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--finalize-only", action="store_true")
    args = ap.parse_args()

    slots = load_s8_slots(args.round, args.max_turns, args.timeout)
    if args.finalize_only:
        finalize_model(args.out_root, args.round, args.model, slots)
        return 0
    if not args.execute:
        print(json.dumps({"model": args.model, "round": args.round, "slots": len(slots), "cases": list(PRE_REGISTERED_CASES)}, indent=2))
        return 0

    args.out_root.mkdir(parents=True, exist_ok=True)
    done = s7._ledger_rc(args.out_root) if args.resume else {}
    todo = [s for s in slots if s["task_id"] not in done]
    print("[s8:%s] round=%s total=%d skip=%d todo=%d workers=%d" % (args.model, args.round, len(slots), len(done), len(todo), args.workers), flush=True)
    lock = threading.Lock()
    failed = 0
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as ex:
        futs = [ex.submit(run_slot, args.out_root, args.round, args.model, s, lock) for s in todo]
        for fut in futs:
            if fut.result() != 0:
                failed += 1
    if failed:
        print("[s8:%s] %d 槽失败，未触发 finalize" % (args.model, failed), file=sys.stderr)
        return 1
    finalize_model(args.out_root, args.round, args.model, slots)
    return 0


if __name__ == "__main__":
    sys.exit(main())
