#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Step 1 builder for the replacement skeleton: CONVENTIONS_V2 + coverage map.

Only 2.1 + 2.2. It does not create cards, question prompts, tests, or run any arm.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_CONV = ROOT / "CONVENTIONS_V3.md"
OUT_CSV = ROOT / "CONTRACT_COVERAGE_V3.csv"
OUT_MD = ROOT / "CONTRACT_COVERAGE_V3.md"
OUT_JSON = ROOT / "CONTRACT_SELFCHECK_V3.json"


def carrier(q, table, key, fields, numbers, codes):
    return {
        "q": q,
        "table": table,
        "key": key,
        "fields": fields,
        "numbers": numbers,
        "codes": dict(codes),
    }


CONTRACTS = [
    {
        "id": "RC-01",
        "name": "奇数戳上限先检 · 重复复用",
        "card": "PC-01R",
        "shape": (
            "同一业务键重复提交时，先读取独立的尝试计数器并检查固定上限，"
            "再查该键是否已有行。未达上限：计数器原子加一，以“新计数×2+1”生成奇数戳；"
            "已有行则返回该行并回写奇数戳，无行则新建。已达上限：不查重，"
            "抛上限错误并回写上一奇数戳。若先查重后查上限：抛顺序错误且不回写。"
            "既有行戳不等于“当前计数×2+1”：抛戳错误且不新增行。"
        ),
        "trigger": (
            "同一业务键在传输中断后再次进入；第一次写入已完成或已部分完成。"
            "实现必须先判断尝试上限，再判断是否重复。"
        ),
        "order": [
            ("1", "读取计数 `c`；若 `c >= limit`：抛 `E_LIMIT`，写 `last = 2*limit-1`，结束；不得查重。"),
            ("2", "按业务键查询已有行。"),
            ("3", "已有行：若 `stamp != 2*c+1`，抛 `E_STAMP`，不新增；否则 `c' = c+1`，写 `stamp' = 2*c'+1`，返回既有行。"),
            ("4", "无行：`c' = c+1`，写 `stamp' = 2*c'+1`，插入新行。"),
            ("5", "顺序颠倒：若先执行第 2 步再执行第 1 步，抛 `E_ORDER`；`last` 与既有行均不得改写。"),
        ],
        "reversed": "先查重、后查上限 ⇒ `E_ORDER`；不写 `last`，不改既有行。",
        "coverage": ["Q01", "Q03", "Q07"],
        "rows": [
            carrier(
                "Q01",
                "svc_core.retry_register",
                "retry_key",
                ["attempt_ordinal", "stamp_value", "last_stamp"],
                "limit=3; stamp=2*(attempt_ordinal+1)+1; last=2*3-1",
                [
                    ("RetryCeiling_3117", "E_LIMIT"),
                    ("RetryOrder_3118", "E_ORDER"),
                    ("RetryStamp_3119", "E_STAMP"),
                ],
            ),
            carrier(
                "Q03",
                "svc_batch.replay_guard",
                "replay_key",
                ["try_serial", "ticket_stamp", "terminal_stamp"],
                "limit=2; stamp=2*(try_serial+1)+1; last=2*2-1",
                [
                    ("SerialCeiling_4802", "E_LIMIT"),
                    ("SerialOrder_4803", "E_ORDER"),
                    ("SerialStamp_4804", "E_STAMP"),
                ],
            ),
            carrier(
                "Q07",
                "svc_edge.admission_counter",
                "admission_key",
                ["hop_ordinal", "claim_stamp", "last_hop_stamp"],
                "limit=5; stamp=2*(hop_ordinal+1)+1; last=2*5-1",
                [
                    ("HopCeiling_5934", "E_LIMIT"),
                    ("HopOrder_5935", "E_ORDER"),
                    ("HopStamp_5936", "E_STAMP"),
                ],
            ),
        ],
    },
    {
        "id": "RC-02",
        "name": "先主后次双版本 · 模槽校验",
        "card": "PC-02R",
        "shape": (
            "进入封存状态前，先比较声明主版本与载荷主版本，再比较次版本；"
            "两边相等才按该题系数 K、模数 M 计算“槽 = (主版本×K + 次版本) % M”。槽为 0：抛零槽错误。"
            "尝试计数大于该题阈值 T 时，槽还必须等于“(尝试计数×S) % M”，否则抛漂移错误。"
            "全部通过才写槽并改状态。若先比次版本后比主版本：抛轴序错误且不写状态。"
        ),
        "trigger": (
            "封存动作同时携带声明版本对与实际载荷版本对；两对版本不一致时不得改状态。"
        ),
        "order": [
            ("1", "比较 `declared_major` 与 `payload_major`；不等：抛 `E_MAJOR`，结束。"),
            ("2", "比较 `declared_minor` 与 `payload_minor`；不等：抛 `E_MINOR`，结束。"),
            ("3", "按该题 K/M 计算 `slot = (declared_major*K + declared_minor) % M`；若 `slot == 0`：抛 `E_ZERO`，结束。"),
            ("4", "若 `try > T` 且 `slot != (try*S) % M`：抛 `E_DRIFT`，结束。"),
            ("5", "写 `slot` 与封存状态；只允许在 1–4 全通过后执行。"),
            ("6", "顺序颠倒：若先执行第 2 步再执行第 1 步，抛 `E_AXIS`；不写槽、不改状态。"),
        ],
        "reversed": "先比次版本、后比主版本 ⇒ `E_AXIS`；不写槽，不改状态。",
        "coverage": ["Q02", "Q05", "Q08"],
        "rows": [
            carrier(
                "Q02",
                "svc_edge.packet_manifest",
                "packet_key",
                ["wire_major", "wire_minor", "built_major", "built_minor", "packet_phase", "packet_slot", "packet_try"],
                "K=13; M=7; T=2; S=3; slot=(major*K+minor)%M; expected=(try*S)%M",
                [
                    ("PacketMajor_6207", "E_MAJOR"),
                    ("PacketMinor_6208", "E_MINOR"),
                    ("PacketZero_6209", "E_ZERO"),
                    ("PacketDrift_6210", "E_DRIFT"),
                    ("PacketAxis_6211", "E_AXIS"),
                ],
            ),
            carrier(
                "Q05",
                "svc_batch.bundle_manifest",
                "bundle_key",
                ["bundle_major", "bundle_minor", "artifact_major", "artifact_minor", "bundle_phase", "bundle_slot", "bundle_try"],
                "K=17; M=9; T=2; S=5; slot=(major*K+minor)%M; expected=(try*S)%M",
                [
                    ("BundleMajor_7041", "E_MAJOR"),
                    ("BundleMinor_7042", "E_MINOR"),
                    ("BundleZero_7043", "E_ZERO"),
                    ("BundleDrift_7044", "E_DRIFT"),
                    ("BundleAxis_7045", "E_AXIS"),
                ],
            ),
            carrier(
                "Q08",
                "svc_batch.schema_manifest",
                "schema_key",
                ["schema_major", "schema_minor", "payload_major", "payload_minor", "schema_phase", "schema_slot", "schema_try"],
                "K=11; M=5; T=3; S=7; slot=(major*K+minor)%M; expected=(try*S)%M",
                [
                    ("SchemaMajor_8123", "E_MAJOR"),
                    ("SchemaMinor_8124", "E_MINOR"),
                    ("SchemaZero_8125", "E_ZERO"),
                    ("SchemaDrift_8126", "E_DRIFT"),
                    ("SchemaAxis_8127", "E_AXIS"),
                ],
            ),
        ],
    },
    {
        "id": "RC-03",
        "name": "倒序配额票面 · 状态后置",
        "card": "PC-03R",
        "shape": (
            "进入冻结/暂停/阻断状态前，先按业务键统计已有票面数。"
            "已达上限：抛配额错误并把配额标记写 0，状态不变。"
            "未达上限：先插票面，原因码与证据引用均非空，否则抛证据错误；"
            "票面槽 = 2×(上限 - 插入前计数) - 1；槽不大于 0 抛配额错误。"
            "票面写入成功且槽大于 0，才允许改状态。"
            "若先改状态后插票：抛顺序错误并回滚状态。"
        ),
        "trigger": (
            "冻结/暂停/阻断状态必须有一张先写的票面，且票面数量受固定上限约束。"
        ),
        "order": [
            ("1", "统计同一业务键已有票面数 `n`；若 `n >= limit`：抛 `E_QUOTA`，写 `mark=0`，状态不变，结束。"),
            ("2", "插入票面，写原因码与证据引用；任一为空：抛 `E_PROOF`，状态不变，结束。"),
            ("3", "计算 `slot = 2*(limit-n)-1`；若 `slot <= 0`：抛 `E_QUOTA`，状态不变，结束。"),
            ("4", "写 `slot`，然后把状态改为冻结/暂停/阻断。"),
            ("5", "顺序颠倒：若先改状态再插票，抛 `E_ORDER` 并回滚状态；不得留下无票面的冻结状态。"),
        ],
        "reversed": "先改状态、后插票 ⇒ `E_ORDER` 并回滚；不得留下无票面状态。",
        "coverage": ["Q04", "Q06", "Q07"],
        "rows": [
            carrier(
                "Q04",
                "svc_batch.custody_slip",
                "custody_key",
                ["freeze_code", "proof_ref", "hold_slot", "hold_mark", "job_state"],
                "limit=2; slot=2*(limit-prior_count)-1; mark=0 on quota",
                [
                    ("CustodyQuota_2419", "E_QUOTA"),
                    ("CustodyOrder_2420", "E_ORDER"),
                    ("CustodyProof_2421", "E_PROOF"),
                ],
            ),
            carrier(
                "Q06",
                "svc_core.halt_docket",
                "halt_key",
                ["stop_code", "trace_ref", "pause_slot", "halt_mark", "run_state"],
                "limit=4; slot=2*(limit-prior_count)-1; mark=0 on quota",
                [
                    ("HaltQuota_3512", "E_QUOTA"),
                    ("HaltOrder_3513", "E_ORDER"),
                    ("HaltProof_3514", "E_PROOF"),
                ],
            ),
            carrier(
                "Q07",
                "svc_edge.entry_docket",
                "entry_key",
                ["block_code", "evidence_ref", "admit_slot", "entry_mark", "edge_state"],
                "limit=3; slot=2*(limit-prior_count)-1; mark=0 on quota",
                [
                    ("EntryQuota_4621", "E_QUOTA"),
                    ("EntryOrder_4622", "E_ORDER"),
                    ("EntryProof_4623", "E_PROOF"),
                ],
            ),
        ],
    },
]


def sig(c):
    """Name-only signature; strips digits to catch number-only variants."""
    raw = "|".join([c["table"], c["key"], *c["fields"], *c["codes"].keys()])
    return re.sub(r"\d+", "#", raw)


def validate():
    result = {
        "tag": "HE-RESKELETON-20261204",
        "step": "2.1+2.2",
        "contracts": {},
        "coverage_questions": [],
        "assertions": {},
    }
    for c in CONTRACTS:
        qs = [r["q"] for r in c["rows"]]
        tables = [r["table"] for r in c["rows"]]
        fieldsets = [tuple(r["fields"]) for r in c["rows"]]
        codesets = [tuple(r["codes"].keys()) for r in c["rows"]]
        sigs = [sig(r) for r in c["rows"]]
        result["contracts"][c["id"]] = {
            "card": c["card"],
            "coverage_count": len(qs),
            "questions": qs,
            "tables": tables,
            "unique_tables": len(set(tables)) == len(tables),
            "unique_field_sets": len(set(fieldsets)) == len(fieldsets),
            "unique_code_sets": len(set(codesets)) == len(codesets),
            "unique_name_signatures": len(set(sigs)) == len(sigs),
            "unique_numbers": len({r["numbers"] for r in c["rows"]}) == len(c["rows"]),
            "components_per_carrier_min": min(1 + len(r["fields"]) + len(r["codes"]) for r in c["rows"]),
        }
    covered = sorted({r["q"] for c in CONTRACTS for r in c["rows"]})
    result["coverage_questions"] = covered
    result["assertions"]["R_a_all_contracts_ge_3"] = all(
        v["coverage_count"] >= 3 for v in result["contracts"].values()
    )
    result["assertions"]["R_c_all_name_sets_unique"] = all(
        v["unique_tables"] and v["unique_field_sets"] and v["unique_code_sets"] and v["unique_name_signatures"]
        for v in result["contracts"].values()
    )
    result["assertions"]["coverage_ge_5"] = len(covered) >= 5
    result["assertions"]["coverage_all_8"] = covered == [f"Q{i:02d}" for i in range(1, 9)]
    result["assertions"]["min_3_components_each"] = all(
        v["components_per_carrier_min"] >= 3 for v in result["contracts"].values()
    )
    result["assertions"]["r_c_numbers_unique_per_contract"] = all(
        v["unique_numbers"] for v in result["contracts"].values()
    )
    result["assertions"]["all_true"] = all(result["assertions"].values())
    return result


def write_conventions():
    lines = []
    lines += [
        "# 项目自有约定 V3（RC-02 数值各异化）",
        "",
        "> 状态：**4.1 RC-02 数值各异化 + 4.2 卡片约束**；V2 保留留证。",
        "> 本文件不改旧 `CONVENTIONS_V2.md`，也不改 `CARRIER_STEP1_M4BUDGET_20261204/repo_skeleton/CONVENTIONS.md`。",
        "> 本文件不是正式题面、不是 B 臂可读输入、不是 `pattern_lib/` 条目。",
        "",
        "## 0. 设计口径",
        "",
        "一条契约 = **一个可复用的判定形状** + **各题不同的载体**。",
        "形状只描述检查顺序、判据、算术关系、失败分支；载体提供表名、字段名、数值、错误码。",
        "同一形状覆盖 ≥3 题；同一形状在不同题中不得复用表名/字段名/错误码。",
        "",
        "旧版公开共识形态（幂等键、CQRS 投影、发布清单＋双摘要＋CAS）不进入本文件。",
        "",
        "## 0.1 V3 变更（相对 V2）",
        "",
        "- `RC-02` 三题数值串各异：Q02 `K=13/M=7/T=2/S=3`，Q05 `K=17/M=9/T=2/S=5`，Q08 `K=11/M=5/T=3/S=7`。",
        "- 新增自检断言 `r_c_numbers_unique_per_contract`；V2 及其 CSV/JSON 不覆盖、不删改。",
        "- 其余 `RC-01` / `RC-03` 的载体与区分点不变。",
        "",
        "## 1. 契约总表",
        "",
        "| 契约 | 名称 | 拟用卡 | 覆盖题 |",
        "|:--|:--|:--|:--|",
    ]
    for c in CONTRACTS:
        lines.append(f"| `{c['id']}` | {c['name']} | `{c['card']}` | {', '.join(c['coverage'])} |")
    lines += [
        "",
        "覆盖：Q01–Q08 全部 8 题；Q07 同时承载 `RC-01` 与 `RC-03`，其余题各承载 1 条。",
        "",
    ]
    lines += [
        "## 2. 契约明细",
        "",
    ]
    notes = {
        "RC-01": [
            "顺序断言：上限检查必须先于重复查询；颠倒命中 `E_ORDER`，且 `last` 与既有行均不变。",
            "数值断言：未达上限时新戳必须精确等于 `2*(c+1)+1`；达上限时 `last` 必须精确等于 `2*limit-1`。",
            "错误码断言：上限、顺序、戳错误分别精确命中对应错误码，不接受通用异常。",
            "写入断言：上限分支只写 `last`；顺序颠倒分支不写；戳错误分支不新增行。",
        ],
        "RC-02": [
            "顺序断言：主版本比较必须先于次版本；颠倒命中 `E_AXIS`，且不写槽、不改状态。",
            "数值断言：`slot` 必须精确等于 `(major*K+minor)%M`；`try>T` 时还必须等于 `(try*S)%M`。",
            "错误码断言：主版本、次版本、零槽、漂移、轴序分别精确命中对应错误码。",
            "写入断言：任一失败分支均不写槽、不改状态；成功分支才写槽并封存。",
        ],
        "RC-03": [
            "顺序断言：配额检查必须先于票面与状态；状态先于票面时命中 `E_ORDER` 并回滚。",
            "数值断言：`slot` 必须精确等于 `2*(limit-prior_count)-1`；达上限时 `mark` 必须精确为 0。",
            "错误码断言：配额、顺序、证据分别精确命中对应错误码。",
            "写入断言：配额失败只写 `mark`；证据失败不写状态；成功分支先插票、后改状态。",
        ],
    }
    for idx, c in enumerate(CONTRACTS, start=1):
        lines += [
            f"### 2.{idx} `{c['id']}` {c['name']}",
            "",
            "#### 判定形状（脱专有名词）",
            "",
            c["shape"],
            "",
            "#### 触发条件",
            "",
            c["trigger"],
            "",
            "#### 执行顺序（先/后与颠倒语义）",
            "",
            "| 步骤 | 动作与判据 |",
            "|:--:|:--|",
        ]
        for n, step in c["order"]:
            lines.append(f"| {n} | {step} |")
        lines += [
            "",
            f"**颠倒后的错误**：{c['reversed']}",
            "",
            "#### 各题载体",
            "",
            "| 题 | 表名 | 业务键 | 字段名 | 数值/算术 | 错误码 |",
            "|:--|:--|:--|:--|:--|:--|",
        ]
        for r in c["rows"]:
            codes = "; ".join(f"`{k}`" for k in r["codes"])
            fields = ", ".join(f"`{x}`" for x in r["fields"])
            lines.append(
                f"| {r['q']} | `{r['table']}` | `{r['key']}` | {fields} | {r['numbers']} | {codes} |"
            )
        lines += [
            "",
            f"**覆盖题号**：{', '.join(c['coverage'])}（{len(c['coverage'])} 题，满足 R-a ≥3）。",
            "",
            "#### 顺序断言与边界",
            "",
        ] + [f"- {x}" for x in notes[c["id"]]] + [
            "",
        ]
    lines += [
        "## 3. 覆盖矩阵自检（摘要）",
        "",
        "| 契约 | 题数 | 覆盖题 | 表名唯一 | 字段集唯一 | 错误码集唯一 |",
        "|:--|--:|:--|:--|:--|:--|",
    ]
    for c in CONTRACTS:
        n = len(c["rows"])
        tables = len({r["table"] for r in c["rows"]}) == n
        fields = len({tuple(r["fields"]) for r in c["rows"]}) == n
        codes = len({tuple(r["codes"].keys()) for r in c["rows"]}) == n
        lines.append(
            f"| `{c['id']}` | {n} | {', '.join(c['coverage'])} | {'PASS' if tables else 'FAIL'} | {'PASS' if fields else 'FAIL'} | {'PASS' if codes else 'FAIL'} |"
        )
    lines += [
        "",
        "## 4. 本步明确未做",
        "",
        "- 未写 `2.3` 双检索式清单；未替审计方预填检索结果。",
        "- 未重做三张卡、未改题面、未改断言、未改测试。",
        "- 未跑 B 臂，未进 C 臂，未建 `pattern_lib/`，未碰正式题库/holdout/candidate/golden_v22/生产台账/RUN.lock。",
        "",
        "## 5. 待审计方判定",
        "",
        "审计方按 `2.3` 的两条检索式独立执行：字面式 + 语义骨架式；两次都零命中才通过。",
        "若骨架式出现语义命中，本文件对应契约作废，不进入卡片/题面/断言。",
        "",
    ]
    OUT_CONV.write_text("\n".join(lines), encoding="utf-8")


def write_csv():
    fields = [
        "contract_id",
        "shape_summary",
        "covered_questions",
        "question",
        "table",
        "fields",
        "numbers",
        "error_codes",
        "card",
    ]
    with OUT_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for c in CONTRACTS:
            for r in c["rows"]:
                w.writerow({
                    "contract_id": c["id"],
                    "shape_summary": c["shape"].replace("\n", " "),
                    "covered_questions": "/".join(c["coverage"]),
                    "question": r["q"],
                    "table": r["table"],
                    "fields": ";".join(r["fields"]),
                    "numbers": r["numbers"],
                    "error_codes": ";".join(f"{k}={v}" for k, v in r["codes"].items()),
                    "card": c["card"],
                })


def write_md():
    lines = [
        "# 契约 → 覆盖题号映射（2.2）",
        "",
        "> 每行一个“契约 × 题 × 载体”。同一契约的载体不得同名；本表由 `scripts/build_step1.py` 生成。",
        "",
        "| 契约 | 卡 | 覆盖题 | 题 | 表名 | 字段名 | 数值/算术 | 错误码 |",
        "|:--|:--|:--|:--|:--|:--|:--|:--|",
    ]
    for c in CONTRACTS:
        for r in c["rows"]:
            lines.append(
                f"| `{c['id']}` | `{c['card']}` | {', '.join(c['coverage'])} | {r['q']} | `{r['table']}` | "
                f"{', '.join(f'`{x}`' for x in r['fields'])} | {r['numbers']} | "
                f"{'; '.join(f'`{k}`' for k in r['codes'])} |"
            )
    lines += [
        "",
        "## 自检结论",
        "",
        "- R-a：`RC-01` 3 题、`RC-02` 3 题、`RC-03` 3 题。",
        "- R-c：每个契约 3 个载体的表名、字段集、错误码集均不同；去数字后的名称签名也不同。",
        "- 覆盖：Q01–Q08 全 8 题；Q07 承载 2 条，其余 7 题各 1 条。",
        "- 每条载体至少 3 个专有成分（表名 + 字段 + 错误码）。",
        "",
        "机器可读结果见 `CONTRACT_SELFCHECK.json`；stdout 见 `evidence/STEP1_CHECK.stdout`。",
        "",
    ]
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")


def main():
    write_conventions()
    write_csv()
    write_md()
    res = validate()
    OUT_JSON.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for cid, v in res["contracts"].items():
        print(
            f"{cid}: coverage={v['coverage_count']} questions={','.join(v['questions'])} "
            f"unique(tables/fields/codes/signatures)="
            f"{v['unique_tables']}/{v['unique_field_sets']}/{v['unique_code_sets']}/{v['unique_name_signatures']}"
        )
    print("covered=" + ",".join(res["coverage_questions"]))
    for k, v in res["assertions"].items():
        print(f"{k}={v}")
    if not res["assertions"]["all_true"]:
        raise SystemExit(1)
    for p in [OUT_CONV, OUT_CSV, OUT_MD, OUT_JSON]:
        print(f"WROTE {p.name} {p.stat().st_size} bytes")


if __name__ == "__main__":
    main()
