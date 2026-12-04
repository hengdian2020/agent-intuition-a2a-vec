#!/usr/bin/env python3
"""EPG v2.1 · 三臂记账编排器（run_arms.py）

职责边界（重要）
  * 本脚本**不调用任何模型 API**，不执行 Task，不判定产出好坏。
    跑模型是人工/外层包装器的事；本脚本只把「某 case 在某臂上跑完了」这件事
    按确定性 task_id 编排给 record_run.py 记账。
  * 默认 --dry-run：只打印将要执行的 record_run 命令，不调 check_recon、
    不写台账、不建目录。要真正记账必须显式 --i-know-this-writes-ledger。
  * task_id = "T-" + sha256("round|case|arm|condition")[:12]：同轮同题同臂恒定，
    重复运行会被 record_run 的「已有 validator」判重挡住（防重放污染一次通过率）。
  * 不传 --steps/--tokens：runner 不知道真实开销，绝不替 Agent 编数字。

臂×条件（固定顺序）
  A(retrieval_on) / B(retrieval_on) / C(retrieval_on) / C'(retrieval_on) / C(retrieval_off)

用法
  python3 eval/validators/run_arms.py --round R1 --case HLD-01 --case HLD-02
  python3 eval/validators/run_arms.py --round R1 --dry-run        # 全部 12 题 × 5 臂
  python3 eval/validators/run_arms.py --round R1 --exclude HLD-11 --exclude HLD-12  # 10 题 × 5 臂
退出码：0 成功 / 1 有臂执行失败 / 2 用法错或未封板
"""
import argparse
import hashlib
import random
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pool_lib import parse_pool  # noqa: E402
import check_instrument  # noqa: E402  meta/ manifest 单一解析源

ROOT = Path(__file__).resolve().parents[2]
# v4 封板为 4 臂（A/B/C/C@retrieval_off）。C′ 本轮剔除：
# eval/placeholders/ 不存在、registry/routing 无占位件，而 routing_sha 在 RUN.lock 内，
# 往 routing.md 加一条按需路由 = 改哈希 = 解封。故 C′ 无法以真实身份存在，
# 跑出来只能是 B′（全量注入占位），标签为假的台账不可回改
# —— 机器侧无强制手段而只能靠人记，不成立，故默认不生成。
ARMS = (("A", "retrieval_on"),
        ("B", "retrieval_on"),
        ("C", "retrieval_on"),
        ("C", "retrieval_off"))

# 仅用于审阅历史/探索性对照（合法，但不属 v4 正式口径）。
ARMS_WITH_CPRIME = ARMS[:3] + (("C'", "retrieval_on"), ARMS[3])


def arm_label(arm, cond):
    return arm if cond == "retrieval_on" else "%s@%s" % (arm, cond)


def task_id_for(round_id, case_id, arm, cond):
    raw = "%s|%s|%s|%s" % (round_id, case_id, arm, cond)
    return "T-" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


def load_cases(pool_path, wanted):
    entries = parse_pool(pool_path)
    if not wanted:
        return entries
    index = {e["case_id"]: e for e in entries}
    missing = [c for c in wanted if c not in index]
    if missing:
        raise SystemExit("[run_arms] 用法错：题库里没有这些 case_id：%s" % ", ".join(missing))
    return [index[c] for c in wanted]


def meta_gate(repo, round_dir):
    """Run-start H2-style gate: declared meta manifest must equal actual files."""
    try:
        declared = check_instrument.read_declared_meta(round_dir)
        return check_instrument.compare_meta_manifest(repo, declared)
    except (check_instrument.FormatError, OSError, ValueError) as exc:
        return False, "run-start meta gate: %s" % exc


def lock_unsealed(repo):
    lock = repo / "eval" / "RUN.lock"
    if not lock.is_file():
        return False, "RUN.lock 不存在"
    text = lock.read_text(encoding="utf-8")
    return ("<FILL>" not in text), "RUN.lock 仍有 <FILL> 未封板"


def build_command(repo, round_id, entry, arm, cond, log_path, workdir, python,
                  checker="check_recon.py", claim_name="claim.json", pool_kind="dev"):
    case_id = entry["case_id"]
    out = workdir / round_id / case_id / arm_label(arm, cond)
    return [
        python, str(repo / "eval" / "validators" / "record_run.py"),
        "--round", round_id,
        "--case", case_id,
        "--arm", arm,
        "--pool", pool_kind,
        "--condition", cond,
        "--task-id", task_id_for(round_id, case_id, arm, cond),
        "--class", entry["task_class"],
        "--output", str(out),
        "--checker", checker,
        "--claim-name", claim_name,
        "--log", str(log_path),
        "--repo", str(repo),
    ]


def build_runner_command(repo, round_id, entry, arm, cond, log_path, python,
                         pool_kind="dev", fixtures_root=None):
    """--via-runner：生成 outer_runner 命令（真正调模型并记账）。

    arm 语义与注入写死：A 无注入；B=inject-mode B（三份全文拼接）；
    C/C@off=inject-mode C（routing + 技能库拷入 report_dir，按需可达）。

    v2.2：fixtures_root 由编排器**统一注入**，不让外层各自拼路径——
    outer_runner 用它在发包前定位 meta.json（V22-* 缺 meta 即拒跑）。
    """
    label = arm_label(arm, cond)
    cmd = [python, str(repo / "eval" / "validators" / "outer_runner.py"),
           "--round", round_id, "--case", entry["case_id"], "--arm", label,
           "--pool", pool_kind,
           "--class", entry["task_class"],
           "--execute", "--ledger", str(log_path), "--repo", str(repo)]
    if fixtures_root is not None:
        cmd += ["--fixtures-root", str(fixtures_root)]
    if arm == "B":
        cmd += ["--inject-mode", "B"]
    elif arm in ("C", "C'"):
        cmd += ["--inject-mode", "C"]
        if cond == "retrieval_off":
            cmd += ["--retrieval", "off"]
    return cmd


def order_text(round_id, pool_name, seed, plan, excluded=(), arms=(), fixtures_root=None):
    """返回 (ORDER.txt 文本, 全序 sha256)；seed=None 表示未打乱。"""
    ids = [task_id_for(round_id, e["case_id"], arm, cond) for e, arm, cond in plan]
    digest = hashlib.sha256("\n".join(ids).encode("utf-8")).hexdigest()
    lines = [
        "# EPG v2.1 run_arms 执行顺序（可复现证据）",
        "round: %s" % round_id,
        "pool: %s" % pool_name,
        "arms: %s" % (" / ".join(arm_label(a, c) for a, c in arms) if arms else "-"),
        "shuffle: %s" % ("yes" if seed is not None else "no"),
        "seed: %s" % (seed if seed is not None else "-"),
        "excluded: %s" % (", ".join(excluded) if excluded else "-"),
        "fixtures_root: %s" % (fixtures_root if fixtures_root else "-"),
        "count: %d" % len(plan),
        "order_sha256: %s" % digest,
        "",
    ]
    for i, ((entry, arm, cond), tid) in enumerate(zip(plan, ids), 1):
        lines.append("%2d\t%s\t%s\t%s\t%s" % (i, tid, entry["case_id"], arm, cond))
    return "\n".join(lines) + "\n", digest


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="EPG v2.1 三臂记账编排器（默认 dry-run，不写台账）")
    ap.add_argument("--round", required=True, help="轮次 id（须与 RUN.lock 同一轮）")
    ap.add_argument("--pool", default=str(ROOT / "eval" / "golden_holdout.md"))
    ap.add_argument("--pool-kind", dest="pool_kind", default=None,
                    choices=("dev", "holdout", "candidate"),
                    help="池的语义值，显式下传 record_run；缺省按文件名提示（holdout/dev/candidate）")
    ap.add_argument("--fixtures-root", dest="fixtures_root", default=None,
                    help="v2.2 fixtures 根（meta 查找）；给出时原样透传给 outer_runner，"
                         "相对路径按 --repo 解析")
    ap.add_argument("--case", dest="cases", action="append", default=None,
                    help="只跑指定 case_id，可重复；缺省=整池")
    ap.add_argument("--exclude", dest="excludes", action="append", default=None,
                    help="从池中剔除的 case_id，可重复（缺省不剔除；与 --case 同时给时先取子集再剔除）")
    ap.add_argument("--dry-run", action="store_true", default=False,
                    help="只打印命令（默认行为，显式给出亦可）")
    ap.add_argument("--i-know-this-writes-ledger", dest="commit", action="store_true",
                    help="真正执行并写台账；必须显式给出")
    ap.add_argument("--log", default=None, help="台账路径（缺省 <repo>/logs/skill_events.jsonl）")
    ap.add_argument("--workdir", default=None, help="每臂工作目录根（缺省 <repo>/eval/runs）")
    ap.add_argument("--repo", default=str(ROOT))
    ap.add_argument("--checker", default="check_recon.py",
                    help="透传给 record_run 的验收器（第五波用 check_claim.py）")
    ap.add_argument("--claim-name", dest="claim_name", default="claim.json",
                    help="透传给 record_run 的 Agent 交付文件名（缺省 claim.json）")
    ap.add_argument("--shuffle", action="store_true", default=False,
                    help="打乱（case × 臂）执行顺序；必须配 --seed 才能复现")
    ap.add_argument("--via-runner", dest="via_runner", action="store_true", default=False,
                    help="改为驱动 outer_runner（真实调模型+记账）；缺省只生成 record_run 命令")
    ap.add_argument("--with-cprime", dest="with_cprime", action="store_true", default=False,
                    help="追加 C′ 臂（v4 默认 4 臂；仅审阅历史/探索性对照时使用）")
    ap.add_argument("--seed", type=int, default=None,
                    help="--shuffle 的随机种子（写入 ORDER.txt）")
    args = ap.parse_args(argv)

    # 运行时自证：自算当前文件 sha256 并打印，禁止硬编码。
    self_path = Path(__file__).resolve()
    self_sha = hashlib.sha256(self_path.read_bytes()).hexdigest()
    print("[provenance] %s sha256 = %s  (self-reported at runtime; path=%s)"
          % (self_path.name, self_sha, self_path))

    repo = Path(args.repo).resolve()
    pool = Path(args.pool)
    if not pool.is_absolute():
        pool = repo / "eval" / pool.name
    fixtures_root = Path(args.fixtures_root) if args.fixtures_root else None
    if fixtures_root is not None and not fixtures_root.is_absolute():
        fixtures_root = repo / fixtures_root
    log_path = Path(args.log) if args.log else repo / "logs" / "skill_events.jsonl"
    workdir = Path(args.workdir) if args.workdir else repo / "eval" / "runs"
    arms = ARMS_WITH_CPRIME if args.with_cprime else ARMS
    commit = bool(args.commit) and not args.dry_run
    if args.shuffle and args.seed is None:
        print("[run_arms] 用法错：--shuffle 必须配 --seed（否则顺序不可复现）", file=sys.stderr)
        return 2
    default_log = repo / "logs" / "skill_events.jsonl"
    if "PILOT" in args.round.upper() and log_path.resolve() == default_log.resolve():
        print("[run_arms] ⚠ round 含 PILOT 但 --log 缺省：将写入正式台账 %s；"
              "DEV 三轮复跑必须显式 --log logs/pilot_skill_events.jsonl" % default_log,
              file=sys.stderr)

    pool_kind = args.pool_kind
    if not pool_kind:
        name = pool.name.lower()
        pool_kind = ("holdout" if "holdout" in name else
                     "candidate" if "candidate" in name else "dev")
        print("[run_arms] ⚠ 未给 --pool-kind，按文件名提示为 %s（record_run 会显式记账）" % pool_kind)

    # fail-closed：真实执行 holdout 时必须显式声明 pool-kind；缺省不得静默落 holdout。
    if commit and args.pool_kind is None and pool_kind == "holdout":
        print("[run_arms] 拒绝执行：holdout 池必须显式 --pool-kind holdout（fail-closed）",
              file=sys.stderr)
        return 2

    try:
        cases = load_cases(pool, args.cases)
    except SystemExit:
        raise
    except Exception as exc:
        print("[run_arms] 用法错：题库解析失败：%s" % exc, file=sys.stderr)
        return 2

    if commit:
        ok, why = lock_unsealed(repo)
        if not ok:
            print("[run_arms] 拒绝执行：%s。未封板的结果不可复核，先跑 seal_run.py"
                  % why, file=sys.stderr)
            return 2
        ok, why = meta_gate(repo, workdir / args.round)
        if not ok:
            print("[run_arms] 拒绝执行（run-start meta abort）：%s" % why, file=sys.stderr)
            return 3

    # --exclude：先按 --case 取子集，再剔除；不在子集内的剔除项不报错（只报未命中数）。
    excludes = [c.strip() for c in (args.excludes or []) if c and c.strip()]
    if excludes:
        ex = set(excludes)
        present = {e["case_id"] for e in cases}
        miss = [c for c in excludes if c not in present]
        cases = [e for e in cases if e["case_id"] not in ex]
        print("[run_arms] exclude=%s（命中 %d / 未命中 %d%s）"
              % (", ".join(excludes), len(excludes) - len(miss), len(miss),
                 "：" + ", ".join(miss) if miss else ""))
        if not cases:
            print("[run_arms] 用法错：排除后无题可跑", file=sys.stderr)
            return 2

    total = len(cases) * len(arms)
    plan = [(entry, arm, cond) for entry in cases for arm, cond in arms]
    if args.shuffle:
        random.Random(args.seed).shuffle(plan)
    otext, odigest = order_text(args.round, pool.name,
                                args.seed if args.shuffle else None, plan,
                                excluded=excludes, arms=arms,
                                fixtures_root=fixtures_root)
    order_path = workdir / args.round / "ORDER.txt"
    order_written = False
    if commit or order_path.parent.is_dir():
        order_path.parent.mkdir(parents=True, exist_ok=True)
        order_path.write_text(otext, encoding="utf-8")
        order_written = True
    print("[run_arms] round=%s pool=%s cases=%d arms=%d 共 %d 条记录" % (
        args.round, pool.name, len(cases), len(arms), total))
    print("[run_arms] 臂=%s" % " / ".join(arm_label(a, c) for a, c in arms))
    print("[run_arms] 台账=%s" % log_path)
    print("[run_arms] 模式=%s；目标=%s"
          % ("COMMIT（写台账）" if commit else "DRY-RUN（不写台账、不建目录）",
             "outer_runner（真实调模型）" if args.via_runner
             else "record_run（仅记账，不发请求）"))
    print("[run_arms] checker=%s claim=%s 顺序=%s order_sha256=%s -> %s"
          % (args.checker, args.claim_name,
             ("shuffle seed=%d" % args.seed) if args.shuffle else
             ("固定（%s）" % " ".join(arm_label(a, c) for a, c in arms)),
             odigest[:16],
             str(order_path) if order_written else "（目录不存在，未写 ORDER.txt）"))
    if fixtures_root is not None:
        print("[run_arms] fixtures-root=%s（透传 outer_runner 用于 meta 查找）"
              % fixtures_root)

    failures, n = [], 0
    for entry, arm, cond in plan:
        n += 1
        if args.via_runner:
            cmd = build_runner_command(repo, args.round, entry, arm, cond,
                                       log_path, sys.executable, pool_kind,
                                       fixtures_root)
        else:
            cmd = build_command(repo, args.round, entry, arm, cond, log_path, workdir,
                                sys.executable, args.checker, args.claim_name, pool_kind)
        if not commit:
            print("%2d. %s" % (n, " ".join(shlex.quote(part) for part in cmd)))
            continue
        out = workdir / args.round / entry["case_id"] / arm_label(arm, cond)
        if args.via_runner:
            if not (out / "input" / "summary.csv").is_file():
                failures.append((entry["case_id"], arm_label(arm, cond),
                                 "缺 %s/input/，先跑 prepare_materials --commit" % out))
                continue
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode != 0:
                failures.append((entry["case_id"], arm_label(arm, cond),
                                 "outer_runner rc=%d: %s" % (
                                     proc.returncode,
                                     (proc.stderr or proc.stdout).strip().splitlines()[-1]
                                     if (proc.stderr or proc.stdout).strip() else "")))
            continue
        out.mkdir(parents=True, exist_ok=True)
        for name in ("summary.csv", "detail.csv"):
            src = (repo / entry["fixture"]) / name
            if not src.is_file():
                failures.append((entry["case_id"], arm_label(arm, cond),
                                 "fixture 缺 %s" % name))
                break
            shutil.copy(str(src), str(out / name))
        else:
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode != 0:
                failures.append((entry["case_id"], arm_label(arm, cond),
                                 "record_run rc=%d: %s" % (
                                     proc.returncode,
                                     (proc.stderr or proc.stdout).strip().splitlines()[-1]
                                     if (proc.stderr or proc.stdout).strip() else "")))

    if not commit:
        print("[run_arms] dry-run 结束：%d 条命令，0 次写入。"
              "要真正记账请加 --i-know-this-writes-ledger（且 RUN.lock 必须已封板）" % total)
        return 0

    print("[run_arms] 完成 %d/%d 条" % (total - len(failures), total))
    for case_id, label, why in failures:
        print("   ✗ %s/%s：%s" % (case_id, label, why))
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
