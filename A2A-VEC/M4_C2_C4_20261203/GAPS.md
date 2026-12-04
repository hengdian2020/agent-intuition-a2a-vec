# M4 C2–C4 未闭合项

| 项 | 状态 | 说明 |
|---|---|---|
| C2 域/类 30 对 | `CLOSED` | 29 负例、30 通过、缺失不伪造；见 `C2_THRESHOLD_TRACE.json` |
| C2 None 传播 | `CLOSED` | `zero_denominator` + `zero_denominator_policy`；overall 由 pooled 重算 |
| C3 真实 router 回执 | `CLOSED` | `C3_ROUTER_RECEIPT.json`，`all_checks_ok=true` |
| C3 幂等 | `CLOSED` | 第二次 `IDEMPOTENT_OK`，`delta=0` |
| C3 DEDUP cap | `CLOSED` | 4 组 `min` 负例，`wider_than_min=false` |
| C4 锁外锚 | `CLOSED` | `BASELINE_ANCHOR.json` + 代码常量 |
| C4 篡改锁 | `CLOSED` | 改锁并同步改 manifest 仍失败 |
| C4 TOCTOU | `CLOSED` | `read_bytes_stable` 前后 stat + 单次读取 |
| C5 Qoder 首次实物审计 | `PENDING_QODER` | 本包为可读副本 |
| M4 全量验收 / Lean / EPG pilot | `NOT_STARTED` | 不由本包宣告 |
