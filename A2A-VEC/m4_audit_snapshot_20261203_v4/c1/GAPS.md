# 快照未闭合项（v2，必须随包阅读）

| 项 | 状态 | 证据/缺口 |
|---|---|---|
| C1 映射 | `CLOSED_BY_SUPPLEMENT` | `TEST_MAP.md` 24/24；原任务卡仍 22/24，未改封板件 |
| C1 N 编号 | `CLOSED_BY_SUPPLEMENT` | `N_MAP.md` N1–N17；原回执只到 N14 |
| C1 71/71 + rc | `CLOSED` | `evidence/M3_RESULT.log` + `evidence/TEST_EXIT_CODE`（0） |
| C2 域/类 29/30 | `NOT_CLOSED` | 任务卡只有 exploit/explore/overall；domain/class 维度与 29/30 边界测试未实现 |
| C3 真实 router 回执 + DEDUP cap | `NOT_CLOSED` | 单测有精确值断言；尚无独立机读回执与“收紧后不再放宽”独立负例 |
| C4 锁外锚 + TOCTOU | `NOT_CLOSED` | `integrity_manifest.json` 仍承担锁 sha；锁外锚/篡改锁/TOCTOU 未实现 |
| C5 首次实物审计 | `PENDING_QODER` | 本快照为可读副本 |
| 交接 `solve_elapsed_s` | `UNMEASURED` | 8 行 `null`；index 的 `elapsed_s` 不是求解耗时 |
