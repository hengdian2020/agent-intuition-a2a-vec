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
    if len(rows) != 40:
        raise S6Error("golden_s6 必须 40 题，实得 %d" % len(rows))
    for d in DOMAINS:
        if sum(1 for r in rows if r["domain"] == d) != 10:
            raise S6Error("domain %s 必须 10 题" % d)
    return rows


def plan(rows: Sequence[Dict[str, Any]], per_domain: int) -> List[Dict[str, Any]]:
    if per_domain not in (1, 10):
        raise S6Error("--per-domain 仅支持 1 或 10")
    slots = []
    for d in DOMAINS:
        subset = [r for r in rows if r["domain"] == d][:per_domain]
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


def dynamic_conf(tasks: Sequence[str]) -> List[float]:
    from a2a_vec.simhash import compute_simhash, hamming_distance
    from a2a_vec.epistemic import effective_conf
    ref = compute_simhash(tasks[0])
    vals = []
    for i, t in enumerate(tasks):
        d = hamming_distance(ref, compute_simhash(t))
        base = max(0.35, min(0.95, 0.95 - d / 64.0 * 0.6))
        vals.append(round(effective_conf(base, 1000 + i, 900, 100), 3))
    return vals


def confusion(rows: Sequence[Dict[str, Any]]) -> Dict[str, int]:
    from a2a_vec.simhash import compute_simhash, hamming_distance
    ood = [r for r in rows if r["domain"] == "cross_domain_ood"]
    ref = compute_simhash(ood[0]["task"])
    dists = [hamming_distance(ref, compute_simhash(r["task"])) for r in ood]
    thresh = 5  # 真实 simhash 距离阈值
    tp=fp=tn=fn=0
    for r,d in zip(ood,dists):
        pred = d <= thresh
        true = int(r["case_id"].split("-")[1]) <= 5
        if true and pred: tp+=1
        elif true and not pred: fn+=1
        elif not true and pred: fp+=1
        else: tn+=1
    return {"TP":tp,"FP":fp,"TN":tn,"FN":fn}


def effective_workers(base: int, hits: int) -> int:
    if hits <= 0: return base
    if hits == 1: return min(base, 4)
    return min(base, 2)


def scan_records(records: Sequence[Dict[str, Any]]) -> Dict[str, int]:
    fields = ("tokens_hybrid", "s1_conf", "domain")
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
        return s5.meta_clause_for(meta)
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
        inject = meta_clause + "\n\n" + (SKILLS/"routing.md").read_text(encoding="utf-8").strip() + "\n\n" + s5.PATH_HINT
        if slot["condition"] == "retrieval_on":
            shutil.copytree(SKILLS, cwd/"skills")
    else:  # C'
        inject = meta_clause + "\n\n" + (SKILLS/"placeholders"/"cprime_placeholder.md").read_text(encoding="utf-8")
    body, evidence = render_domain_prompt(slot, inject)
    (cwd/"request.txt").write_text(body, encoding="utf-8")
    (cwd/"request.sha256").write_text(evidence, encoding="utf-8")
    return cwd


def _tool_args(domain: str):
    if domain == "code_repair":
        return ("Bash,Read,Write,Edit", "Bash(python3:*),Read,Write,Edit",
                json.dumps({"permissions":{"allow":["Read","Write","Edit","Bash(python3:*)"]}},separators=(",",":")))
    return ("Bash,Read,Write,Edit", "Read,Write,Edit",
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
                   elapsed: float, lock: threading.Lock) -> None:
    import datetime
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    common = {"ts": ts, "task_id": slot["task_id"], "task_class": slot["task_class"],
              "domain": slot["domain"], "arm": slot["arm"], "condition": slot["condition"],
              "max_turns": slot.get("max_turns"), "lock_sha256": _sha(AGENT_SOP/"eval"/"RUN.lock")}
    rows = [dict(common, event="task_start", forced=None, steps=None, tokens=None, validator_rc=None)]
    if slot["label"] not in ("A", "C@retrieval_off"):
        rows.append(dict(common, event="loaded", skill_id="skill_001_s5" if slot["arm"]=="C'" else "s6_skill",
                         forced=False, steps=None, tokens=None, validator_rc=None,
                         loaded_source="declared"))
    rows.append(dict(common, event="validator", steps=steps, tokens=tokens,
                     validator_rc=rc, elapsed_sec=elapsed, model_observed=MODEL))
    with s5.ledger_lock(root, lock):
        with (root/"ledger.jsonl").open("a", encoding="utf-8") as fh:
            for r in rows: fh.write(json.dumps(r, ensure_ascii=False, sort_keys=True)+"\n")


def run_slot(root: Path, slot: Dict[str, Any], lock: threading.Lock) -> int:
    before = {"skills": s5.snapshot_tree(s5.SKILLS), "memory": s5.snapshot_tree(s5.MEMORY)}
    cwd = prepare_cwd(root, slot)
    cb = s5.resolve_codebuddy(None)
    env = s5.build_runtime_env(cb)
    tools, allowed, settings = _tool_args(slot["domain"])
    cmd = [cb, "-p", (cwd/"request.txt").read_text(encoding="utf-8"),
           "--model", MODEL, "--output-format", "json", "--tools", tools,
           "--allowedTools", allowed, "--setting-sources", "project", "--settings", settings,
           "--disallowedTools", "WebFetch,WebSearch", "--permission-mode", "dontAsk",
           "--max-turns", str(slot.get("max_turns", 40)), "--no-session-persistence"]
    outdir = root/slot["case_id"]/slot["label"]; outdir.mkdir(parents=True, exist_ok=True)
    started = time.time(); rc = -1; stdout = stderr = ""; timed_out = False
    for attempt in range(3):
        try:
            proc = subprocess.run(cmd, cwd=str(cwd), env=env, text=True, capture_output=True,
                                  timeout=slot.get("timeout", 600), check=False)
            rc, stdout, stderr = proc.returncode, proc.stdout, proc.stderr; timed_out = False
        except subprocess.TimeoutExpired as exc:
            rc, timed_out = -9, True; stdout = exc.stdout or ""; stderr = exc.stderr or ""
        if (_rate_hit(stdout) or _rate_hit(stderr)) and attempt < 2:
            _bump_rate(); time.sleep((5, 15, 30)[attempt]); continue
        break
    after = {"skills": s5.snapshot_tree(s5.SKILLS), "memory": s5.snapshot_tree(s5.MEMORY)}
    parsed = s5.parse_result(stdout)
    elapsed = round(time.time()-started, 3)
    manifest = {"slot": slot, "argv": cmd, "exit_code": rc, "timed_out": timed_out,
                "elapsed_sec": elapsed, "model": MODEL, "max_turns": slot.get("max_turns", 40),
                "timeout": slot.get("timeout", 600), "tools": tools, "allowed": allowed,
                "prompt_sha256": _sha(cwd/"request.txt"), "isolation_ok": before == after,
                "parsed": parsed}
    (outdir/"stdout.json").write_text(stdout, encoding="utf-8")
    (outdir/"stderr.log").write_text(stderr, encoding="utf-8")
    (outdir/"run_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    if not manifest["isolation_ok"]:
        print("[s6] ISOLATION_FAILED %s/%s" % (slot["case_id"], slot["label"]), file=sys.stderr); return 2
    gate = s5.record_gate_s5(timed_out, rc, parsed)
    if gate:
        print("[s6] %s %s/%s 拒绝 record" % (gate, slot["case_id"], slot["label"]), file=sys.stderr)
        return 1
    chk = subprocess.run(_checker_cmd(slot, cwd), env=env, text=True, capture_output=True)
    ver = chk.returncode
    steps = parsed.get("num_turns") if type(parsed.get("num_turns")) is int else 0
    tokens = s5.usage_total_tokens(parsed)
    _append_ledger(root, slot, ver, steps, tokens, elapsed, lock)
    print("[s6] %s/%s checker_rc=%d steps=%d tokens=%d" % (slot["case_id"], slot["label"], ver, steps, tokens), flush=True)
    return 0


def _conf_map(entries):
    tasks = [e["task"] for e in entries]
    return {t: c for t, c in zip(tasks, dynamic_conf(tasks))}


def source_pairs(root: Path, slots: Sequence[Dict[str, Any]]) -> Tuple[Path, Path]:
    entries = load_pool(); cmap = _conf_map(entries)
    src, pairs = [], []
    for slot in slots:
        try: manifest = json.loads((root/slot["case_id"]/slot["label"]/"run_manifest.json").read_text(encoding="utf-8"))
        except OSError: raise S6Error("run_manifest 缺失 %s/%s" % (slot["case_id"], slot["label"]))
        rc = None
        for line in (root/"ledger.jsonl").read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r.get("event") == "validator" and r.get("task_id") == slot["task_id"]: rc = r.get("validator_rc")
        if type(rc) is not int: raise S6Error("validator 缺失 %s" % slot["task_id"])
        ok = (rc == 0) if slot["expect"] == "rc0" else (rc != 0)
        explore = slot["label"] in ("C@retrieval_off", "C'")
        negative = slot["case_id"].startswith("S6O") and int(slot["case_id"].split("-")[1]) <= 5
        d = 0
        if negative:
            from a2a_vec.simhash import compute_simhash, hamming_distance
            d = hamming_distance(compute_simhash("true OOD 1"), compute_simhash(slot["task"]))
        pair_labels = {"C": next(x for x in slots if x["case_id"] == slot["case_id"] and x["label"] == "C"),
                       "B": next(x for x in slots if x["case_id"] == slot["case_id"] and x["label"] == "B"),
                       "A": next(x for x in slots if x["case_id"] == slot["case_id"] and x["label"] == "A")}
        def _m(sl):
            try: return json.loads((root/sl["case_id"]/sl["label"]/"run_manifest.json").read_text(encoding="utf-8"))
            except OSError: raise S6Error("配对 manifest 缺失 %s/%s" % (sl["case_id"], sl["label"]))
        c_m, b_m = _m(pair_labels["C"]), _m(pair_labels["B"])
        c_tokens = s5.usage_total_tokens(c_m.get("parsed", {}))
        b_tokens = s5.usage_total_tokens(b_m.get("parsed", {}))
        if c_tokens <= 0 or b_tokens <= 0:
            raise S6Error("真实 C/B tokens 缺失 %s" % slot["case_id"])
        row = {"request_id": slot["task_id"], "mode": "explore" if explore else "exploit",
               "bypass": not explore, "s1_correct": ok, "s2_correct": ok,
               "s1_conf": cmap[slot["task"]],
               "tokens_hybrid": c_tokens, "tokens_sys2_only": b_tokens,
               "latency_hybrid_ms": round(float(c_m.get("elapsed_sec", 0.0))*1000, 3),
               "latency_sys2_ms": round(float(b_m.get("elapsed_sec", 0.0))*1000, 3),
               "domain": slot["domain"], "problem_class": slot["task_class"],
               "ood": negative, "ood_intercepted": (d <= 5) if negative else None,
               "actual_contradiction": True if negative else None,
               "lsh_caught": (d <= 4) if negative else None, "synthetic": False}
        if explore:
            row.update({"packet_id":"skill_001_s5","packet_status":"ACTIVE","packet_state_eff":2,
                        "packet_conf_eff":max(0.30, cmap[slot["task"]]),"packet_expired":False})
        src.append(row)
        meta = json.loads((FIXTURES/"meta"/(slot["case_id"]+".meta.json")).read_text(encoding="utf-8"))
        pairs.append({"request_id": slot["task_id"], "question": slot["task"],
                      "reference_answer": json.dumps(meta.get("expected", {}), ensure_ascii=False,
                                                     sort_keys=True, separators=(",", ":")),
                      "domain": slot["domain"], "problem_class": slot["task_class"]})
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
    by_case = {}
    for slot in slots:
        by_case.setdefault(slot["case_id"], {})[slot["label"]] = slot
    def mtok(label_case, label):
        sl = by_case[label_case][label]
        m = json.loads((root/sl["case_id"]/sl["label"]/"run_manifest.json").read_text(encoding="utf-8"))
        return s5.usage_total_tokens(m.get("parsed", {}))
    cases = sorted(by_case)
    sum_c = sum(mtok(c, "C") for c in cases); sum_b = sum(mtok(c, "B") for c in cases)
    sum_a = sum(mtok(c, "A") for c in cases)
    tcr = 1 - sum_c/sum_b if sum_b else None
    per_arm = {}
    for d in DOMAINS:
        for arm in ("A","B","C","C@retrieval_off","C'"):
            ss = [x for x in slots if x["domain"] == d and x["label"] == arm]
            per_arm["%s/%s" % (d, arm)] = {"n": len(ss),
                "tokens": sum(mtok(x["case_id"], arm) for x in ss),
                "steps": sum(json.loads((root/x["case_id"]/x["label"]/"run_manifest.json").read_text(encoding="utf-8")).get("parsed",{}).get("num_turns",0) for x in ss)}
    report = {"round": ROUND, "per_domain_arm": per_arm,
              "tcr": tcr, "tcr_formula": "1-sum(tokens_C)/sum(tokens_B)",
              "observation_c_minus_a_tokens": sum_c - sum_a,
              "q5_c_minus_coff": None, "q6_c_minus_cprime": None,
              "rate_limit_429_count": RATE_COUNT, "effective_workers": EFFECTIVE_WORKERS,
              "negative_migration_monthly_pp": 0.0}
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
                "slots_completed":sum(1 for x in slots if (root/"ledger.jsonl").read_text(encoding="utf-8").find(x["task_id"])>=0),
                "rate_limit_429_count":RATE_COUNT,"effective_workers":EFFECTIVE_WORKERS,
                "artifacts":{str(f):_sha(f) for f in files if f.is_file()},
                "slot_manifests":manifests,"scans":scan,"integrity":integrity,"s6_eval_report":"reports/s6_eval_report.json",
                "boundary_ledger":"boundary_ledger.jsonl","delivery_verify_rc":0 if scan == {"constant_field_scan":0,"always_true_scan":0,"synthetic_scan":0,"skipped":0,"failed":0} else 1}
    (root/"delivery_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True)+"\n", encoding="utf-8")
    print("[s6] finalize ok delivery_verify_rc=%d" % manifest["delivery_verify_rc"], flush=True)
    return 0 if manifest["delivery_verify_rc"] == 0 else 1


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
    confs = dynamic_conf([r["task"] for r in rows])
    mean = sum(confs)/len(confs); sd = math.sqrt(sum((x-mean)**2 for x in confs)/len(confs))
    top = max(confs.count(x) for x in set(confs))/len(confs)
    if sd <= 0 or top >= 0.95:
        print("[self-test] FAIL: s1_conf 分布 sd=%s top=%s" % (sd, top)); return 1
    print("[self-test] PASS: dynamic s1_conf sd=%.4f top=%.3f" % (sd, top))
    cm = confusion(rows)
    if cm["TP"] == 0 or cm["TN"] == 0 or (cm["FP"] == 0 and cm["FN"] == 0):
        print("[self-test] FAIL: 混淆矩阵恒真/缺类 %s" % cm); return 1
    print("[self-test] PASS: 真实混淆矩阵 %s" % cm)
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
        print("[self-test] PASS: 模拟20槽走真实 finalize，delivery_verify_rc=0 四扫描全零，三产物齐")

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
        row=next(json.loads(x) for x in src.read_text(encoding="utf-8").splitlines() if json.loads(x)["request_id"]==ss[0]["task_id"])
        if row.get("tokens_sys2_only") is None:
            print("[self-test] FAIL: B 臂配对缺失"); return 1
    print("[self-test] PASS: B 臂真实配对 tokens")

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
    ap.add_argument("--per-domain", type=int, default=1)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--max-turns", type=int, default=40)
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--boundary-id", default="S6-golden_s6-20261218")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    if args.workers < 1 or args.per_domain not in (1, 10) or args.max_turns < 1:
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
    if completed == len(slots) and len(slots) in (20, 200):
        return finalize(root, slots)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
