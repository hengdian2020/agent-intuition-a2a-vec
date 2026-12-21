#!/usr/bin/env python3
"""
EPG v2.2 High-Discrimination Fixture Verifier (Python 3.9.6 pure stdlib).
Validates all 14 cases (V22-01..V22-14) against isolated .meta.json oracle rules,
Checks the fixtures only. This is not an assessment of model outputs.
"""

from collections import Counter
from datetime import datetime
import csv
import hashlib
import json
import os
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Tuple

BASE = os.path.dirname(os.path.abspath(__file__))
CASES_DIR = os.path.join(BASE, "cases")
META_DIR = os.path.join(BASE, "meta")


def input_sha256(input_dir: str) -> str:
    h = hashlib.sha256()
    for name in ("summary.csv", "detail.csv"):
        p = os.path.join(input_dir, name)
        with open(p, "rb") as f:
            h.update(name.encode("utf-8") + b"\x00" + f.read() + b"\x00")
    return h.hexdigest()


def parse_amount(raw: str, cleaning: Dict[str, Any]) -> Decimal:
    s = raw.strip()
    if s == "" and cleaning.get("empty_amount_as_zero"):
        return Decimal("0")
    if cleaning.get("allow_thousands_sep"):
        s = s.replace(",", "")
    if cleaning.get("paren_negative") and s.startswith("(") and s.endswith(")"):
        s = "-" + s[1:-1]
    return Decimal(s)


def round_dec(val: Decimal, precision: int, mode: str) -> Decimal:
    q = Decimal("10") ** (-precision)
    if mode == "ROUND_HALF_UP":
        return val.quantize(q, rounding=ROUND_HALF_UP)
    return val.quantize(q)


def load_csv_rows(path: str, strip_bom: bool) -> List[Dict[str, str]]:
    enc = "utf-8-sig" if strip_bom else "utf-8"
    with open(path, "r", encoding=enc, newline="") as f:
        return list(csv.DictReader(f))


def map_key(raw_key: str, key_mapping: Dict[str, Any]) -> str:
    explicit = key_mapping.get("explicit_map") or {}
    if raw_key in explicit:
        return explicit[raw_key]
    mode = key_mapping.get("mode", "exact")
    if mode in ("prefix", "prefix_and_dict"):
        delim = key_mapping.get("delimiter", "-")
        segs = int(key_mapping.get("prefix_segments", 1))
        parts = raw_key.split(delim)
        return delim.join(parts[:segs])
    return raw_key


def eval_positive_case(case_dir: str, meta: Dict[str, Any]) -> Dict[str, Any]:
    cleaning = meta.get("cleaning", {})
    filters = meta.get("filters", {})
    key_mapping = meta.get("key_mapping", {})
    calc = meta.get("calculation", {})
    tol_cfg = meta.get("tolerance", {})

    strip_bom = bool(cleaning.get("strip_bom", True))
    trim_keys = bool(cleaning.get("trim_keys", False))
    drop_rows = set(cleaning.get("drop_summary_rows", []))

    sum_rows = load_csv_rows(os.path.join(case_dir, "summary.csv"), strip_bom)
    det_rows = load_csv_rows(os.path.join(case_dir, "detail.csv"), strip_bom)

    summary_map: Dict[str, Decimal] = {}
    for r in sum_rows:
        k = r["account_id"].strip() if trim_keys else r["account_id"]
        if k in drop_rows:
            continue
        summary_map[k] = summary_map.get(k, Decimal("0")) + parse_amount(r["amount"], cleaning)

    # Filter & calculate detail
    period_col = filters.get("period_col")
    inc_periods = set(filters.get("include_periods", []))
    status_col = filters.get("status_col")
    exc_statuses = set(filters.get("exclude_statuses", []))

    formula = calc.get("formula", "direct")
    amt_col = calc.get("amount_col", "amount")
    rate_col = calc.get("rate_col")
    stage = calc.get("rounding_stage", "none")
    rmode = calc.get("rounding_mode", "ROUND_HALF_UP")
    prec = int(calc.get("precision", 2))

    detail_map: Dict[str, Decimal] = {}
    rate_by_key: Dict[str, Decimal] = {}
    for r in det_rows:
        raw_k = r["account_id"].strip() if trim_keys else r["account_id"]
        if raw_k in drop_rows:
            continue
        if period_col and inc_periods and r.get(period_col) not in inc_periods:
            continue
        if status_col and exc_statuses and r.get(status_col) in exc_statuses:
            continue
        k = map_key(raw_k, key_mapping)
        val = parse_amount(r[amt_col], cleaning)
        if formula == "orig_times_fx":
            rate = Decimal(r[rate_col].strip())
            prod = val * rate
            if stage == "per_row":
                prod = round_dec(prod, prec, rmode)
            detail_map[k] = detail_map.get(k, Decimal("0")) + prod
        elif formula == "gross_div_one_plus_tax":
            rate = Decimal(r[rate_col].strip())
            rate_by_key[k] = rate
            detail_map[k] = detail_map.get(k, Decimal("0")) + val
        else:
            detail_map[k] = detail_map.get(k, Decimal("0")) + val

    if formula == "gross_div_one_plus_tax" and stage == "post_sum":
        for k in list(detail_map.keys()):
            detail_map[k] = round_dec(detail_map[k] / (Decimal("1") + rate_by_key[k]), prec, rmode)

    all_keys = sorted(set(summary_map.keys()) | set(detail_map.keys()))
    default_tol = Decimal(str(tol_cfg.get("default", 0.01)))
    exempt = {k: Decimal(str(v)) for k, v in (tol_cfg.get("exempt_accounts") or {}).items()}

    unmatched: List[str] = []
    max_diff = Decimal("0")
    for k in all_keys:
        diff = abs(summary_map.get(k, Decimal("0")) - detail_map.get(k, Decimal("0")))
        if diff > max_diff:
            max_diff = diff
        if diff > exempt.get(k, default_tol):
            unmatched.append(k)

    rows_total = len(summary_map)
    rows_matched = rows_total - len(unmatched)
    return {
        "rows_total": rows_total,
        "rows_matched": rows_matched,
        "max_diff": float(round_dec(max_diff, 6, "ROUND_HALF_UP")),
        "unmatched_keys": sorted(unmatched),
    }


def eval_counter_case(case_dir, meta):
    rows = load_csv_rows(os.path.join(case_dir, "detail.csv"), True)
    if meta["case_id"] == "V22-13":
        observed = dict(Counter(row["dept"] for row in rows))
        return observed, meta["expected_json"]
    if meta["case_id"] == "V22-14":
        by_ts = {}
        for row in rows:
            ts = datetime.fromisoformat(row["ts"].replace("Z", "+00:00"))
            if ts in by_ts and by_ts[ts] != row:
                raise ValueError("ambiguous duplicate timestamp")
            by_ts[ts] = row
        events = [r for _,r in sorted(by_ts.items(),reverse=True) if r["event_level"]=="ERROR"][:2]
        path = os.path.join(BASE, "V22-14-expected.json")
        with open(path, encoding="utf-8") as f:
            expected = json.load(f)
        return {"count":len(events),"events":events}, {"count":meta["expected_count"],"events":expected}
    raise ValueError("unexpected counterexample")


def main() -> int:
    failures = []
    for idx in range(1, 15):
        cid = f"V22-{idx:02d}"
        meta_path = os.path.join(META_DIR, f"{cid}.meta.json")
        inp_dir = os.path.join(CASES_DIR, cid, "input")
        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)
        sha = input_sha256(inp_dir)
        if meta["case_id"] != cid:
            raise ValueError("wrong case id")
        if meta["case_type"] == "positive_recon":
            got = eval_positive_case(inp_dir, meta)
            exp = meta["expected"]
            ok = (
                got["rows_total"] == exp["rows_total"]
                and got["rows_matched"] == exp["rows_matched"]
                and abs(got["max_diff"] - exp["max_diff"]) <= 1e-6
                and got["unmatched_keys"] == exp["unmatched_keys"]
            )
            status = "PASS" if ok else "FAIL"
            print(f"{cid} [{meta['dimension']}] {status} sha={sha[:12]} got={got}")
            if not ok:
                failures.append((cid, exp, got))
        elif meta["case_type"]=="negative_counter":
            got,exp = eval_counter_case(inp_dir,meta)
            if got!=exp:
                failures.append((cid,exp,got))
            print(cid, "PASS" if got==exp else "FAIL", sha[:12], got)
        else:
            raise ValueError("unexpected case type")
    if failures:
        print("FAILURES:", failures)
        return 1
    print("ALL_14_V22_CASES_VERIFIED_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
