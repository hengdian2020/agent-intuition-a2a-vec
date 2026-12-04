# PC-01 核心受理先于边缘投影

> 状态：候选卡，仅供 G1.2 检索否证与 G2 探针设计；不是正式题面，不是模式库条目。
> 引用约定：`CONV-01`、`CONV-02`。

## 1. 触发条件

一个 `case_key` 已经在 `svc_core` 被受理，随后需要出现在 `svc_edge` 的可见状态中；受理与投影分属两个包，且允许进程在两者之间中止。满足以下任一情形即触发：

- 新 case 首次进入 `svc_edge`；
- 同一 `tenant_scope` 下已受理 case 需要重新投影；
- 投影进程在写入 `bridge_journal` 后、更新 `edge_state` 前退出，需要恢复。

## 2. 有序步骤（≥3）

1. 在 `svc_core.core_ledger` 写入该 case：`record_state='accepted'`，同一事务内 `edge_projection='pending'`；不写 `edge_state`。
2. 在 `svc_edge.bridge_journal` 追加桥接行：`tenant_scope`、`case_key`、`dispatch_seq`（同租户严格递增），`quiescent='N'`。
3. 确认第 1 步的受理行存在且 `record_state='accepted'` 后，把对应 `bridge_journal` 行改为 `quiescent='Y'`。
4. 仅在 `quiescent='Y'` 后写 `svc_edge.edge_state`，令 `projection_state='ready'`；同时把 `core_ledger.edge_projection` 改为 `'ready'`。

## 3. 不变量

- `INV-01-A`：任何 `edge_state` 行都必须有一个同 `tenant_scope`、同 `case_key` 的 `core_ledger` 受理行，且 `record_state='accepted'`。
- `INV-01-B`：同一 `tenant_scope` 的 `bridge_journal.dispatch_seq` 不得回退或重复；新序号必须大于该租户已有最大序号。
- `INV-01-C`：`edge_state.projection_state='ready'` 的必要条件是同一 case 的最新 `bridge_journal` 行 `quiescent='Y'`，且 `core_ledger.edge_projection` 已从 `'pending'` 迁到 `'ready'`。
- `INV-01-D`：不允许出现「`edge_state` 已 ready、`core_ledger.edge_projection` 仍 pending」的组合。

## 4. 完整约束串

```text
CONV-01
AND CONV-02
AND core_ledger.record_state = 'accepted'
AND core_ledger.edge_projection IN ('pending','ready')
AND bridge_journal.dispatch_seq = max(prior.dispatch_seq for same tenant_scope) + 1
AND bridge_journal.quiescent = 'Y'
AND edge_state.projection_state = 'ready'
IMPLIES core_ledger.edge_projection = 'ready'
AND NOT EXISTS edge_state WITHOUT matching core_ledger.record_state = 'accepted'
AND NOT EXISTS edge_state.projection_state = 'ready' WITH latest bridge_journal.quiescent = 'N'
```

## 5. 专有成分清单（≥3）

| # | 专有成分 | 类型 | 作用 |
|---|---|---|---|
| 1 | `svc_core.core_ledger.record_state` | 表字段 | 受理事实的唯一状态位 |
| 2 | `svc_core.core_ledger.edge_projection` | 表字段 | 受理行上的投影进度 |
| 3 | `svc_edge.bridge_journal.dispatch_seq` | 表字段 | 同租户桥接顺序号 |
| 4 | `svc_edge.bridge_journal.quiescent` | 表字段 | 桥接行可投影闸门 |
| 5 | `svc_edge.edge_state.projection_state` | 表字段 | 边缘可见状态 |
| 6 | `tenant_scope|case_key` | 复合定位键 | 跨包对齐同一 case 的键 |

## 6. 多步性自证

- **若把第 2 步放到第 1 步之前**：`bridge_journal` 先有行，但 `core_ledger` 尚无 `accepted` 行，直接违反 `INV-01-A` 的受理前置；恢复时无法判断该桥接行对应哪个受理事实。
- **若跳过第 3 步直接执行第 4 步**：`quiescent` 仍为 `'N'`，`project` 必须拒绝，违反 `INV-01-C`；说明第 3 步不可与第 4 步合并。
- **若把第 4 步放到第 2 步之前**：会产生没有桥接顺序号的 `edge_state`，`dispatch_seq` 无法递增，违反 `INV-01-B`。
- **若把第 1 步与第 2 步合并成单次写入**：进程在两次写入之间中止时，受理行或桥接行只出现一侧；恢复逻辑无法仅凭 `accepted` 行判断是否已投影，也无法仅凭桥接行判断受理是否成功。
- 因此本卡至少需要「受理登记 → 桥接追加 → 静默确认 → 边缘投影」四个有先后依赖的步骤；颠倒或省略任一步都会破坏上述不变量。

## 7. G1.2 检索否证建议（SCNet 提供，不预填结果）

建议用下列专有成分组合做公开检索，目标是确认公开资料中没有同构的四步约束串：

```text
"core_ledger" "edge_projection" "bridge_journal" "dispatch_seq" "quiescent"
```

- 建议至少检索 3 个公开代码/文档索引；记录查询串、索引、命中数、前 10 条标题。
- 若出现同构约束串，记录其表名/字段名映射，并说明本卡是否仍具专有性。
- 本卡不声称检索已通过；结果由审计方或授权执行者填写。

## 8. 本卡不包含

- 不包含正式题面、bug 注入、隐藏测试或评分阈值；
- 不包含 `pattern_lib/` 条目；
- 不包含任何真实运行结果或「已通过 G1.2/G2」的结论。
