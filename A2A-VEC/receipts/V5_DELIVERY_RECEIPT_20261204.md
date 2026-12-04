# A2A-VEC v5 交付回执（M4 开工前置 · 载体无关）

| 字段 | 值 |
|---|---|
| 性质 | 外层交付回执；**append-only 新件** |
| 日期 | 2026-12-04 |
| v4.1 FINAL 信任根 | `58ffcf6692e6236607a27ca440d1ff59d7e2a4cfd1cd5265854824aa326ee186`（size 148676） |
| v5 zip | `M4_AUDIT_SNAPSHOT_v5_20261204.zip` |
| v5 zip sha256 | `e850e03d14ef717d2486380c2a0bd358c07ce87e2fb0465593d6f5859f154ac0` |
| v5 zip size | 179197 bytes |
| MANIFEST 条目 | **86**（内容文件 87 = 86 + `MANIFEST.sha256`；zip 87 entries） |
| v5 测试 | **84/84**（80 + 4；`test_m3.py` 未改） |
| 80 基线 | v4.1 上单独 `80/80`，`2026-12-04T01:41:11Z` |
| C2 | `CLOSED`；**C2 闭合边界：结构夹具与记录完整性闭合，不含运行期篡改报警。** |
| C5 | `CLOSED` |
| M4-HG-4 | `REGISTERED`（实现并留证；不表示 M4 已完成） |
| M4-HG-5 | `REGISTERED`（机制就位；真实题池未引入） |
| M4 开工 | **`NOT_OPEN`**（D 组载体相关项待何工批载体后另派） |
| 交付状态 | `READY_FOR_AUDITOR_REPRODUCTION`；FINAL 信任根由审计方实测后登记 |

## 1. 交付物

| # | 文件 | sha256 |
|---:|---|---|
| 1 | `M4_AUDIT_SNAPSHOT_v5_20261204.zip` | `e850e03d14ef717d2486380c2a0bd358c07ce87e2fb0465593d6f5859f154ac0` |
| 2 | v5 内 `receipts/M4_HG4_HG5_RECEIPT_20261204.md` | `6f748bdd03a6dbd0f6a8cf82e260a853d8504abc4879550bb63471c67c2b4a9e` |
| 3 | v5 内 `receipts/M4_TASK_CARD_CARRIER_AGNOSTIC.md` | `37306853ee32ff7c0ea6b206980d31ee5d2664ef5945be419fce41fa00429183` |
| 4 | v5 内 `GAPS.md` | `4ab2f330b2e5add2f1b64ef69e86dbdf4d02e828f9e78e824d8b31156d4e2c30` |
| 5 | v5 内 `MANIFEST.sha256` | `0486ad361a5c13080fe6dcf139ff39d9d15391156a74a8650514920e8068d997` |
| 6 | 外层 fresh-unpack 复核日志 | `38737d239207b21bd04925272c38eea5e0c4fc745d0fa83c367eaf4511609656` |
| 7 | EPG 附加任务 E append-only 回执（另线） | `5308f8c761e60f6188f0812adb9612d2c73d16b62da2c4676afb5454e3c04707` |

## 2. fresh-unpack 复核（实测）

- `unzip` 后 `MANIFEST`：**86/86**，`bad=0`。
- `snapshot/a2a_vec/tests/run_tests.py`：**84/84 OK**，rc=0。
- `evidence/PAIR_SHA_RECON.py`：`80/80`、`[]`，rc=0。
- `evidence/PAIR_SHA_RECALC_80.py`：`80/80`、`[]`，rc=0。
- 未改动三件在 fresh-unpack 中 sha 与 v4.1 相同：
  - `test_m3.py` = `38fbb3d5…814e`
  - `records/EVAL_RECORDS.jsonl` = `2b11e29b…3104`
  - `receipts/C2_C3_C4_V4_RECEIPT.md` = `1f0274ae…e36e`
- 完整 stdout 原文：`M4_V5_FRESH_UNPACK.log`（sha256 `38737d239207b21bd04925272c38eea5e0c4fc745d0fa83c367eaf4511609656`）。

## 3. M4-HG-4 / HG-5 摘要

- **HG-4**：新增唯一执行侧加载入口 `snapshot/a2a_vec/m3/record_loader.py`，在构造 `EvalRecord` 前调用 `verify_pair_sha256()`（`:100`），并拒绝缺 sha、字段篡改、fixture 误作 eval 输入。新增 4 条具名用例；双变异两轮 stdout 见 v5 `evidence/HG4_DOUBLE_MUTATION.log`。`test_m3.py` 未改，测试 80 → 84。
- **HG-5**：`evidence/PAIR_SHA_RECON.py` 已参数化（records / pairs / rule / fields），输出格式与退出码保持；80 行自检 `80/80`、`[]`。真实题池未引入，**未做真实题池对账**；真实 records 引入后、任何 eval 前必须重跑并留 0 不一致、0 空字段 stdout。

## 4. 未改动声明

- v4.1 的 `receipts/C2_C3_C4_V4_RECEIPT.md`、`records/EVAL_RECORDS.jsonl`、`snapshot/a2a_vec/tests/test_m3.py` 均逐字未改（sha 见 §2）。
- 既有 80 条测试没有删除、合并、重命名；v5 只新增 4 条。
- 未选择载体、未造 Lean 新题库、未造真实题池、未宣布 M4 开工。
- C2 边界句未改写、未废止。

## 5. 附加任务 E（EPG）

另线 append-only 回执：`/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/EPG_TASK_E_APPEND_ONLY_20261204.md`。

- 原句保留；更正句：**“除 `EPG_API_KEY` 外，全部链路段已实证不阻断；holdout 误投已修复并有回归用例。”**
- 48/48 默认命令 `--pool dev`；显式 holdout 4/4；EPG 全套 322 条通过；0 次生产台账写入；生产锁未变。
- `EPG_API_KEY` 仍未注入；真实状态 `BLOCKED_PENDING_EPG_API_KEY`。

## 6. 信任根

v5 zip sha `e850e03d14ef717d2486380c2a0bd358c07ce87e2fb0465593d6f5859f154ac0` 是**审计方实测/登记前**的值；本回执不自宣 FINAL。v4.1 `58ffcf66…e186` 为输入基线；v4 旧根 `dd40ed43…252309` 保留为 `V4_AUDIT_BASELINE`（非 FINAL）。
