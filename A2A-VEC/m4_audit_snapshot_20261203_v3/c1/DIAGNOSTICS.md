# C1 诊断性失败记录（非 canonical）

本目录保留两次**未通过**的重跑，用于说明测试入口的两个前置条件；它们不是 71/71 结论，也不是 canonical 证据。

| 文件 | 退出码 | 原因 | 处置 |
|---|---:|---|---|
| `M3_RESULT_snapshot_incomplete.log` / `TEST_EXIT_CODE_snapshot_incomplete.txt` | 1 | 旧 M4 只读快照缺 `a2a_vec/anchors.py`，导入即失败 | 改用完整源码重跑 |
| `M3_RESULT_wrong_cwd.log` / `TEST_EXIT_CODE_wrong_cwd.txt` | 1 | 在 `a2a_vec/` 内执行，测试夹具用 `a2a_vec/calibration/...` 相对路径，找不到校准文件；1 failure + 1 error | 改回项目根目录执行 |

canonical 见 `evidence/M3_RESULT.log` 与 `evidence/TEST_EXIT_CODE`（rc=0）。两次失败都**不是** 71 条测试断言失败，不能拿来声称或否定 71/71。
