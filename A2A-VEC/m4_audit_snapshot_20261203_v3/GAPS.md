# 快照未闭合项（v3，必须随包阅读）

| 项 | 状态 | 证据/缺口 |
|---|---|---|
| C1 映射 | `CLOSED_BY_SUPPLEMENT` | `c1/TEST_MAP.md` 24/24；原任务卡仍 22/24，未改封板件 |
| C1 N 编号 | `CLOSED_BY_SUPPLEMENT` | `c1/N_MAP.md` N1–N17；原回执只到 N14 |
| C1 71/71 + rc | `CLOSED` | `c1/M3_RESULT.log` + `c1/TEST_EXIT_CODE`（历史） |
| C2 域/类 30 对 | `CLOSED` | 29 阻断、30 通过、缺失不伪造；`evidence/C2_THRESHOLD_TRACE.json` |
| C2 None 口径 | `CLOSED` | `zero_denominator` + `zero_denominator_policy` |
| C3 真实 router 回执 | `CLOSED` | `evidence/C3_ROUTER_RECEIPT.json`，`all_checks_ok=true` |
| C3 幂等 | `CLOSED` | 第二次 `IDEMPOTENT_OK`，`delta=0` |
| C3 DEDUP cap | `CLOSED` | 4 组 `min` 负例 |
| C4 锁外锚 | `CLOSED` | `BASELINE_ANCHOR.json` + 代码常量 |
| C4 篡改锁 | `CLOSED` | 改锁并同步改 manifest 仍失败 |
| C4 TOCTOU | `CLOSED` | `read_bytes_stable` 前后 stat + 单次读取 |
| C5 Qoder 首次实物审计 | `PENDING_QODER` | 本快照为可读副本 |
| M4 全量验收 / Lean / EPG pilot | `NOT_STARTED` | 不由本快照宣告 |
