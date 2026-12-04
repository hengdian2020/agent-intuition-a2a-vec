# 项目自有约定

本文件只记录本合成演练库的自有表名、字段名、顺序约束与不变量；每条约定有稳定标识符，供候选模式卡引用与检索否证。

| 标识 | 约定 |
|---|---|
| `CONV-01` | `svc_core.core_ledger` 是受理事实的唯一登记表。写入时 `record_state` 必须先置为 `accepted`，同一事务内 `edge_projection` 置为 `pending`；不得先出现 `edge_projection='ready'`。 |
| `CONV-02` | `svc_edge.bridge_journal` 的 `dispatch_seq` 在同一个 `tenant_scope` 内严格递增；`svc_edge.edge_state` 只能在对应 `bridge_journal` 行的 `quiescent='Y'` 之后更新。 |
| `CONV-03` | `svc_batch.release_manifest` 的 `manifest_phase` 只允许 `staged → sealed → active` 或 `staged → reverted`；进入 `active` 必须同时具备 `schema_digest` 与 `contract_digest`，并保留 `snapshot_ref`。 |
| `CONV-04` | `svc_batch.replay_registry` 的 `stable_op_key` 唯一；`replay_state='sealed'` 的行不得被改写；同一 `stable_op_key` 的新尝试只能追加 `job_attempt`，不得新建第二条注册行。 |
| `CONV-05` | `svc_batch.quarantine_ticket` 必须在 `job_state='held'` 之前写入；票面必须有 `freeze_reason` 与 `evidence_ref`；没有票面不得进入 `held`。 |
| `CONV-06` | `svc_edge.contract_version` 与 `svc_core.schema_version` 必须按 `release_manifest` 中声明的顺序配对；跨包升级不得跳号，也不得只升级一侧。 |

## 不变量

- `core_ledger` 中 `record_state='accepted'` 的行，必须存在对应的 `tenant_scope` 与 `case_key`。
- `edge_state` 不得出现没有 `core_ledger` 受理行的孤儿记录。
- `bridge_journal` 不得出现 `dispatch_seq` 回退或同租户重复序号。
- `release_manifest` 处于 `active` 时，`snapshot_ref` 必须非空。
- `replay_registry` 的 `stable_op_key` 不得重复；`quarantine_ticket` 的 `ticket_key` 不得重复。
