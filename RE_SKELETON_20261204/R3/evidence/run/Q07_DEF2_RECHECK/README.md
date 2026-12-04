# Q07_DEF2_RECHECK

本目录不是新的模型运行，而是对 `RETRY_Q07` 现有模型产物的**补断言复算**。

- 原判定：`EXECUTED`（旧 A1-D3 未覆盖 `c = limit-1`）。
- 新判定：`ASSERT_FAIL`（补强 A1-D3 后，B 臂在 `c=4, limit=5` 抛 `HopCeiling_5934`）。
- 失败断言：`A1_D3_Q07`。
- 复算入口：`recheck_def2.json`。
- 原模型证据：`../RETRY_Q07/`。
