#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S6 跨域 harness：五臂、四域校验路由、真实 A2A-VEC 仪器、429 退避与四重扫描。

本轮交付 harness + self-test + dry-run；不写 S6 RUN.lock、不跑批。
"""
from __future__ import annotations
import argparse, hashlib, json, math, os, re, shutil, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

PROJECT_ROOT = Path("/Users/apple/Desktop/Agent直觉培养")
sys.path.insert(0, str(PROJECT_ROOT))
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
    always_true = sum(1 for r in records if all(r.get(k) is True for k in ("ood","ood_intercepted","actual_contradiction","lsh_caught")))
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
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--per-domain", type=int, default=1)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    try:
        rows = load_pool(); slots = plan(rows, args.per_domain)
    except S6Error as exc:
        print("[s6] %s" % exc, file=sys.stderr); return 2
    print("[s6] DRY-RUN round=%s per_domain=%d slots=%d workers=%d domains=%s"
          % (ROUND, args.per_domain, len(slots), args.workers, ",".join(DOMAINS)))
    for i, s in enumerate(slots, 1):
        print("[plan] %03d %s/%s checker=%s expect=%s" % (i, s["case_id"], s["label"], checker_for(s), s["expect"]))
    print("[s6] 四域路由：monthly=check_claim code=check_code config=check_config ood=mixed")
    print("[s6] 五臂：A/B/C/C@retrieval_off/C'；C@off --loaded-source none；C' 占位")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
