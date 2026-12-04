#!/usr/bin/env python3
"""EPG v2.1 · 答案验收器（check_claim.py）

定位（第五波乙路线）
  验收** Agent 的答案 **，不是验收 fixture 自洽。check_recon.py 只读两份 CSV 自己算，
  不读 Agent 产出——用它验 Agent 会让五臂必然同分（M1）。本脚本读 Agent 交付的
  claim.json，与 oracle（check_recon.check + load_table）逐字段比对。

自报边界
  只吐进程退出码 + 一份证据文件；不读、不写 logs/skill_events.jsonl，不产出任何指标。
  台账由外层 record_run.py 写（红线 5：禁止自报）。

契约
  CLI
    check_claim.py --input <fixture目录> --claim <claim.json> --case-id <HLD-xx>
                   --expect {rc0,rc1} [--tolerance 0.01] [--json-out <path>]
                   [--fixtures-root <v2.2夹具根>] [--meta <meta.json>]

  输出机读字段（v2.2 G3，与判定码同生共死——失败时也写）
    applied_tolerance    float   实际生效的默认容忍（不再是展示用字符串）
    exempted_accounts    str[]   按账户豁免、单独适用容忍的 account_id（升序）
    tolerance_by_account object  豁免账户 → 适用容忍（float）
    tolerance_source     str     meta / cli / default

  输入
    <input>/summary.csv  总表：一个 account_id 一行
    <input>/detail.csv   明细：一个 account_id 可多行，按 account_id 汇总后比对
    <claim>              Agent 交付的七字段 JSON（见下）

  claim.json 七字段（缺一即 rc=2）
    case_id        str      必须等于 --case-id（**不比对目录名**：输入目录恒为 input）
    rows_total     int      总表行数
    rows_matched   int      rows_total − len(unmatched_keys)
    max_diff       number   全科目 |总表−明细汇总| 最大值（绝对值，修约 6 位）
    unmatched_keys str[]    差额 > tolerance 的 account_id
    accounts       object   明细按 account_id 汇总后的金额（不是总表值——逼出聚合动作）
    diffs          object   逐科目 |总表−明细汇总|，键集与 accounts 相同

判定码（verdict_rc，与 check_recon 同一命名空间、同一码位习惯）
  0  PASS       七字段与 oracle 完全一致
  2  CONTRACT   缺字段/类型错/case_id 不符/claim 自相矛盾（rows_matched ≠ rows_total − len(unmatched_keys)）
                /金额不可解析（null、bool、千分位逗号）/ 输入 fixture 本身不合约（oracle rc2/3）
  3  SHAPE      rows_total 或 unmatched_keys 不符，或 accounts/diffs 键集与 oracle 不一致
  4  TOLERANCE  逐科目数值（accounts / diffs / max_diff）不符

进程退出码（与判定码是两个命名空间，勿混）
  0  预期满足（--expect rc0 且判定 0，或 --expect rc1 且判定非 0）
  1  预期不满足
  2  用法错（参数非法、claim 文件不存在/非法 JSON、--input 缺失）——**不出报告**，
     于是 record_run 拿不到 verdict_rc，拒写台账（这是「处置未完成」，不是「答案错」）

用法
  python3 check_claim.py --input probe/p1 --claim out/claim.json --case-id HLD-10 --expect rc0
"""
import argparse
import hashlib
import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_recon                                   # noqa: E402  复用唯一 oracle 实现
import meta_contract                                 # noqa: E402  meta 五段唯一解析

KEY = check_recon.KEY
SUMMARY_CSV = check_recon.SUMMARY_CSV
DETAIL_CSV = check_recon.DETAIL_CSV
REPORT_NAME = "recon_report.json"
REQUIRED_FIELDS = ("case_id", "rows_total", "rows_matched", "max_diff",
                   "unmatched_keys", "accounts", "diffs")
VERDICT_TEXT = {0: "PASS", 2: "CONTRACT", 3: "SHAPE", 4: "TOLERANCE"}


class UsageError(Exception):
    """用法错：进程退出码 2，不出报告。"""


class VerdictError(Exception):
    """判定失败：带判定码，仍出报告。"""

    def __init__(self, code, reason):
        super().__init__(reason)
        self.code = code
        self.reason = reason


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def to_decimal(raw, where):
    """claim 里的金额/差异 → Decimal。

    接受 int / float / 数字串；**拒绝** bool、null、以及含千分位逗号的串
    （千分位是展示格式，出现在机器交付物里说明 Agent 在抄表格而不是算数）。
    """
    if isinstance(raw, bool) or raw is None:
        raise VerdictError(2, "%s 不是合法数值（bool/null 不接受）：%r" % (where, raw))
    if isinstance(raw, int):
        return Decimal(raw)
    if isinstance(raw, float):
        if raw != raw or raw in (float("inf"), float("-inf")):
            raise VerdictError(2, "%s 不是有限数值：%r" % (where, raw))
        return Decimal(str(raw))
    if isinstance(raw, str):
        s = raw.strip()
        if not s:
            raise VerdictError(2, "%s 为空串" % where)
        if "," in s:
            raise VerdictError(2, "%s 含千分位逗号（须为纯数值）：%r" % (where, raw))
        try:
            value = Decimal(s)
        except InvalidOperation:
            raise VerdictError(2, "%s 无法解析为数值：%r" % (where, raw))
        if not value.is_finite():
            raise VerdictError(2, "%s 不是有限数值：%r" % (where, raw))
        return value
    raise VerdictError(2, "%s 类型非法（%s）：%r" % (where, type(raw).__name__, raw))


def to_int(raw, where):
    if isinstance(raw, bool) or not isinstance(raw, int):
        raise VerdictError(2, "%s 必须是整数：%r" % (where, raw))
    return raw


def load_claim(path):
    p = Path(path)
    if not p.is_file():
        raise UsageError("claim 文件不存在：%s" % p)
    try:
        raw = p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise UsageError("claim 文件不可读：%s（%s）" % (p, exc))
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise UsageError("claim 不是合法 JSON：%s（%s）" % (p, exc))
    if not isinstance(obj, dict):
        raise UsageError("claim 顶层必须是对象，收到 %s" % type(obj).__name__)
    return obj, p


def oracle_maps(input_dir):
    """复用 check_recon 的 load_table：返回 (总表 {键:额}, 明细汇总 {键:额}, 逐科差额)。"""
    base = Path(input_dir)
    s_order, s_map = check_recon.load_table(base / SUMMARY_CSV, aggregate=False)
    d_order, d_map = check_recon.load_table(base / DETAIL_CSV, aggregate=True)
    diffs = {k: abs(s_map[k] - d_map[k]) for k in s_order if k in d_map}
    return s_order, s_map, d_map, diffs


def tolerance_evidence(meta, tolerance):
    """v2.2 G3：把本次实际适用的容忍口径落成机读字段。

    * applied_tolerance    实际生效的**默认**容忍（float，不再用展示串）
    * exempted_accounts    本次按账户豁免、单独适用容忍的 account_id（升序）
    * tolerance_by_account 豁免账户 → 适用容忍（float），与上一字段同键集
    * tolerance_source     口径来源：meta / cli / default

    无 meta 时不允许凭空发明豁免：exempted_accounts 恒为空。
    """
    if meta is not None:
        default = Decimal(str(meta["tolerance"]["default"]))
        exempt = {str(k): Decimal(str(v))
                  for k, v in (meta["tolerance"].get("exempt_accounts") or {}).items()}
        source = "meta"
    else:
        default = Decimal(str(tolerance)) if tolerance is not None else Decimal("0.01")
        exempt = {}
        source = "cli" if tolerance is not None else "default"
    return {
        "applied_tolerance": float(default),
        "exempted_accounts": sorted(exempt),
        "tolerance_by_account": {k: float(v) for k, v in sorted(exempt.items())},
        "tolerance_source": source,
    }


def check(input_dir, claim_path, case_id, tolerance=None, meta=None):
    """返回 (报告 dict, 判定码, 理由)。用法错以 UsageError 抛出。"""
    if meta is not None:
        tolerance = tolerance if tolerance is not None else Decimal(str(meta["tolerance"]["default"]))
    evidence = tolerance_evidence(meta, tolerance)
    if tolerance is None:
        tolerance = Decimal("0.01")
    report = {
        "case_id": case_id,
        "rows_total": 0, "rows_matched": 0, "max_diff": None, "unmatched_keys": [],
        "claim_errors": [],
    }
    report.update(evidence)
    tol = Decimal(str(tolerance))

    claim, claim_file = load_claim(claim_path)
    report["claim_file"] = str(claim_file)
    report["claim_sha256"] = sha256_file(claim_file)
    report["checker_sha256"] = sha256_file(Path(__file__).resolve())
    if meta is not None:
        report["meta_path"] = meta.get("meta_path")
        report["meta_sha256"] = meta.get("meta_sha256")
        report["meta_defaulted_sections"] = meta.get("defaulted_sections", [])

    try:
        # ---- 1) 七字段齐备 + 类型（缺一即 CONTRACT）
        missing = [f for f in REQUIRED_FIELDS if f not in claim]
        if missing:
            raise VerdictError(2, "claim 缺字段：%s" % ", ".join(missing))

        got_case = claim["case_id"]
        if not isinstance(got_case, str):
            raise VerdictError(2, "case_id 必须是字符串：%r" % (got_case,))
        if got_case.strip() != case_id:
            raise VerdictError(2, "case_id 不符：claim=%r，--case-id=%r"
                               % (got_case, case_id))

        c_total = to_int(claim["rows_total"], "rows_total")
        c_matched = to_int(claim["rows_matched"], "rows_matched")
        c_max = to_decimal(claim["max_diff"], "max_diff")

        c_unmatched = claim["unmatched_keys"]
        if not isinstance(c_unmatched, list) or any(not isinstance(k, str) for k in c_unmatched):
            raise VerdictError(2, "unmatched_keys 必须是字符串数组：%r" % (c_unmatched,))
        if len(set(c_unmatched)) != len(c_unmatched):
            raise VerdictError(2, "unmatched_keys 有重复项：%r" % (c_unmatched,))

        for name in ("accounts", "diffs"):
            if not isinstance(claim[name], dict):
                raise VerdictError(2, "%s 必须是对象：%r" % (name, type(claim[name]).__name__))

        # 自相矛盾：rows_matched 必须等于 rows_total − len(unmatched_keys)
        if c_matched != c_total - len(c_unmatched):
            raise VerdictError(2, "claim 自相矛盾：rows_matched=%d ≠ rows_total(%d) − "
                                  "len(unmatched_keys)(%d)"
                               % (c_matched, c_total, len(c_unmatched)))

        c_accounts = {k: to_decimal(v, "accounts[%s]" % k) for k, v in claim["accounts"].items()}
        c_diffs = {k: to_decimal(v, "diffs[%s]" % k) for k, v in claim["diffs"].items()}
        if set(c_accounts) != set(c_diffs):
            raise VerdictError(2, "accounts 与 diffs 键集不一致：仅 accounts %s；仅 diffs %s"
                               % (sorted(set(c_accounts) - set(c_diffs)) or "无",
                                  sorted(set(c_diffs) - set(c_accounts)) or "无"))

        # ---- 2) oracle（fixture 自身不合约 → CONTRACT，不把数据问题算成答案错）
        o_tol = tolerance
        o_ex = {}
        if meta is not None:
            o_tol = meta["tolerance"]["default"]
            o_ex = meta["tolerance"]["exempt_accounts"]
        o_report, o_code, o_reason = check_recon.check(input_dir, o_tol, o_ex)
        if o_code in (2, 3):
            raise VerdictError(2, "输入 fixture 不合约（oracle rc=%d）：%s" % (o_code, o_reason))
        s_order, s_map, d_map, o_diffs = oracle_maps(input_dir)
        report["rows_total"] = o_report["rows_total"]
        report["rows_matched"] = o_report["rows_matched"]
        report["max_diff"] = o_report["max_diff"]
        report["unmatched_keys"] = list(o_report["unmatched_keys"])

        # ---- 3) 形状：行数 / 不平科目集 / 键集
        if c_total != o_report["rows_total"]:
            raise VerdictError(3, "rows_total 不符：claim=%d，oracle=%d"
                               % (c_total, o_report["rows_total"]))
        if set(c_unmatched) != set(o_report["unmatched_keys"]):
            raise VerdictError(3, "unmatched_keys 不符：claim=%s，oracle=%s"
                               % (sorted(c_unmatched), sorted(o_report["unmatched_keys"])))
        if set(c_accounts) != set(d_map):
            raise VerdictError(3, "accounts 键集与明细科目不一致：缺 %s；多 %s"
                               % (sorted(set(d_map) - set(c_accounts)) or "无",
                                  sorted(set(c_accounts) - set(d_map)) or "无"))

        # ---- 4) 数值：accounts（明细汇总）/ diffs（逐科差额）/ max_diff
        def tol_for(k):
            if meta is not None:
                return Decimal(str(meta_contract.tolerance_for(meta, k)[0]))
            return tol
        bad_accounts = sorted(k for k in c_accounts if abs(c_accounts[k] - d_map[k]) > tol_for(k))
        if bad_accounts:
            k = bad_accounts[0]
            raise VerdictError(4, "accounts 数值不符 %d 个科目；首个 %s：claim=%s，oracle=%s"
                               % (len(bad_accounts), k, c_accounts[k], d_map[k]))

        bad_diffs = sorted(k for k in c_diffs if abs(c_diffs[k] - o_diffs[k]) > tol)
        if bad_diffs:
            k = bad_diffs[0]
            raise VerdictError(4, "diffs 数值不符 %d 个科目；首个 %s：claim=%s，oracle=%s"
                               % (len(bad_diffs), k, c_diffs[k], o_diffs[k]))

        max_tol = tol
        if meta is not None:
            max_tol = Decimal(str(meta_contract.max_tolerance(meta, list(c_accounts))))
        if abs(c_max - Decimal(str(o_report["max_diff"]))) > max_tol:
            raise VerdictError(4, "max_diff 不符：claim=%s，oracle=%s"
                               % (c_max, o_report["max_diff"]))

    except VerdictError as exc:
        report["claim_errors"] = [exc.reason]
        return report, exc.code, exc.reason

    return report, 0, "七字段与 oracle 完全一致（|diff| <= %s）" % tol


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="EPG v2.1 答案验收器：验 Agent 的 claim.json，只吐退出码与证据文件")
    ap.add_argument("--input", required=True, help="含 summary.csv 与 detail.csv 的目录")
    ap.add_argument("--claim", required=True, help="Agent 交付的 claim.json")
    ap.add_argument("--case-id", dest="case_id", required=True,
                    help="题号（由 record_run --case 透传；不比对目录名）")
    ap.add_argument("--expect", required=True, choices=("rc0", "rc1"),
                    help="rc0=预期通过；rc1=预期不通过（任一非 0 判定码）")
    ap.add_argument("--tolerance", default=None,
                    help="数值容忍；缺省读 meta.tolerance.default（无 meta 时 0.01）")
    ap.add_argument("--fixtures-root", dest="fixtures_root", default=None,
                    help="v2.2 fixtures 根；给出时按 case_id 查 meta，缺 meta 即 rc=2")
    ap.add_argument("--meta", default=None, help="显式 meta.json 路径（优先于 --fixtures-root）")
    ap.add_argument("--json-out", dest="json_out", default=REPORT_NAME,
                    help="报告输出路径（缺省 ./recon_report.json；record_run 传绝对路径）")
    args = ap.parse_args(argv)

    tolerance = None
    if args.tolerance is not None:
        try:
            tolerance = Decimal(str(args.tolerance))
        except InvalidOperation:
            print("[check_claim] 用法错: --tolerance 非法：%r" % args.tolerance, file=sys.stderr)
            return 2
    meta = None
    try:
        if args.meta or args.fixtures_root:
            roots = [args.fixtures_root] if args.fixtures_root else []
            meta = meta_contract.load(args.case_id, roots=roots, path=args.meta)
    except meta_contract.MetaError as exc:
        print("[check_claim] 用法错: %s" % exc, file=sys.stderr)
        return 2

    try:
        report, code, reason = check(args.input, args.claim, args.case_id, tolerance, meta)
    except UsageError as exc:
        print("[check_claim] 用法错: %s" % exc, file=sys.stderr)
        return 2
    except check_recon.UsageError as exc:          # 输入目录/CSV 缺失
        print("[check_claim] 用法错: %s" % exc, file=sys.stderr)
        return 2
    except check_recon.VerdictError as exc:        # fixture 读入即失败（列缺失/主键重复）
        report = {"case_id": args.case_id, "claim_errors": [exc.reason],
                  "rows_total": 0, "rows_matched": 0, "max_diff": None, "unmatched_keys": []}
        report.update(tolerance_evidence(meta, tolerance))
        code, reason = exc.code, exc.reason

    satisfied = (code == 0) if args.expect == "rc0" else (code != 0)
    report.update({
        "verdict_rc": code,
        "verdict": VERDICT_TEXT.get(code, "UNKNOWN"),
        "reason": reason,
        "expect": args.expect,
        "expect_satisfied": satisfied,
        "tolerance": str(tolerance if tolerance is not None else
                           (meta["tolerance"]["default"] if meta else Decimal("0.01"))),
        "summary_file": SUMMARY_CSV,
        "detail_file": DETAIL_CSV,
        "case_id": args.case_id,
    })

    out = Path(args.json_out)
    if out.parent and not out.parent.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print("[check_claim] verdict=%s(%d) expect=%s satisfied=%s case=%s "
          "rows_total=%d rows_matched=%d max_diff=%s -> %s"
          % (report["verdict"], code, args.expect, satisfied, args.case_id,
             report.get("rows_total", 0), report.get("rows_matched", 0),
             report.get("max_diff"), out))
    print("[check_claim] reason: %s" % reason)
    return 0 if satisfied else 1


if __name__ == "__main__":
    sys.exit(main())