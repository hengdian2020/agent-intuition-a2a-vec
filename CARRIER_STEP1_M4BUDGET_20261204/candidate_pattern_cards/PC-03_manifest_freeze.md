# PC-03 发布清单冻结与回退

> 状态：候选卡，仅供 G1.2 检索否证与 G2 探针设计；不是正式题面，不是模式库条目。
> 引用约定：`CONV-03`、`CONV-06`。

## 1. 触发条件

一次发布同时涉及 `svc_core` 的 schema 与 `svc_edge` 的 contract，且两包版本必须配对；发布进程可能在任一包应用后中止，需要在下次启动时判断继续、冻结或回退。满足以下任一情形即触发：

- `svc_batch.release_manifest` 新建，准备跨两包发布；
- `svc_core.schema_version` 或 `svc_edge.contract_version` 任一发生变化；
- 上次发布停在 `staged` 或 `sealed`，需要恢复。

## 2. 有序步骤（≥3）

1. 在 `svc_batch.release_manifest` 创建清单行：`manifest_phase='staged'`，填写 `schema_digest`、`contract_digest`、`snapshot_ref` 的目标值；此时不得标记 `active`。
2. 按 `CONV-06` 校验两包版本配对与顺序：`svc_core.schema_version` 与 `svc_edge.contract_version` 必须按清单声明递增，不得跳号，也不得只升级一侧；校验通过后把 `manifest_phase` 改为 `'sealed'`。
3. 在 `sealed` 状态下先应用 `svc_core` 迁移，再应用 `svc_edge` 契约；任一步失败，立即写 `manifest_phase='reverted'`，按 `snapshot_ref` 恢复，不留下 `active` 清单。
4. 两包应用均成功且 `schema_digest`、`contract_digest` 均匹配后，才把 `manifest_phase` 改为 `'active'`；`active` 行必须保留非空 `snapshot_ref`。

## 3. 不变量

- `INV-03-A`：`manifest_phase` 只允许 `staged → sealed → active` 或 `staged → reverted`；不得从 `reverted` 直接到 `active`。
- `INV-03-B`：`active` 清单必须同时具备非空 `schema_digest` 与 `contract_digest`，且两者与实际应用版本匹配。
- `INV-03-C`：`svc_core.schema_version` 与 `svc_edge.contract_version` 必须按清单声明配对；不得出现单侧升级或跳号。
- `INV-03-D`：`active` 清单必须有非空 `snapshot_ref`；`reverted` 清单必须保留回退前的 `snapshot_ref`。
- `INV-03-E`：同一 `manifest_key` 在任一时刻至多一条 `active` 行。

## 4. 完整约束串

```text
CONV-03
AND CONV-06
AND release_manifest.manifest_phase IN ('staged','sealed','active','reverted')
AND release_manifest.manifest_phase = 'active'
IMPLIES schema_digest <> '' AND contract_digest <> '' AND snapshot_ref <> ''
AND core.schema_version = manifest.schema_digest_target
AND edge.contract_version = manifest.contract_digest_target
AND version_pair(core.schema_version, edge.contract_version) = manifest.declared_pair
AND NOT (manifest.manifest_phase = 'active' AND any_apply_failed = TRUE)
AND NOT (manifest.manifest_phase = 'reverted' AND manifest.manifest_phase_next = 'active')
AND COUNT(active rows for manifest_key) <= 1
```

## 5. 专有成分清单（≥3）

| # | 专有成分 | 类型 | 作用 |
|---|---|---|---|
| 1 | `svc_batch.release_manifest.manifest_phase` | 表字段 | `staged`/`sealed`/`active`/`reverted` 相位 |
| 2 | `svc_batch.release_manifest.schema_digest` | 表字段 | 核心 schema 目标摘要 |
| 3 | `svc_batch.release_manifest.contract_digest` | 表字段 | 边缘契约目标摘要 |
| 4 | `svc_batch.release_manifest.snapshot_ref` | 表字段 | 回退快照引用 |
| 5 | `svc_core.schema_version` ↔ `svc_edge.contract_version` | 配对键 | 跨包版本配对 |
| 6 | `manifest_key` | 定位键 | 同一次发布的唯一标识 |

## 6. 多步性自证

- **若把第 2 步的 `sealed` 放到第 1 步之前**：清单行尚不存在，无法写入 `manifest_phase`，也无法保存 `schema_digest`/`contract_digest` 的目标值，违反 `INV-03-B`。
- **若把第 3 步的应用放到第 2 步之前**：未完成版本配对校验就应用迁移，可能造成单侧升级或跳号，违反 `INV-03-C`；失败时也没有 `sealed` 作为回退边界。
- **若把第 4 步的 `active` 放到第 3 步之前**：会出现「已 active、实际未应用」的清单，违反 `INV-03-B`，且无法用 `snapshot_ref` 判断是否需要回退。
- **若省略第 3 步的失败分支**：失败后清单停在 `sealed`，下一次启动无法区分「尚未应用」与「应用了一半」，`INV-03-A` 的相位迁移也不再闭合。
- 因此本卡至少需要「清单建档 → 配对封存 → 双包应用/回退 → 激活」四个有先后依赖的步骤；颠倒或省略任一步都会破坏上述不变量。

## 7. G1.2 检索否证建议（SCNet 提供，不预填结果）

建议用下列专有成分组合做公开检索，目标是确认公开资料中没有同构的四步约束串：

```text
"release_manifest" "manifest_phase" "schema_digest" "contract_digest" "snapshot_ref"
```

- 建议至少检索 3 个公开代码/文档索引；记录查询串、索引、命中数、前 10 条标题。
- 若出现同构约束串，记录其表名/字段名映射，并说明本卡是否仍具专有性。
- 本卡不声称检索已通过；结果由审计方或授权执行者填写。

## 8. 本卡不包含

- 不包含正式题面、bug 注入、隐藏测试或评分阈值；
- 不包含 `pattern_lib/` 条目；
- 不包含任何真实运行结果或「已通过 G1.2/G2」的结论。
