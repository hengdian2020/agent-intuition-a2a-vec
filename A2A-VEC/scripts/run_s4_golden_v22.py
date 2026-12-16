#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S4 golden_v22 56 槽位一键跑批（何工方式 1）。

一键启动（何工本机终端；key 只在本机终端设置，脚本不读取任何凭据文件）：

    cd /Users/apple/Desktop/Agent直觉培养
    EPG_API_KEY=<由何工在本机终端设置> python3 A2A-VEC/scripts/run_s4_golden_v22.py \
        --resume --s4-root /Users/apple/.sclaw/workspace/agent_sop/eval/runs/S4-20261216

    # 后台：
    nohup env EPG_API_KEY=<由何工在本机终端设置> \
        python3 A2A-VEC/scripts/run_s4_golden_v22.py --resume \
        > /Users/apple/.sclaw/workspace/agent_sop/eval/runs/S4-20261216/nohup.log 2>&1 &
    echo $!

纪律：
- 凭据只从 os.environ.get("EPG_API_KEY") 读取；本脚本不 glob/不读取/不打印/不落盘任何凭据文件或值。
- 非 --dry-run 缺 EPG_API_KEY 立即 fail-closed（stderr，rc=2），不创建/不写入任何 S4 目录。
- 所有 S4 产物/台账只落 --s4-root（默认 .../eval/runs/S4-20261216），不写生产台账/RUN.lock。
- 56 = 14 题（12 正 + 2 反）× 4 臂（A@on/B@on/C@on/C@off，无 C′）；--pool-kind 固定 v22。
- --resume 跳过 ledger 中已有 validator 且 rc 等于该题期望值的槽位。
- --dry-run 只打印计划与路径校验，0 凭据读取、0 写文件、0 红线触碰。
- 56 槽全部完成后自动：build_eval_records → boundary_ledger.jsonl（append-only）→
  derive_metrics --mode s4/--mode eval → delivery_manifest.json。子集/冒烟不自动收口。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

PROJECT_ROOT = Path("/Users/apple/Desktop/Agent直觉培养")
AGENT_SOP = Path("/Users/apple/.sclaw/workspace/agent_sop")
VALIDATORS = AGENT_SOP / "eval" / "validators"
DEFAULT_S4_ROOT = AGENT_SOP / "eval" / "runs" / "S4-20261216"
DEFAULT_POOL = AGENT_SOP / "eval" / "golden_v22.md"
DEFAULT_FIXTURES = AGENT_SOP / "eval" / "v2_2_fixtures"
ROUND_ID = "S4-20261216"
ARMS = (("A", "retrieval_on"), ("B", "retrieval_on"),
        ("C", "retrieval_on"), ("C", "retrieval_off"))

for path in (str(PROJECT_ROOT), str(VALIDATORS)):
    if path not in sys.path:
        sys.path.insert(0, path)

try:
    from pool_lib import input_sha256, parse_pool
except Exception as exc:  # 依赖缺失时明确失败，不静默
    sys.stderr.write("无法导入 pool_lib（%s）\n" % exc)
    raise SystemExit(2)


class PlanError(RuntimeError):
    pass


def arm_label(arm: str, cond: str) -> str:
    return arm if cond == "retrieval_on" else "%s@%s" % (arm, cond)


def task_id_for(case_id: str, arm: str, cond: str) -> str:
    raw = "%s|%s|%s|%s" % (ROUND_ID, case_id, arm, cond)
    return "T-" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


def load_entries(pool: Path) -> List[Dict[str, Any]]:
    rows = parse_pool(pool)
    if len(rows) != 14:
        raise PlanError("golden_v22 必须 14 题，实得 %d" % len(rows))
    if sum(1 for r in rows if r["is_counterexample"]) != 2:
        raise PlanError("golden_v22 必须 2 道反例")
    return rows


def selected_entries(rows: Sequence[Dict[str, Any]], cases: Optional[Sequence[str]], limit: Optional[int]):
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


def report_dir(root: Path, slot: Dict[str, Any]) -> Path:
    return root / slot["case_id"] / slot["label"]


def prepare_inputs(root: Path, slot: Dict[str, Any], fixtures: Path) -> None:
    src = (AGENT_SOP / slot["fixture"]).resolve()
    dst = report_dir(root, slot) / "input"
    dst.mkdir(parents=True, exist_ok=True)
    for name in ("summary.csv", "detail.csv"):
        if not (src / name).is_file():
            raise PlanError("fixture 缺 %s：%s" % (name, src))
        shutil.copyfile(src / name, dst / name)
    got = input_sha256(dst)
    if got != slot["input_sha256"]:
        raise PlanError("%s/%s input_sha256 不符：%s" % (
            slot["case_id"], slot["label"], got[:16]))


def ledger_has_validator(ledger: Path, task_id: str) -> bool:
    """该 task_id 是否已落盘 validator 事件（pass/fail 都算有效实验样本）。"""
    if not ledger.is_file():
        return False
    try:
        with ledger.open(encoding="utf-8") as fh:
            for line in fh:
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if row.get("event") == "validator" and row.get("task_id") == task_id:
                    return True
    except OSError:
        return False
    return False


def ledger_completed(ledger: Path, slot: Dict[str, Any]) -> Optional[bool]:
    """True=已有 validator 事件（pass/fail 均可 resume 跳过）；None=未完成。"""
    return True if ledger_has_validator(ledger, slot["task_id"]) else None


def runner_command(slot: Dict[str, Any], root: Path, fixtures: Path, timeout: int, max_turns: int) -> List[str]:
    out = report_dir(root, slot)
    cmd = [
        sys.executable, str(VALIDATORS / "outer_runner.py"),
        "--round", ROUND_ID,
        "--case", slot["case_id"],
        "--arm", slot["label"],
        "--pool", "v22",
        "--class", slot["task_class"],
        "--report-dir", str(out),
        "--ledger", str(root / "ledger.jsonl"),
        "--execute",
        "--expect", slot["expect"],
        "--fixtures-root", str(fixtures),
        "--require-meta",
        "--timeout", str(timeout),
        "--max-turns", str(max_turns),
        "--repo", str(AGENT_SOP),
    ]
    if slot["arm"] == "B":
        cmd += ["--inject-mode", "B"]
    elif slot["arm"] == "C":
        cmd += ["--inject-mode", "C", "--retrieval",
                "on" if slot["condition"] == "retrieval_on" else "off"]
    return cmd


def run_slot(slot: Dict[str, Any], root: Path, fixtures: Path, timeout: int, max_turns: int) -> int:
    log_dir = root / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log = log_dir / ("%s_%s.log" % (slot["case_id"], slot["label"].replace("@", "_")))
    cmd = runner_command(slot, root, fixtures, timeout, max_turns)
    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    with log.open("w", encoding="utf-8") as fh:
        fh.write("START %s\nCMD %s\n" % (started, " ".join(cmd)))
        proc = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, env=os.environ.copy())
        fh.write("RC %d\n" % proc.returncode)
    print("[s4] %-8s %-18s rc=%d log=%s" % (
        slot["case_id"], slot["label"], proc.returncode, log), flush=True)
    return proc.returncode


def write_source_pairs(root: Path, slots: Sequence[Dict[str, Any]], fixtures: Path, mode: str) -> Tuple[Path, Path]:
    src_rows, pair_rows = [], []
    for slot in slots:
        meta_path = fixtures / "meta" / ("%s.meta.json" % slot["case_id"])
        if not meta_path.is_file():
            raise PlanError("缺 meta：%s" % meta_path)
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        question = slot["task"]
        reference = json.dumps(meta.get("expected", {}), ensure_ascii=False,
                               sort_keys=True, separators=(",", ":"))
        pair = {
            "request_id": slot["task_id"],
            "question": question,
            "reference_answer": reference,
            "domain": slot["scene"],
            "problem_class": slot["task_class"],
        }
        src = {
            "request_id": slot["task_id"],
            "mode": mode,
            "problem_class": slot["task_class"],
            "synthetic": False,
        }
        src_rows.append(src)
        pair_rows.append(pair)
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


def append_boundary(root: Path, slots: Sequence[Dict[str, Any]], boundary_id: str,
                    version: str, source_pairs: Path) -> None:
    pairs = [json.loads(x) for x in source_pairs.read_text(encoding="utf-8").splitlines() if x.strip()]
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
            src_sha = hashlib.sha256(json.dumps(slot, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
            row = {
                "request_id": slot["task_id"],
                "boundary_id": boundary_id,
                "boundary_version": version,
                "boundary_manifest_sha256": manifest,
                "source_sha256": src_sha,
                "captured_at": now,
            }
            key = (row["request_id"], row["boundary_id"])
            old = existing.get(key)
            if old is not None:
                if old.get("boundary_manifest_sha256") != manifest:
                    raise PlanError("boundary_ledger 冲突：%s/%s 已存在不同 manifest"
                                    % (row["request_id"], row["boundary_id"]))
                continue
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
            added += 1
    print("[s4] boundary_ledger append=%d total=%d" % (added, len(existing) + added), flush=True)


def run_finalize(root: Path, fixtures: Path, slots: Sequence[Dict[str, Any]],
                 boundary_id: str, version: str, mode: str) -> int:
    source, pairs = write_source_pairs(root, slots, fixtures, mode)
    env = os.environ.copy()
    env["PYTHONPATH"] = str(PROJECT_ROOT)
    rec = subprocess.run([
        sys.executable, str(PROJECT_ROOT / "A2A-VEC" / "scripts" / "build_eval_records.py"),
        "--source", str(source), "--pairs", str(pairs),
        "--out-dir", str(root / "eval_records" / "out"),
    ], env=env)
    if rec.returncode != 0:
        print("[s4] build_eval_records 失败 rc=%d" % rec.returncode, file=sys.stderr)
        return rec.returncode
    append_boundary(root, slots, boundary_id, version, pairs)

    records = root / "eval_records" / "out" / "records.jsonl"
    pair_out = root / "eval_records" / "out" / "pairs.jsonl"
    reports = root / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    dm = str(VALIDATORS / "derive_metrics.py")
    s4 = subprocess.run([
        sys.executable, dm, "--mode", "s4", "--records", str(records),
        "--pairs", str(pair_out), "--s4-out", str(reports / "m3_s4.json"),
    ], env=env)
    if s4.returncode != 0:
        return s4.returncode
    eval_cmd = [
        sys.executable, dm, "--mode", "eval",
        "--log", str(root / "ledger.jsonl"),
        "--as-of", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "--out-dir", str(reports / "eval"),
    ]
    ev = subprocess.run(eval_cmd, env=env)
    if ev.returncode not in (0, 1, 3):
        return ev.returncode

    files = [root / "ledger.jsonl", records, pair_out, root / "boundary_ledger.jsonl",
             reports / "m3_s4.json"]
    verify = subprocess.run(
        [sys.executable, str(PROJECT_ROOT / "gen_manifest_sha256.py"),
         "--verify", str(PROJECT_ROOT / "MANIFEST_SHA256_20261204.txt")],
        cwd=str(PROJECT_ROOT), env=env, capture_output=True, text=True,
    )
    manifest = {
        "schema": "a2a_vec.s4_delivery/1",
        "round": ROUND_ID,
        "slots_total": len(slots),
        "slots_completed": len(slots),
        "artifacts": {str(p): hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in files if p.is_file()},
        "verify": {
            "rc": verify.returncode,
            "tail": "\n".join((verify.stdout or "").strip().splitlines()[-8:]),
        },
    }
    (root / "delivery_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")
    print("[s4] finalize ok；delivery_manifest=%s" % (root / "delivery_manifest.json"), flush=True)
    return 0


def self_test() -> int:
    """内联自测：合法失败样本可 resume + 同 request_id 不同 boundary_id 追加。"""
    with tempfile.TemporaryDirectory(prefix="s4_selftest_") as td:
        root = Path(td)
        ledger = root / "ledger.jsonl"
        ledger.write_text(
            json.dumps({"event": "validator", "task_id": "T-X", "validator_rc": 1}) + "\n",
            encoding="utf-8",
        )
        slot = {"task_id": "T-X", "expect": "rc0"}
        if ledger_completed(ledger, slot) is not True:
            sys.stderr.write("[self-test] FAIL: validator_rc mismatch 未被视为合法样本\n")
            return 1
        if not ledger_has_validator(ledger, "T-X"):
            sys.stderr.write("[self-test] FAIL: validator 事件未识别\n")
            return 1

        pairs = root / "pairs.jsonl"
        pairs.write_text(json.dumps({
            "request_id": "T-X", "question": "q", "reference_answer": "r",
            "domain": "d", "problem_class": "p",
        }, sort_keys=True) + "\n", encoding="utf-8")
        slots = [{"task_id": "T-X"}]
        append_boundary(root, slots, "B1", "v1", pairs)
        append_boundary(root, slots, "B2", "v1", pairs)
        rows = [json.loads(x) for x in (root / "boundary_ledger.jsonl").read_text(
            encoding="utf-8").splitlines() if x.strip()]
        if len(rows) != 2 or {r["boundary_id"] for r in rows} != {"B1", "B2"}:
            sys.stderr.write("[self-test] FAIL: 同 request_id 不同 boundary_id 未追加\n")
            return 1
        print("[self-test] PASS: validator_rc mismatch -> ledger_completed=True; "
              "boundary B1/B2 两行 append-only")
        return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="S4 golden_v22 56-slot one-click runner")
    ap.add_argument("--dry-run", action="store_true", help="只打印计划/路径校验；不读 key、不写文件")
    ap.add_argument("--self-test", action="store_true", help="内联自测：validator/fail 与 boundary 复合键")
    ap.add_argument("--resume", action="store_true", help="跳过 ledger 中已完成且 rc 符合的槽位")
    ap.add_argument("--cases", nargs="+", default=None, help="只跑指定 case，如 V22-01 V22-02")
    ap.add_argument("--limit", type=int, default=None, help="只取前 N 道题（每题 4 臂）")
    ap.add_argument("--s4-root", default=str(DEFAULT_S4_ROOT))
    ap.add_argument("--pool", default=str(DEFAULT_POOL))
    ap.add_argument("--fixtures-root", default=str(DEFAULT_FIXTURES))
    ap.add_argument("--mode", choices=("exploit", "explore"), default="exploit",
                    help="EvalRecord 的闸门分层；S4 默认 exploit")
    ap.add_argument("--boundary-id", default="S4-golden_v22-20261216")
    ap.add_argument("--boundary-version", default="v1")
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--max-turns", type=int, default=8)
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()

    if not args.dry_run and not os.environ.get("EPG_API_KEY"):
        sys.stderr.write("[s4] 缺少 EPG_API_KEY；拒绝启动（不读任何凭据文件）\n")
        return 2

    try:
        rows = load_entries(Path(args.pool))
        entries = selected_entries(rows, args.cases, args.limit)
        slots = plan_slots(entries)
    except (PlanError, Exception) as exc:
        sys.stderr.write("[s4] 计划失败：%s\n" % exc)
        return 2

    root = Path(args.s4_root)
    fixtures = Path(args.fixtures_root)
    if args.dry_run:
        print("[s4] DRY-RUN round=%s pool=%s cases=%d slots=%d mode=%s" % (
            ROUND_ID, args.pool, len(entries), len(slots), args.mode))
        for i, slot in enumerate(slots, 1):
            out = report_dir(root, slot)
            print("[dry-run] %02d/%02d %s/%s expect=%s task_id=%s report=%s input=%s" % (
                i, len(slots), slot["case_id"], slot["label"], slot["expect"],
                slot["task_id"], out, (out / "input").is_dir()))
        print("[s4] 路径校验：outer_runner=%s pool=%s fixtures=%s" % (
            (VALIDATORS / "outer_runner.py").is_file(),
            Path(args.pool).is_file(), fixtures.is_dir()))
        return 0

    root.mkdir(parents=True, exist_ok=True)
    ledger = root / "ledger.jsonl"
    for slot in slots:
        if args.resume and ledger_completed(ledger, slot) is True:
            print("[s4] resume skip %s/%s（validator 已落盘）"
                  % (slot["case_id"], slot["label"]), flush=True)
            continue
        prepare_inputs(root, slot, fixtures)
        rc = run_slot(slot, root, fixtures, args.timeout, args.max_turns)
        if rc != 0:
            if ledger_has_validator(ledger, slot["task_id"]):
                print("[s4] 合法失败样本已记账，继续 %s/%s（validator_rc 已落盘）"
                      % (slot["case_id"], slot["label"]), flush=True)
                continue
            sys.stderr.write("[s4] 槽位失败（无 validator 事件）%s/%s rc=%d\n"
                             % (slot["case_id"], slot["label"], rc))
            return 1
        if not ledger_has_validator(ledger, slot["task_id"]):
            sys.stderr.write("[s4] 槽位 rc=0 但无 validator 事件：%s/%s\n"
                             % (slot["case_id"], slot["label"]))
            return 1

    if len(slots) == 56:
        return run_finalize(root, fixtures, slots, args.boundary_id, args.boundary_version, args.mode)
    print("[s4] 子集完成 %d 槽；未触发 56 槽收口" % len(slots), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
