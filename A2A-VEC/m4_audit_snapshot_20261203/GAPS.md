# 快照未闭合项（必须随包阅读）

| 项 | 状态 | 证据/缺口 |
|---|---|---|
| C1 映射 | `COMPLETE_BY_SUPPLEMENT` | `TEST_MAP.md` 24/24；任务卡原件仍 22/24；未改封板件 |
| C1 N 编号 | `COMPLETE_BY_SUPPLEMENT` | `N_MAP.md` N1–N17；回执只写 N1–N14 |
| C1 71/71 | `CANONICAL_SELECTED` | `RUN_RECORD.md` 指认 `M3_RESULT.log` 0.123s；回执 0.060s 非 canonical |
| C2 域/类 29/30 | `NOT_CLOSED` | 任务卡只有 exploit/explore/overall 三层；未见 domain/class 维度与 29/30 边界测试 |
| C3 真实 router 回执 + DEDUP cap | `PARTIAL` | 单测有 `test_conflict_penalty...`；无独立真实 router 机读回执；DEDUP 10 按 ERR-20261203-003 为 cap，需源码行+“收紧后不再放宽”负例 |
| C4 锁外锚 + TOCTOU | `NOT_CLOSED` | `integrity_manifest.json` 含 `BASELINE.lock` 自身 sha；锁外锚/篡改锁/TOCTOU 未在快照中 |
| C5 首次实物审计 | `PENDING_QODER` | 本快照即可读副本；Qoder 首审后以实物矛盾为准 |
| 交接 `solve_elapsed_s` | `UNMEASURED` | 8 行均为 `null`；index 的 `elapsed_s` 是 verify/Lean 编译耗时，不是求解耗时 |
| 71/71 exit code | `LOG_ONLY` | 日志末行 `OK`，无独立 rc 文件 |
