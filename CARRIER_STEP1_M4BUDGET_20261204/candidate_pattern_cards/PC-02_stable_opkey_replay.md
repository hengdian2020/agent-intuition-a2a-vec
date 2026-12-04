# PC-02 稳定操作键与冻结登记

> 状态：候选卡，仅供 G1.2 检索否证与 G2 探针设计；不是正式题面，不是模式库条目。
> 引用约定：`CONV-04`、`CONV-05`。

## 1. 触发条件

`svc_batch` 的某个 `case_key` 在传输层中断后需要再次尝试，但同一业务操作不得产生第二份外部副作用；或者尝试次数达到上限，需要把作业停在可审计的隔离位置。满足以下任一情形即触发：

- 同一 `tenant_scope`、同一 `batch_round`、同一 `case_key` 的作业重新进入执行器；
- `job_attempt.failure_class='transport'`，允许同一业务操作再次尝试；
- 尝试次数达到 3 次仍未完成，需要进入 `held`。

## 2. 有序步骤（≥3）

1. 在任何副作用之前计算 `stable_op_key = sha256(tenant_scope | batch_round | case_key)`，并查询 `svc_batch.replay_registry`。
2. 若 `replay_registry` 已有该键且 `replay_state='sealed'`，不得新建注册行；只追加一条 `job_attempt` 记录，沿用既有 `stable_op_key`，返回既有结果。
3. 若 `failure_class='transport'`，把 `job_attempt.attempt_ordinal` 加 1，最多到 3；若 `failure_class='contract'`，不得增加尝试次数，直接进入第 4 步。
4. 在把 `job_state` 改为 `'held'` 之前，先写 `svc_batch.quarantine_ticket`，填写 `ticket_key`、`freeze_reason`、`evidence_ref`；没有票面不得进入 `held`。

## 3. 不变量

- `INV-02-A`：`replay_registry.stable_op_key` 在整张表内唯一；同一业务操作不得出现第二条注册行。
- `INV-02-B`：`replay_state='sealed'` 的注册行不可改写；后续尝试只能追加 `job_attempt`。
- `INV-02-C`：`job_attempt.attempt_ordinal` 从 1 开始，单调增加且不超过 3；只有 `failure_class='transport'` 可以增加。
- `INV-02-D`：任何 `job_state='held'` 都必须有对应 `quarantine_ticket`，且 `freeze_reason` 与 `evidence_ref` 均非空。
- `INV-02-E`：`stable_op_key` 必须在第一次外部副作用之前计算并登记；不得先调用外部服务再补键。

## 4. 完整约束串

```text
CONV-04
AND CONV-05
AND stable_op_key = sha256(tenant_scope || batch_round || case_key)
AND COUNT(replay_registry WHERE stable_op_key = :key) <= 1
AND replay_registry.replay_state = 'sealed' IMPLIES replay_registry row is immutable
AND job_attempt.attempt_ordinal <= 3
AND job_attempt.attempt_ordinal increases ONLY IF failure_class = 'transport'
AND job_state = 'held' IMPLIES EXISTS quarantine_ticket(ticket_key, freeze_reason<>'', evidence_ref<>'')
AND stable_op_key registration PRECEDES first external side effect
```

## 5. 专有成分清单（≥3）

| # | 专有成分 | 类型 | 作用 |
|---|---|---|---|
| 1 | `stable_op_key = sha256(tenant_scope\|batch_round\|case_key)` | 计算键 | 同一业务操作的稳定定位 |
| 2 | `svc_batch.replay_registry.replay_state` | 表字段 | `open`/`sealed` 登记状态 |
| 3 | `svc_batch.job_attempt.attempt_ordinal` | 表字段 | 尝试序号与上限 |
| 4 | `svc_batch.job_attempt.failure_class` | 表字段 | `transport`/`contract` 分支依据 |
| 5 | `svc_batch.quarantine_ticket.evidence_ref` | 表字段 | 隔离票面的证据引用 |
| 6 | `batch_round` | 上下文键 | 防止跨轮串键 |

## 6. 多步性自证

- **若把第 1 步放到第 2 步之后**：先查注册表再算键，无法保证查询所用键就是本次业务操作的键；一旦 `tenant_scope`/`batch_round` 读取有误，会生成第二份副作用，违反 `INV-02-A`。
- **若把第 3 步的 `contract` 分支也增加尝试次数**：`attempt_ordinal` 会在非传输失败上继续增长，违反 `INV-02-C`，并把可重试错误与不可重试错误混在一起。
- **若先改 `job_state='held'` 再写票面**：存在「已 held、无票面」窗口，违反 `INV-02-D`；进程在此中止时无法解释冻结原因。
- **若把第 2 步的 `sealed` 分支改为新建注册行**：同一 `stable_op_key` 出现两行，违反 `INV-02-A`，后续读取无法确定哪一行是权威状态。
- 因此本卡至少需要「算键查询 → 冻结复用 → 分支计数 → 票面先置」四个有先后依赖的步骤；颠倒或省略任一步都会破坏上述不变量。

## 7. G1.2 检索否证建议（SCNet 提供，不预填结果）

建议用下列专有成分组合做公开检索，目标是确认公开资料中没有同构的四步约束串：

```text
"stable_op_key" "replay_registry" "attempt_ordinal" "failure_class" "quarantine_ticket"
```

- 建议至少检索 3 个公开代码/文档索引；记录查询串、索引、命中数、前 10 条标题。
- 若出现同构约束串，记录其表名/字段名映射，并说明本卡是否仍具专有性。
- 本卡不声称检索已通过；结果由审计方或授权执行者填写。

## 8. 本卡不包含

- 不包含正式题面、bug 注入、隐藏测试或评分阈值；
- 不包含 `pattern_lib/` 条目；
- 不包含任何真实运行结果或「已通过 G1.2/G2」的结论。
