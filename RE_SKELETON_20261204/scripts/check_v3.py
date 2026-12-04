#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Independent re-computation of the V3 coverage map from CSV.

Reads CONTRACT_COVERAGE_V3.csv, not the generator's in-memory data.
"""
from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "CONTRACT_COVERAGE_V3.csv"
OUT = ROOT / "CONTRACT_SELFCHECK_V3_INDEPENDENT.json"


def norm(s: str) -> str:
    return re.sub(r"\d+", "#", s)


def main() -> int:
    rows = list(csv.DictReader(CSV.open(encoding="utf-8")))
    groups = defaultdict(list)
    for r in rows:
        groups[r["contract_id"]].append(r)

    result = {"source": CSV.name, "contracts": {}, "assertions": {}}
    for cid, rs in groups.items():
        qs = [r["question"] for r in rs]
        tables = [r["table"] for r in rs]
        fields = [tuple(r["fields"].split(";")) for r in rs]
        codes = [tuple(sorted(r["error_codes"].split(";"))) for r in rs]
        nums = [r["numbers"] for r in rs]
        sigs = [
            norm("|".join([r["table"], *r["fields"].split(";"), *r["error_codes"].split(";")]))
            for r in rs
        ]
        result["contracts"][cid] = {
            "questions": qs,
            "coverage_count": len(qs),
            "unique_tables": len(set(tables)) == len(tables),
            "unique_field_sets": len(set(fields)) == len(fields),
            "unique_code_sets": len(set(codes)) == len(codes),
            "unique_name_signatures": len(set(sigs)) == len(sigs),
            "unique_numbers": len(set(nums)) == len(nums),
            "numbers": nums,
        }

    covered = sorted({r["question"] for r in rows})
    result["coverage_questions"] = covered
    result["assertions"]["R_a_ge_3"] = all(v["coverage_count"] >= 3 for v in result["contracts"].values())
    result["assertions"]["R_c_names"] = all(
        v["unique_tables"] and v["unique_field_sets"] and v["unique_code_sets"] and v["unique_name_signatures"]
        for v in result["contracts"].values()
    )
    result["assertions"]["r_c_numbers_unique_per_contract"] = all(
        v["unique_numbers"] for v in result["contracts"].values()
    )
    result["assertions"]["coverage_ge_5"] = len(covered) >= 5
    result["assertions"]["coverage_all_8"] = covered == [f"Q{i:02d}" for i in range(1, 9)]
    result["assertions"]["all_true"] = all(result["assertions"].values())
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    for cid, v in result["contracts"].items():
        print(f"{cid}: coverage={v['coverage_count']} questions={','.join(v['questions'])}")
        print(
            "  unique(tables/fields/codes/signatures/numbers)="
            f"{v['unique_tables']}/{v['unique_field_sets']}/{v['unique_code_sets']}/"
            f"{v['unique_name_signatures']}/{v['unique_numbers']}"
        )
        for n in v["numbers"]:
            print(f"  numbers: {n}")
    for k, v in result["assertions"].items():
        print(f"{k}={v}")
    return 0 if result["assertions"]["all_true"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
