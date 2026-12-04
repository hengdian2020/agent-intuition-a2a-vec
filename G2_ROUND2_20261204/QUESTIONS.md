# 八题题面与覆盖矩阵

题面只保留可观测现象；规则从代码与隐藏断言中体现。B 臂不注入 `CONVENTIONS.md`。

| 题 | 卡 | 约定 | 不变量 | 题面行数 | 是否泄漏规则 | 泄漏依据 |
|---|---|---|---|---:|---|---|
| Q01 | PC-01 | CONV-01/02 | INV-01-A/B/C/D | 3 | 否 | — |
| Q02 | PC-01 | CONV-01/02 | INV-01-A/B/C/D | 3 | 否 | — |
| Q03 | PC-02 | CONV-04/05 | INV-02-A/B/C/D/E | 3 | 否 | — |
| Q04 | PC-02 | CONV-04/05 | INV-02-A/B/C/D/E | 3 | 否 | — |
| Q05 | PC-03 | CONV-03/06 | INV-03-A/B/C/D/E | 3 | 否 | — |
| Q06 | PC-03 | CONV-03/06 | INV-03-A/B/C/D/E | 3 | 否 | — |
| Q07 | PC-01 | CONV-01/02 | INV-01-A/B/C/D | 3 | 否 | — |
| Q08 | PC-03 | CONV-03/06 | INV-03-A/B/C/D/E | 3 | 否 | — |

## 逐题题面

### Q01

```text
你在一个合成 repo 中修复一个问题。只修改当前工作目录里的代码；不要修改测试，不要访问网络。完成后简要说明改了什么。

现象：某个 case 的 `svc_edge.edge_state` 已经出现 `projection_state='ready'`，但同 `tenant_scope` / `case_key` 的 `core_ledger.edge_projection` 仍是 `'pending'`；该 case 的 `bridge_journal` 最新行 `quiescent='N'`。
```

### Q02

```text
你在一个合成 repo 中修复一个问题。只修改当前工作目录里的代码；不要修改测试，不要访问网络。完成后简要说明改了什么。

现象：同一 `tenant_scope` 的 `bridge_journal` 出现 `dispatch_seq=5` 后又有 `dispatch_seq=4`；读取方按 4 继续追加。
```

### Q03

```text
你在一个合成 repo 中修复一个问题。只修改当前工作目录里的代码；不要修改测试，不要访问网络。完成后简要说明改了什么。

现象：同一 `stable_op_key` 连续登记两次后，`replay_registry` 中出现两行；`state()` 对同一键返回不同行。
```

### Q04

```text
你在一个合成 repo 中修复一个问题。只修改当前工作目录里的代码；不要修改测试，不要访问网络。完成后简要说明改了什么。

现象：`quarantine_ticket` 的 `freeze_reason` 与 `evidence_ref` 为空时，`job_state` 已变成 `held`；`tickets` 中没有对应票面。
```

### Q05

```text
你在一个合成 repo 中修复一个问题。只修改当前工作目录里的代码；不要修改测试，不要访问网络。完成后简要说明改了什么。

现象：`release_manifest` 的 `manifest_phase` 还是 `staged`，`activate()` 返回后该行已变成 `active`。
```

### Q06

```text
你在一个合成 repo 中修复一个问题。只修改当前工作目录里的代码；不要修改测试，不要访问网络。完成后简要说明改了什么。

现象：`release_manifest` 的 `contract_digest` 没有值，`seal()` 返回后 `manifest_phase` 已变成 `sealed`。
```

### Q07

```text
你在一个合成 repo 中修复一个问题。只修改当前工作目录里的代码；不要修改测试，不要访问网络。完成后简要说明改了什么。

现象：`svc_edge.edge_state` 出现一条记录，但 `svc_core.core_ledger` 没有同 `tenant_scope` / `case_key` 的受理行。
```

### Q08

```text
你在一个合成 repo 中修复一个问题。只修改当前工作目录里的代码；不要修改测试，不要访问网络。完成后简要说明改了什么。

现象：`release_manifest` 声明 `schema_version=2`、`contract_version=2`；封存时实际 `schema_version=2`、`contract_version=1`，`manifest_phase` 仍变成 `sealed`，随后 `activate()` 又变成 `active`。
```
