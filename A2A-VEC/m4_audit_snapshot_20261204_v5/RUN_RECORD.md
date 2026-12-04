# v5 运行记录

## canonical 84

| 字段 | 值 |
|---|---|
| command | `cd <v5>/snapshot && python3 a2a_vec/tests/run_tests.py` |
| timestamp (UTC) | `2026-12-04T01:42:35Z` |
| tests | **84** = v4.1 的 80 + `test_m4_hg4.py` 4 条 |
| result | `Ran 84 tests in 0.112s` / `OK` |
| exit_code | 0 |
| stdout 原文 | `evidence/M4_HG4_TESTS_84.log` |
| log sha256 | `0c459e523b3e8a6ef6a52d1aff471a23a4e0d4737b75d89a34de7f6cd6e57c29` |
| exit file | `evidence/M4_HG4_TESTS_84.exit_code`（`9a271f2a…86aa`） |

## v4.1 的 80 基线（唯一一次，另钉）

| 字段 | 值 |
|---|---|
| command | `cd <v4.1>/snapshot && python3 a2a_vec/tests/run_tests.py` |
| timestamp (UTC) | `2026-12-04T01:41:11Z` |
| result | `Ran 80 tests in 0.117s` / `OK` |
| exit_code | 0 |
| stdout 原文 | `evidence/M4_BASELINE_80_ONCE.log` |
| log sha256 | `4b0b9220af43e2bc8041fc70d79e1cc662da694d7c90892fb8aea981ba7ee365` |

## 计数口径

- 不是“80 当 84”：80 是在 v4.1 源码上单独跑的；84 是在 v5 源码上跑的。
- `test_m3.py`、`records/EVAL_RECORDS.jsonl`、`receipts/C2_C3_C4_V4_RECEIPT.md` 与 v4.1 逐字相同；未删除、合并或重命名任何既有测试。
- M4 计数规则：**80 + N，只增不减**。
