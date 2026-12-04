# A2A-VEC v4 整改回执（Qoder V3 NO_PASS → REMEDIATION）

> 基线：v3 `m4_audit_snapshot_20261203_v3`，Qoder 定格 C4 CLOSED / C3 双哈希正确 / V1、V5、V7 PASS / V2 partial / **V3 未过 → C2 回 OPEN**。
> 本回执只提交 v4 整改；**C2 的最终关闭权在 Qoder v4 复审**，不自宣 M4 开工门禁已过。

## 1. 测试结果与 78/78 口径差异

| 项 | 值 |
|---|---|
| canonical command | `cd <v4>/snapshot && python3 a2a_vec/tests/run_tests.py` |
| tests | **80** |
| result | `Ran 80 tests ... OK`，rc=0 |
| v3 基线 | 78/78 仍在 v3 快照保持通过（历史） |
| 新增 | R-A `test_tampered_pair_sha_detected` + R-B `test_mixed_batch_synthetic_blocks` = 2 条 |

Qoder 写“v4 复算 78/78”与“各加一条具名负例”在算术上冲突：78 + 2 = 80。本包**没有删除、合并或隐藏**这两条负例；故实际为 **80/80**。若必须严格保持 78 条，请 Qoder 指定替换/合并哪两条既有测试；在此之前不以“80 当 78”冒充。

## 2. R-A：逐对 `pair_sha256`

- `EvalRecord` 新增 `pair_sha256: str = ""`；`to_dict()` 携带。
- **执行侧**新增 `a2a_vec/m3/pair_provenance.py`：`compute_pair_sha256()` 只对 `question`、`reference_answer`、`domain`、`problem_class` 四个源字段计算；`verify_pair_sha256()` 在加载/校验时发现篡改即 `PAIR_SHA256_MISMATCH`。
- 规范化规则（逐字）：**UTF-8；`json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))`；仅上述四字段；不含派生指标。**
- metrics 侧只消费 `record.pair_sha256`，**没有**在 metrics 内补算；缺字段记录计入 `PAIR_SHA_MISSING:<n>` 并阻断毕业资格。
- records：`records/EVAL_RECORDS.jsonl`，**80 条，每条带 `pair_sha256`**；文件 sha256 `2b11e29ba042a9ecdb89f204a6b78ef2b6d00a61bce8af98d4f225411fb93104`；`records/RECORDS_MANIFEST.json` 另记条数/规则；v4 快照 `MANIFEST.sha256` 登记该文件。
- 负例：`test_tampered_pair_sha_detected`；示例原对 sha `37b1af3779bc27b3e916296514e6f6f97e7ea88f9996f268467a4b2d78f01f1d`，篡改参考答案后重算不同并抛 `PAIR_SHA256_MISMATCH`。
- 边界：records 是 **C2 结构夹具（fixture=true）**，不是 M4 结果数据。

## 3. R-B：synthetic 降为记录级

- `EvalRecord.synthetic: bool = False`；`to_dict()` 携带。
- `compute_metrics()` 在 E12/explore 检查前先剔除 `record.synthetic == True`：不进入 `clean`、不进入任何 `domain_strata`/`class_strata` 的 `n`；逐条 append `SYNTHETIC_RECORD:<request_id>` 到 `blocking_reasons`，并保存在 `synthetic_records`。
- 整批参数 `synthetic=True` 语义不变：仍 `SYNTHETIC_DATA` 整批阻断。
- 负例 `test_mixed_batch_synthetic_blocks`：30 真实 + 5 合成、整批标志 False → `n_records=30`、域/类 `n=30`、`graduation_eligible=False`、含 `SYNTHETIC_RECORD:synthetic_0` 与 `..._4`。
- 机器 trace：`C2_V4_TRACE.json`（sha `308c97419c0e183a60ef76c15659adefcc9ab81b831b379e212b48861c884690`）。

## 4. R-C：probe 交叉引用 + callable side_effect

- `receipts/C2_C4_TEST_MAP.md` 增加 probe 行：`evidence/SANDBOX_SHIM_STAT_PROBE.txt`，sha256 `bd71b521f9c6614fe9f627ca692f2f08d44185343f5f213f39d78121e1be952c`；说明该 `StopIteration` 是 WorkBuddy 沙箱 shim 注入额外 `os.stat` 的环境性失败，不是被测逻辑失败。
- `test_read_rejects_file_changed_during_read` 的 mock 改为 callable：首调 before，调用序号 ≥2 一律 after；shim 多调也不会耗尽 side_effect。**只改测试 mock，不触被测代码。**
- `test_m3.py` sha256 `38fbb3d5f7dbc37a72f7f83e2737f984dd31e9924f0d9a213c39624a04f9814e`（已变更并登记）；v4 测试目标以实际 80/80 为准（见 §1）。

## 5. R-D：C4 表述收紧（不冒充仓外锚定）

C4 的准确结论是：**仓内 `BASELINE_ANCHOR.json` + `integrity.py::BASELINE_ANCHOR_SHA256` = 数据级锁外成立**，用于防单文件篡改。

**不得宣称“锁外锚 = 仓外锚定”。** 仓级自指残余风险仍然存在：能同时改写代码常量、锚、manifest 和锁的人，仍可制造内部自洽状态。仓外信任根由**审计方登记的快照 sha**承担，链为：

`审计方登记的 zip sha → MANIFEST.sha256 → integrity.py 常量 → BASELINE_ANCHOR.json → BASELINE.lock / spec`

持续义务：未来任何对 `BASELINE_ANCHOR.json` 或 `BASELINE_ANCHOR_SHA256` 的改动，必须出新快照、重新外部登记并经审计方确认；**不得静默更新**。C4 代码本身未改，v3 的 C4 CLOSED 结论继续有效，但表述按本段限定。

## 6. 状态

| 项 | 状态 |
|---|---|
| C1 24/24 + N1–N17 | `CLOSED_BY_SUPPLEMENT`（历史） |
| C2 R-A / R-B | `REMEDIATION_IMPLEMENTED_PENDING_QODER_V4` |
| C2 30 对 + None 口径 | `CLOSED`（v3，未被 v4 改动） |
| C3 真实 router 回执/幂等/DEDUP cap | `CLOSED`（v3；v4 不改） |
| C4 数据级锁外 + TOCTOU | `CLOSED`（v3；v4 表述收紧） |
| C5 Qoder 首次实物审计 | `PENDING_QODER_V4` |
| M4 开工 / Lean / EPG | 本回执不宣布；EPG 为独立线 |

## 7. 关键 sha

| 文件 | sha256 |
|---|---|
| `a2a_vec/m3/metrics.py` | `04713e2d1c5199f7350b6091be122cd7e8a7ebf7025eb56af011bab287c2dd39` |
| `a2a_vec/m3/pair_provenance.py` | `26fdf1b0bd4440bbd1ebc4181b8cbca9e68bbb340928bd0e9184987ae8305a96` |
| `a2a_vec/tests/test_m3.py` | `38fbb3d5f7dbc37a72f7f83e2737f984dd31e9924f0d9a213c39624a04f9814e` |
| `records/EVAL_RECORDS.jsonl` | `2b11e29ba042a9ecdb89f204a6b78ef2b6d00a61bce8af98d4f225411fb93104` |
| `C2_V4_TRACE.json` | `308c97419c0e183a60ef76c15659adefcc9ab81b831b379e212b48861c884690` |
| `evidence/C3_ROUTER_RECEIPT.json` | `7d9f4f3984ca69c6620ac85c3331877fab0ee39aa9dc3892856cfd4ceef3af34` |
| `evidence/C4_INTEGRITY_TRACE.json` | `72815b993e05fcbee1769c8f4399e30a37163ba458c5cc69ee4061b98159a396` |
| `evidence/SANDBOX_SHIM_STAT_PROBE.txt` | `bd71b521f9c6614fe9f627ca692f2f08d44185343f5f213f39d78121e1be952c` |
