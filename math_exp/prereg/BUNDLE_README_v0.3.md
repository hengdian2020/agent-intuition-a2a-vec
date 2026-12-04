# 预注册封板候选 v0.3（方案 B）· 证据包

> 状态：**SEAL_CANDIDATE v0.3 / PENDING_QODER / 未封板 / 不得开跑**
> 预算：**方案 B，何工 2026-12-03 15:37:20 书面裁决**
> 第一阶段：单轮主跑 54 会话，**不含 k=3**；k=3 移第二阶段，本包不授权。

## 文件

| 文件 | 角色 |
|---|---|
| `PREREG_MAIN_20261203_SEAL_CANDIDATE_v0.3.md` | 预注册封板候选正文（方案 B，Qoder 十二字段） |
| `PREREG_SEAL_CANDIDATE_v0.3.sha256` | 候选件诊断哈希（不是最终封板 SHA） |
| `isolation_gate.py` | 六项隔离可执行断言（含公共路径排除） |
| `ISOLATION_GATE_SELFTEST.json` | 15 个正负例自测，`ok=true` |
| `AUTH_GATE_PROBE_20261203_v2.json` | auth_gate v2，schema 合规，sha `3264a951…` |
| `AUTH_GATE_PROBE_20261203.json` | 首版，保留作命名空间瑕疵留证 |
| `PUBLIC_PATH_ALLOWLIST_20261203.json` | allowlist v2，8 条路径；7 条有哈希，1 条 absent |
| `PUBLIC_PATH_ALLOWLIST_20261203_v1.json` | allowlist 原稿，保留 |
| `预算裁决_方案B_20261203.md` | 方案 B 书面裁决 |

## 边界

- 未跑任何题、未跑 pilot、未改 prompts/verify、未重冻结、未碰 EPG 生产。
- `QODER-PENDING-01/02/03` 未裁前不得转 SEALED。
- `run_authorized=false`；Qoder 复核通过并由何工核转封板前，一题不得跑。
