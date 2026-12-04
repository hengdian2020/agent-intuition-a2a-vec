# A2A-VEC v5 · M4 开工前置履行回执（载体无关部分）

| 字段 | 值 |
|---|---|
| 回执性质 | **append-only 新件**；不替换 `receipts/C2_C3_C4_V4_RECEIPT.md`、`receipts/C2_C3_C4_V4_1_APPENDIX_20261204.md` |
| 派工 | `HE-M4-PRECONDITION-20261204` |
| 日期 | 2026-12-04 |
| v4.1 FINAL 信任根 | `58ffcf6692e6236607a27ca440d1ff59d7e2a4cfd1cd5265854824aa326ee186`（size 148676） |
| 本包状态 | `M4_PRECONDITION_DONE_CARRIER_AGNOSTIC`；**M4 未开工** |
| C2 | `CLOSED`；**C2 闭合边界：结构夹具与记录完整性闭合，不含运行期篡改报警。** |
| C5 | `CLOSED`（Qoder v4.1 终审） |
| 测试 | v5 **84/84** = v4.1 的 80 + 4；`test_m3.py` 未改 |
| 真实题池 | **未引入**；HG-5 只登记机制，不声称真实题池对账通过 |
| EPG 附加任务 E | 另件 `EPG_TASK_E_APPEND_ONLY_20261204.md`；本轮未注入 `EPG_API_KEY` |

## 1. 任务 A｜M4-HG-4 加载路径接线

### 1.1 真实路径定位

在 v4.1 快照上做非测试 `.py` 检索：`verify_pair_sha256` 只命中定义处（`pair_provenance.py:43`），**没有生产调用点**；`store.py`、`ledger.py`、`m2/pipeline.py` 也没有“把 records JSONL 装进 EvalRecord”的加载器。检索 stdout 原文见 `evidence/HG4_PATH_DISCOVERY.log`（sha256 `c4626020934f0bdb20dd9f12a8807ab515ee242f5f6670cd3b42687f31adc05a`）。

因此 v5 **没有把一条旧包中不存在的路径冒充为“已有接线”**；新增唯一的执行侧加载入口：

| 位置 | 内容 |
|---|---|
| `snapshot/a2a_vec/m3/record_loader.py:82-101` | `_verify_pair()`：缺 sha、sha 格式、pair/record 声明不一致、四字段缺失，最后调用 `verify_pair_sha256(pair, expected)`（`:100`）；内容篡改由 `ValueError("PAIR_SHA256_MISMATCH: ...")` 阻断 |
| `snapshot/a2a_vec/m3/record_loader.py:104-142` | `load_eval_records()`：按 `request_id` join；`:122-123` 拒绝 `fixture=true` 或 `_audit_only`；`:129-134` 校验 `domain/problem_class`；`:136` 在构造 `EvalRecord` **之前**做 sha 校验 |
| `snapshot/a2a_vec/tests/test_m4_hg4.py:49-84` | 4 条具名用例：有效加载、字段篡改、缺 sha、fixture 误作 eval 输入 |

### 1.2 具名负例与计数

| 用例 | 断言 |
|---|---|
| `test_load_accepts_valid_pair` | 有效 pair 装成 `EvalRecord`，`pair_sha256` 保留 |
| `test_load_rejects_tampered_pair` | 改 `reference_answer` → 加载时 `PAIR_SHA256_MISMATCH`（不是 metrics 事后发现） |
| `test_load_rejects_missing_pair_sha` | `pair_sha256=""` → `RecordLoadError.code == "PAIR_SHA_MISSING"` |
| `test_load_rejects_fixture_as_eval_input` | `_audit_only` 结构夹具 → `FIXTURE_NOT_EVAL_INPUT` |

`test_m3.py` 未改：sha256 `38fbb3d5f7dbc37a72f7f83e2737f984dd31e9924f0d9a213c39624a04f9814e`。`run_tests.py` 只新增注册 `TestM4Hg4Loader`；全套 **84/84 OK**：

```text
Ran 84 tests in 0.112s
OK
```

stdout 原文：`evidence/M4_HG4_TESTS_84.log`（sha256 `0c459e523b3e8a6ef6a52d1aff471a23a4e0d4737b75d89a34de7f6cd6e57c29`）。

### 1.3 双变异探针（两轮 stdout 原文）

做法：把 `record_loader.py:100` 的 `_verify_pair(record, pair)` 调用在临时副本中替换为注释（**只变异临时副本，不改 v5 源**）；运行 `test_m4_hg4`，再恢复为 v5 源运行同一组用例。完整 stdout 原文：

````text
=== MUTATED (call disabled) ===
test_load_accepts_valid_pair (test_m4_hg4.TestM4Hg4Loader) ... ok
test_load_rejects_fixture_as_eval_input (test_m4_hg4.TestM4Hg4Loader) ... ok
test_load_rejects_missing_pair_sha (test_m4_hg4.TestM4Hg4Loader) ... FAIL
test_load_rejects_tampered_pair (test_m4_hg4.TestM4Hg4Loader) ... FAIL

======================================================================
FAIL: test_load_rejects_missing_pair_sha (test_m4_hg4.TestM4Hg4Loader)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/private/tmp/a2a_hg4_mut.7uUHjd/a2a_vec/tests/test_m4_hg4.py", line 74, in test_load_rejects_missing_pair_sha
    load_eval_records(str(rp), str(pp))
AssertionError: RecordLoadError not raised

======================================================================
FAIL: test_load_rejects_tampered_pair (test_m4_hg4.TestM4Hg4Loader)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/private/tmp/a2a_hg4_mut.7uUHjd/a2a_vec/tests/test_m4_hg4.py", line 65, in test_load_rejects_tampered_pair
    load_eval_records(str(rp), str(pp))
AssertionError: ValueError not raised

----------------------------------------------------------------------
Ran 4 tests in 0.003s

FAILED (failures=2)
mutated_rc=1
=== RESTORED (v5 source) ===
test_load_accepts_valid_pair (test_m4_hg4.TestM4Hg4Loader) ... ok
test_load_rejects_fixture_as_eval_input (test_m4_hg4.TestM4Hg4Loader) ... ok
test_load_rejects_missing_pair_sha (test_m4_hg4.TestM4Hg4Loader) ... ok
test_load_rejects_tampered_pair (test_m4_hg4.TestM4Hg4Loader) ... ok

----------------------------------------------------------------------
Ran 4 tests in 0.002s

OK
restored_rc=0
````

日志 sha256：`6b10aa3faa83734420cdfd319acce9de8ba189bc6ba0d029b4759a64134d6836`。关闭接线后两个具名负例的结果发生变化（`FAIL`），恢复后 **4/4 OK**；证明负例确实覆盖加载路径，不是恒真断言。

## 2. 任务 B｜M4-HG-5 三方对账机制

### 2.1 机制

`evidence/PAIR_SHA_RECON.py`（sha256 `98c8a23480cc03be55efeb685ba7a6924781b68c7c44d01e6c66d6b6435ca167`）参数化：

```bash
python3 evidence/PAIR_SHA_RECON.py \
  --records records/EVAL_RECORDS.jsonl \
  --pairs records/PAIRS_FIXTURE_80.jsonl \
  --rule json-sort-keys-utf8-v1
```

输出仍为两行：`匹配数/records 总数` + 最多 5 条不一致 JSON；全匹配 rc=0。退出码：1=内容不一致，2=用法/结构输入错误。`evidence/PAIR_SHA_RECALC_80.py` 保留为 80 行兼容入口。

用法与失败分支见 `receipts/HG5_PAIR_RECON_USAGE.md`（sha256 `124b8f2f8db8ec38d35a92b5d289e95b5a5378d1344a1960ff88174b372abdb2`）。

### 2.2 自检 stdout 原文

```text
$ python3 evidence/PAIR_SHA_RECON.py --records records/EVAL_RECORDS.jsonl --pairs records/PAIRS_FIXTURE_80.jsonl
80/80
[]
```

`evidence/PAIR_SHA_RECALC_80.py` 兼容入口同样输出 `80/80` / `[]`。失败分支实测（缺 fixture rc=2、缺字段 79/80 rc=1、重复 request_id rc=2、多余 request_id 80/80 + `EXTRA_PAIR` rc=1、sha 格式非法 79/80 + `SHA_FORMAT_INVALID` rc=1）见 `evidence/HG5_SELFTEST.log`（sha256 `6aabd38767c6fb50130b0e4541a8d8cd2a82bb4557741bc3ceaf861a17568be3`）。

**边界**：真实题池未引入；本件只完成“脚本可跑通 + 用法明确 + 自检留档”。真实 records 引入后、任何 eval 前，必须重跑并留 0 不一致、0 空字段的 stdout 原文。

## 3. 任务 C｜HG-1 / HG-2

### 3.1 HG-1：sha 由脚本实算

- 生成脚本：`evidence/hg1_build.sh`（显式文件清单 + `shasum -a 256`，不手填）。
- stdout 原文：`evidence/HG1_SHA256SUMS.txt`；其自身 sha 由 `MANIFEST.sha256` 登记（避免自指）。
- 本回执引用的关键 sha 均由 Python `hashlib.sha256` 读取文件后注入，不是手填；`SOURCE_HASHES.md` 亦为脚本生成。

### 3.2 HG-2：C1 补件归集

`receipts/HG2_C1_RECONCILIATION.md`（sha256 `8d361074181f68bafecd13ae97e963afe72a1e2876e3dd0f4ea7082c55e91297`）已给：

- **13 条 ↔ 24 条双向映射**：24/24 唯一测试名；两条历史缺口 `test_explore_record_cannot_claim_bypass`（→条文 6）与 `test_baseline_incomplete_refused`（→条文 13）直接补入，不是别名替代。
- **N 编号勘误对齐**：任务卡实有 `N1–N17`，历史回执只写 `N1–N14`；最终一致区间为 **`N1–N17`**，N15–N17 逐条落位（`test_empty_manifest_refused` / `test_baseline_registered_spec_tamper_rejected` / `test_manifest_must_declare_baseline`）。
- **唯一一次 80/80**：在 v4.1 源码上另跑，`2026-12-04T01:41:11Z`，`Ran 80 tests in 0.117s` / `OK`，rc=0；stdout `evidence/M4_BASELINE_80_ONCE.log`（sha256 `4b0b9220af43e2bc8041fc70d79e1cc662da694d7c90892fb8aea981ba7ee365`）。M3 的 71/71 历史证据保留不改。

## 4. 未改动声明（v4.1 → v5）

以下文件与 v4.1 **逐字相同**（未改）：

| 文件 | sha256 |
|---|---|
| `receipts/C2_C3_C4_V4_RECEIPT.md` | `1f0274ae11032ebc1a71f4b06bd1594ed6cbcef0a855ffd8e0c842dba5d5e36e` |
| `records/EVAL_RECORDS.jsonl` | `2b11e29ba042a9ecdb89f204a6b78ef2b6d00a61bce8af98d4f225411fb93104` |
| `snapshot/a2a_vec/tests/test_m3.py` | `38fbb3d5f7dbc37a72f7f83e2737f984dd31e9924f0d9a213c39624a04f9814e` |

变更文件（脚本实算）：

| 文件 | sha256 | 变更 |
|---|---|---|
| `snapshot/a2a_vec/m3/record_loader.py` | `a4a795c0ae1f2e101d4a8bb1be48a18a70c14ae2280fc8e3aa1c4ff167204f34` | 新增，HG-4 唯一加载入口 |
| `snapshot/a2a_vec/tests/test_m4_hg4.py` | `16b2683ec6daea2672e7aa0c17a785c68216baf7a8395942edd180664a3df708` | 新增 4 条 |
| `snapshot/a2a_vec/tests/run_tests.py` | `7423c15263f434b26a6d0e112a94d93232bb9cb06a18f3d1a1dcd7a132c20b28` | 注册 `TestM4Hg4Loader` |
| `snapshot/a2a_vec/m3/__init__.py` | `5189477c715106d89b7a3e941b79d5d1096fc9a937ed18f1b88bb011972f6da7` | 导出 `RecordLoadError` / `load_eval_records` |
| `evidence/PAIR_SHA_RECALC_80.py` | `0be04f761bff7a7790fc9eaeb870571cb86e43fd1ff6ce8d8314926aedf81802` | 改为通用脚本兼容入口 |
| `GAPS.md` | `4ab2f330b2e5add2f1b64ef69e86dbdf4d02e828f9e78e824d8b31156d4e2c30` | C2/C5 CLOSED；HG-4/HG-5 REGISTERED |
| `README.md` | `8a3b12289ef54cf91fa68364b539072e76266237c80c5c402dff69910d9f68a6` | v5 说明 |
| `RUN_RECORD.md` | `d6372e315b1e137be42d109988a0ec818be209cb396abaa1f69c6dff7ed1b092` | 84/84 + 80/80 两条运行 |
| `SOURCE_HASHES.md` | `3b4e2e044b8133cfa9eac41e82b3f6f305566e512fe337a253c491eab4dd4250` | 脚本实算表 |

既有 80 条测试没有删除、合并、重命名；`test_m3.py` 与 `EVAL_RECORDS.jsonl` 的 sha 与 v4.1 相同。

## 5. 附加任务 E（EPG）交叉引用

EPG 的 `run_arms` holdout 误投已单独以 append-only 回执更正：`/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/EPG_TASK_E_APPEND_ONLY_20261204.md`。

- 修复后默认仅记账路径 48/48 `--pool dev`；显式 holdout 4/4 `--pool holdout`；0 次台账写入。
- 全套 EPG 测试 322 条通过，rc=0。
- 原句保留；更正句：**“除 `EPG_API_KEY` 外，全部链路段已实证不阻断；holdout 误投已修复并有回归用例。”**
- 真实状态仍 `BLOCKED_PENDING_EPG_API_KEY`；本件不把它写成“真实模型链路通过”。

## 6. 状态表

| 项 | 状态 |
|---|---|
| C1 24/24 / N1–N17 | `CLOSED_BY_SUPPLEMENT` |
| C2 R-A / R-B | `CLOSED`（带边界句） |
| C2 闭合边界 | **永久有效**：结构夹具与记录完整性闭合，不含运行期篡改报警。 |
| C3 | `CLOSED` |
| C4 | `CLOSED`（表述收紧） |
| C5 | `CLOSED` |
| M4-HG-4 | `REGISTERED`（实现并留证；不表示 M4 已完成） |
| M4-HG-5 | `REGISTERED`（机制就位；真实题池未引入） |
| M4 开工 | **`NOT_OPEN`**；D 组载体相关项待何工批载体后另派 |
| B2–B6 | `BLOCKED_PENDING_RULING` |

## 7. 信任根

本包不自宣 FINAL；v5 zip sha 由审计方实测后登记。v4.1 旧根 `58ffcf66…e186` 仍是本包的**输入基线**；v4 旧根 `dd40ed43…252309` 保留为 `V4_AUDIT_BASELINE`（非 FINAL）。

M4 任务卡（载体无关）见 `receipts/M4_TASK_CARD_CARRIER_AGNOSTIC.md`（sha256 `37306853ee32ff7c0ea6b206980d31ee5d2664ef5945be419fce41fa00429183`）；载体相关段为占位，未填任何载体内容。
