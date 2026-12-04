# ISOLATION_TABLE

| 题 | run | skills before | skills after | memory before | memory after | sessions Δ | logs Δ | isolation_ok | bootstrap_ok |
|---|---|---|---|---|---|---:|---:|---|---|
| Q01 | Q01c | 79dbc109f862 | 79dbc109f862 | 8856b3d41ea1 | 8856b3d41ea1 | 0 | 22 | True | True |
| Q02 | Q02c | 79dbc109f862 | 79dbc109f862 | 8856b3d41ea1 | 8856b3d41ea1 | 0 | 23 | True | True |
| Q03 | Q03c | 79dbc109f862 | 79dbc109f862 | 8856b3d41ea1 | 8856b3d41ea1 | 0 | 18 | True | True |
| Q04 | Q04c | 79dbc109f862 | 79dbc109f862 | 8856b3d41ea1 | 8856b3d41ea1 | 0 | 10 | True | True |
| Q05 | Q05d | 79dbc109f862 | 79dbc109f862 | 8856b3d41ea1 | 8856b3d41ea1 | 0 | 6 | True | True |
| Q06 | Q06c | 79dbc109f862 | 79dbc109f862 | 8856b3d41ea1 | 8856b3d41ea1 | 0 | 10 | True | True |
| Q07 | Q07d | 79dbc109f862 | 79dbc109f862 | 8856b3d41ea1 | 8856b3d41ea1 | 0 | 6 | True | True |
| Q08 | Q08d | 79dbc109f862 | 79dbc109f862 | 8856b3d41ea1 | 8856b3d41ea1 | 0 | 4 | True | True |

> `skills` / `memory` 前后 sha 一致、`sessions_delta=0` 是隔离成立的硬条件；logs 变化是 CLI 自身日志，不进入工作区。

## P4 重跑隔离表（Bash 修复后）

| 题 | run | skills before | skills after | memory before | memory after | sessions Δ | logs Δ | isolation_ok | bootstrap_ok |
|---|---|---|---|---|---|---:|---:|---|---|
| Q01 | `P4Q01` | 79dbc109f862 | 79dbc109f862 | 8856b3d41ea1 | 8856b3d41ea1 | 0 | 15 | True | True |
| Q02 | `P4Q02` | 79dbc109f862 | 79dbc109f862 | 8856b3d41ea1 | 8856b3d41ea1 | 0 | 15 | True | True |
| Q03 | `P4Q03` | 79dbc109f862 | 79dbc109f862 | 8856b3d41ea1 | 8856b3d41ea1 | 0 | 15 | True | True |
| Q04 | `P4Q04` | 79dbc109f862 | 79dbc109f862 | 8856b3d41ea1 | 8856b3d41ea1 | 0 | 15 | True | True |
| Q05 | `P4Q05` | 79dbc109f862 | 79dbc109f862 | 8856b3d41ea1 | 8856b3d41ea1 | 0 | 7 | True | True |
| Q06 | `P4Q06` | 79dbc109f862 | 79dbc109f862 | 8856b3d41ea1 | 8856b3d41ea1 | 0 | 7 | True | True |
| Q07b | `P4Q07b` | 79dbc109f862 | 79dbc109f862 | 8856b3d41ea1 | 8856b3d41ea1 | 0 | 0 | True | True |
| Q08 | `P4Q08` | 79dbc109f862 | 79dbc109f862 | 8856b3d41ea1 | 8856b3d41ea1 | 0 | 7 | True | True |

> Q07 首次 `P4Q07` 无有效槽位，未纳入本表。所有 P4 槽 `sessions_delta=0`、skills/memory sha 不变、`bootstrap_ok=True`。
