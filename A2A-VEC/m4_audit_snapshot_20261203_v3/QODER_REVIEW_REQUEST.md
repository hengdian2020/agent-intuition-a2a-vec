# Qoder 复审请求（v3）

## 复审对象

- 快照：`m4_audit_snapshot_20261203_v3/`
- 入口：`snapshot/`（**必须先进入此目录**）
- 命令：`python3 a2a_vec/tests/run_tests.py`
- 预期：`Ran 78 tests ... OK`，`TEST_EXIT_CODE=0`

## 请重点复核

1. **C1 不被新增测试污染**：`c1/TEST_MAP.md` 的 24/24 是否仍成立；新增 7 条是否都只落在 C2–C4，未改写 C1 的 24 条断言。
2. **C2 30 对边界**：`C2_THRESHOLD_TRACE.json` 中 29 对是否仍 `graduation_eligible=false`，30 对是否只通过域/类子门；缺失 domain/class 是否不被伪造成 `UNKNOWN`。
3. **C2 None 口径**：`zero_denominator_policy` 是否准确表达“overall 由 pooled 重算、层内 None 不插补、只有 overall None 阻断”，且没有把 E9-DC-01 当 M1 分层出处。
4. **C3 真 router**：`C3_ROUTER_RECEIPT.json` 是否能从 `snapshot/` 复算出内部 `receipt_sha256`，`ledger.chain_ok` 是否为真，第二次 `IDEMPOTENT_OK` 且 `delta=0`。
5. **C4 根信任**：`BASELINE_ANCHOR.json` + `integrity.py::BASELINE_ANCHOR_SHA256` 是否构成锁外锚；只改锁并同步改 manifest 是否仍抛 `BASELINE_LOCK_SHA256_MISMATCH`；`read_bytes_stable` 的前后 stat 是否足以覆盖声明的 TOCTOU 口径。
6. **B1 边界**：B1 的 `P01→P09` 仍待人工裁定；若裁定为不构成可复用目标，B2 不建 `lemma_lib/`。

## 不要误读

- `c1/GAPS.md` 是 C1 时点历史件，其中 C2–C4 `NOT_CLOSED` 不代表 v3。
- C3 的“DEDUP cap”是 `min(candidate, merge)` 语义，不是把 `r_lsh` 全局改小；C3 不重跑 Lean 实验。
- 本快照不包含 EPG pilot、Lean 数学实验或 `run_authorized` 开启证据。
