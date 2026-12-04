# v4 未闭合项

| 项 | 状态 | 说明 |
|---|---|---|
| C1 24/24 / N1–N17 | `CLOSED_BY_SUPPLEMENT` | 历史，未改封板件 |
| C2 R-A pair_sha256 | `REMEDIATION_IMPLEMENTED_PENDING_QODER_V4` | 执行侧计算、records 每条携带、metrics 仅消费；负例已加 |
| C2 R-B record synthetic | `REMEDIATION_IMPLEMENTED_PENDING_QODER_V4` | 记录级剔除 + 逐条阻断；负例已加 |
| C2 30 对 / None | `CLOSED` | v3 已闭合，v4 未改语义 |
| C3 真 router 回执 / 幂等 / DEDUP cap | `CLOSED` | v3 PASS，v4 未改 |
| C4 数据级锁外 / TOCTOU | `CLOSED`（表述收紧） | **不等于仓外锚定**；仓外根=审计方登记快照 sha |
| C5 Qoder v4 复审 | `PENDING_QODER_V4` | 本包为复审输入 |
| M4 开工 | `NOT_OPEN` | 等 v4 复审 C2 CLOSED |
| B2–B6 | `BLOCKED_PENDING_RULING` | 不因 v4 启动 |
