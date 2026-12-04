# 预注册封板候选 v0.2 · 证据包

> 状态：**SEAL_CANDIDATE / 未封板 / 不得开跑**
> 唯一封板阻断：`OPEN-BUDGET-01`（2.2M 与 k=3 算术互斥，待何工书面选择 A/B/C）

## 文件

| 文件 | 角色 |
|---|---|
| `PREREG_MAIN_20261203_SEAL_CANDIDATE_v0.2.md` | 预注册封板候选正文（Qoder 十二字段） |
| `PREREG_SEAL_CANDIDATE_v0.2.sha256` | 候选件诊断哈希（不是最终封板 SHA） |
| `isolation_gate.py` | 六项隔离可执行断言 |
| `ISOLATION_GATE_SELFTEST.json` | 13 个正负例自测结果，`ok=true` |
| `AUTH_GATE_PROBE_20261203.json` | auth_gate 实测证据（六断言全 true） |
| `PUBLIC_PATH_ALLOWLIST_20261203.json` | 隔离断言的公共路径白名单 |

## 边界

- 未跑任何题、未跑 pilot、未改 prompts/verify、未重冻结、未碰 EPG 生产。
- `AUTH_GATE_PROBE` 的 schema 前缀为 `epg.prereg...`，命名空间待 WorkBuddy 重出或 Qoder 接受；内容有效。
- 候选件 SHA 不是最终封板 SHA；预算拍板并转 `SEALED` 后才生成最终单文件 SHA。
