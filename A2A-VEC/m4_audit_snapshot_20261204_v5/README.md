# A2A-VEC v5 快照（M4 开工前置 · 载体无关部分）

v5 在 v4.1 FINAL 信任根之上，只做 M4 开工前置中与载体无关的部分：加载器接线与负例（M4-HG-4）、真实题池三方对账机制（M4-HG-5）、C1 归集与 80 基线复核。**不选载体、不造 Lean 题库、不造真实题池、不宣布 M4 开工。**

## 状态

| 项 | 值 |
|---|---|
| 基线 | v4.1 `FINAL_TRUST_ROOT` sha256 `58ffcf66…e186`；测试 80 |
| v5 测试 | **84** = 80 + 4（`test_m4_hg4.py`；`test_m3.py` 未改） |
| C2 | `CLOSED`；边界句：**结构夹具与记录完整性闭合，不含运行期篡改报警。** |
| C5 | `CLOSED` |
| M4-HG-4 | `REGISTERED`（实现并留证；不表示 M4 已完成） |
| M4-HG-5 | `REGISTERED`（机制就位；真实题池未引入） |
| M4 开工 | `NOT_OPEN`（D 组载体相关项待何工批载体后另派） |

## 结构

- `snapshot/a2a_vec/`：源码；新增 `m3/record_loader.py` 与 `tests/test_m4_hg4.py`。
- `records/EVAL_RECORDS.jsonl`：v4.1 的 80 条结构夹具，未改。
- `records/PAIRS_FIXTURE_80.jsonl`：审计专用件，**永久禁止作为 eval 输入或题面分发**。
- `evidence/`：84/84 测试、80/80 基线、HG-4 双变异、HG-5 自检与失败分支日志。
- `receipts/`：M4 任务卡（载体无关）、HG-4/HG-5 回执、HG-2 C1 归集、HG-5 用法。
- `c1/`：C1 历史件，未改。

## 入口

```bash
cd <v5>/snapshot
python3 a2a_vec/tests/run_tests.py          # 84/84
```

## 关键 sha

见 `SOURCE_HASHES.md`（脚本实算）；总回执见 `receipts/M4_HG4_HG5_RECEIPT_20261204.md`。
