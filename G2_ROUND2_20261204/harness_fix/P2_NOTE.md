# P2：`replay_state` → `registry_state`（未做）

审计建议：PC-02 的 `replay_state` 改名 `registry_state`，同步 `CONV-04` 与任务卡，然后重跑 G1.2 关键词搜索。

本次未执行，原因：

- P2 是可选命名项，不影响 P0/P1/P3 的合并前置安全。
- 改名会触及已发布的 `CARRIER_STEP1_M4BUDGET_20261204/` 中的 PC-02、CONV-04 和任务卡；若直接改历史包，会破坏其 `MANIFEST_SHA256.txt` 与既有回执。
- 改名后应重跑 G1.2 搜索，否则无法判断旧词残留；这是一次独立的题库文本变更，不宜夹在 harness 修正包里静默完成。

建议在合并后单独开一个命名变更单，范围：

1. `PC-02` 的 `replay_state` → `registry_state`；
2. `CONV-04` 同步；
3. 任务卡同步；
4. 重跑 G1.2 搜索并记录旧词命中数；
5. 更新对应 manifest。

在此之前，`replay_state` 保持原样，避免半改名状态。
