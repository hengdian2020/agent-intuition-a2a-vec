# A2A-VEC v4.1 交付回执（M4_AUDIT_SNAPSHOT_v4_1_20261204）

| 字段 | 值 |
|---|---|
| 任务 | `HE-V41-APPENDIX-20261204` |
| 交付物 | `M4_AUDIT_SNAPSHOT_v4_1_20261204.zip` |
| 新 zip sha256 | `58ffcf6692e6236607a27ca440d1ff59d7e2a4cfd1cd5265854824aa326ee186` |
| `MANIFEST.sha256` sha256 | `efa1fef074c8a73149aedcecbe56ec1ebf010b1b1c050e94f78b7664da617fc0` |
| MANIFEST 条目数 | **67**（v4 基线 64 + 补遗 1 + fixture 1 + 脚本 1） |
| zip 内文件数 | **68**（67 + `MANIFEST.sha256`） |
| `shasum -c` 结果 | **67/67 OK，rc=0** |
| 新解包复核 | 68/68 文件解出；MANIFEST 67/67 OK |
| 测试 | **80/80 OK，rc=0**（与 v4 相同；本补遗不新增测试） |
| 80/80 全量 pair_sha256 复算 | **80/80；不一致 `[]`；rc=0** |
| C2 状态 | **`REMEDIATION_IMPLEMENTED_PENDING_QODER_V4_1`**（本回执不自宣关闭） |
| 信任根 | 本 zip sha 为**待审计方回灌登记的 FINAL 候选**；v4 `dd40ed43…252309` 仍为 `V4_AUDIT_BASELINE`（非 FINAL） |

本回执放在包外 `A2A-VEC/receipts/`，不纳入 MANIFEST；快照内审计成员保持 67 条，便于 Qoder 按既定清单复核。

## 1. 三项新增成员（相对 v4 的 64 条）

| # | 路径 | sha256 | 用途 |
|---|---|---|---|
| 1 | `receipts/C2_C3_C4_V4_1_APPENDIX_20261204.md` | `55e167e6a19e99a0e7cc4a4d109b870449c24891610c7783de0e0bece6b40288` | append-only 补遗：措辞限缩、C2 边界、M4-HG-4、80/80 自证 |
| 2 | `records/PAIRS_FIXTURE_80.jsonl` | `4c0c837ab1bc3660b8a0fb8059a3f9b072e5e56d44e966db59a545b7c6599359` | 80 条审计专用四字段＋`pair_sha256` 对账件 |
| 3 | `evidence/PAIR_SHA_RECALC_80.py` | `6c65660338ef7cc2a1e0272eee13af05faa279d8f583fb93ee5852713bd959dd` | 可直接运行的 80/80 全量复算脚本 |

**与 Qoder “65”预期的差额构成：**

- v4 基线 zip 内 65 个文件（64 个 MANIFEST 成员 + `MANIFEST.sha256`）。
- 本包 zip 68 个文件 = 65 **+ 3**：补遗、fixture、复算脚本。
- MANIFEST 67 条 = 64 **+ 3**；相对 Qoder 可能采用的“只登记补遗 + fixture”口径（66 条）多 1 条，多出的是复算脚本；本包选择把脚本也纳入 MANIFEST，确保三个新增成员都可全量校验。
- 既有 64 条**无删除、无改名、无 hash 变化**；Qoder 可直接按原 64 条逐项对照。

## 2. 80/80 全量复算（本次实际 stdout，逐字）

命令（在快照根目录）：

```bash
python3 evidence/PAIR_SHA_RECALC_80.py
```

stdout：

```text
80/80
[]
```

退出码 `0`。脚本同时对照 fixture 与 `EVAL_RECORDS.jsonl` 的 `pair_sha256`；本次 80 条全部一致，无缺失、无重复、无多余 `request_id`。

复算规则仍为 v4 逐字规则：**UTF-8；`json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))`；仅 `question`、`reference_answer`、`domain`、`problem_class` 四字段；不含派生指标。**

fixture 的边界：它是 C2 结构夹具（`fixture=true`）的实体化对账件，每行带 `_audit_only` 声明；**不是评测输入、不是题面分发件、不是 M4 结果数据**。

## 3. 未改动声明（sha 对照）

| 文件 | v4 基线 sha256 | v4.1 快照 sha256 | 结论 |
|---|---|---|---|
| `receipts/C2_C3_C4_V4_RECEIPT.md` | `1f0274ae11032ebc1a71f4b06bd1594ed6cbcef0a855ffd8e0c842dba5d5e36e` | `1f0274ae11032ebc1a71f4b06bd1594ed6cbcef0a855ffd8e0c842dba5d5e36e` | 未改动 |
| `records/EVAL_RECORDS.jsonl` | `2b11e29ba042a9ecdb89f204a6b78ef2b6d00a61bce8af98d4f225411fb93104` | `2b11e29ba042a9ecdb89f204a6b78ef2b6d00a61bce8af98d4f225411fb93104` | 未改动 |
| `snapshot/a2a_vec/tests/test_m3.py` | `38fbb3d5f7dbc37a72f7f83e2737f984dd31e9924f0d9a213c39624a04f9814e` | `38fbb3d5f7dbc37a72f7f83e2737f984dd31e9924f0d9a213c39624a04f9814e` | 未改动 |

测试计数：**80**，与 v4 一致；没有删除、合并、重命名或新增任何测试。补遗 §3 已登记 M4 第四硬门槛 `M4-HG-4`（加载器接线及其负例），届时计数为 **80 + N，只增不减**；本补遗不执行该门槛。

## 4. 闭合口径与不再扩大的结论

- C2 边界逐字为：**结构夹具与记录完整性闭合，不含运行期篡改报警。**
- 该边界句不表示 C2 已被关闭；C2 仍为 `REMEDIATION_IMPLEMENTED_PENDING_QODER_V4_1`。
- 本包只完成了 Qoder 要求的机械收口：append-only 补遗落包、80/80 全量复算、M4-HG-4 登记。未改实现、未改原回执、未改 records、未改测试。
- FINAL 信任根不由本回执自宣；以审计方对新 zip sha `58ffcf66…e186` 的回灌登记为准。

## 5. 复现命令

```bash
cd <v4.1>/snapshot
python3 a2a_vec/tests/run_tests.py          # 80/80 OK
cd <v4.1>
python3 evidence/PAIR_SHA_RECALC_80.py      # 80/80 + []
shasum -a 256 -c MANIFEST.sha256            # 67/67 OK
```
