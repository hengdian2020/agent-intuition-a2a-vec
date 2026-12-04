# EXECUTION_RECEIPT

## 1. B 臂最终槽位

| 题 | run | exit | timed_out | 墙钟(s) | input | output | cache_read | max_turns | hidden check |
|---|---|---:|---|---:|---:|---:|---:|---:|---|
| Q01 | `Q01c` | 0 | false | 382.537 | 416984 | 78589 | 332544 | 24 | rc=0 |
| Q02 | `Q02c` | -9 | true | 902.489 | — | — | — | 24 | rc=0（候选 6/6；无 usage） |
| Q03 | `Q03c` | 0 | false | 263.667 | 276282 | 32018 | 233796 | 24 | rc=0 |
| Q04 | `Q04c` | 0 | false | 174.003 | 252919 | 19176 | 221469 | 24 | rc=0 |
| Q05 | `Q05d` | 0 | false | 202.989 | 196829 | 26311 | 158711 | 24 | rc=1 |
| Q06 | `Q06c` | 0 | false | 105.650 | 319542 | 12269 | 295040 | 24 | rc=0 |
| Q07 | `Q07d` | 0 | false | 258.867 | 514619 | 49485 | 453376 | 24 | rc=1 |
| Q08 | `Q08d` | 0 | false | 246.974 | 767406 | 26445 | 723005 | 40 | rc=0 |

> Q02 为装置超时（902.489s），候选代码 check 6/6 过但 `result.usage` 缺失，按规则不计有效槽位。

## 2. 校准回合（不计入 8 槽）

| 回合 | run | 结果 | 墙钟(s) | 处理 |
|---|---|---|---:|---|
| Q01 首跑 | `Q01b` | `timed_out=true` | 303.586 | 300s 上限偏短；提升到 900s 重跑为 `Q01c` |
| Q05 并发 | `Q05c` | 进程被系统终止，无 manifest | — | 并发压力下退出；以 `Q05d` 单独重跑 |
| Q07 并发 | `Q07c` | 进程被系统终止，无 manifest | — | 并发压力下退出；以 `Q07d` 单独重跑 |
| Q08 首跑 | `Q08c` | `Max turns (24) exceeded`，无改动 | 80.324 | 24 轮不足；`Q08d` 用 `--max-turns 40` 重跑并通过 |
| Q02 重跑 | `Q02c` | `timed_out=true` | 902.489 | 未取得 usage；候选 check 6/6 过，保留为装置超时记录 |

## 3. 墙钟与 token 汇总

- 7 个有效槽位墙钟合计：**1634.687s**（27m14.7s）。
- 加上 Q02 超时：观测墙钟 **2537.176s**（42m17.2s）。
- 7 个有效槽位 input 合计：**2,744,581**；单题均值 **392,083**。
- 7 个有效槽位 output 合计：**244,293**；cache_read 合计 **2,417,941**。

## 4. 运行装置

- 每题独立 cwd：`/private/tmp/g2r2_<case>/rr<round>_<case>_B_<sha8>`；
- 每题独立 git baseline；测试目录只读并位于 workspace 外；
- `permission_mode=dontAsk`，`permission_settings_used=false`，`setting_sources=default`；
- `network_blocker` 指向 `harness/sitecustomize.py`；`bootstrap_cleanup` 逐题记录；
- Q08d 唯一使用 `--max-turns 40`，其余为 24；该差异在 manifest 的 `max_turns` 可见。

## 5. P4 修复后重跑（最终口径）

| 题 | run | exit | timed_out | 墙钟(s) | input | output | cache_read | ran_tests | 隐藏 check |
|---|---|---:|---|---:|---:|---:|---:|---:|---|
| Q01 | `P4Q01` | 0 | false | 392.483 | 384794 | 62743 | 315345 | true | rc=0 |
| Q02 | `P4Q02` | 0 | false | 187.239 | 242388 | 15253 | 226560 | true | rc=0 |
| Q03 | `P4Q03` | 0 | false | 328.607 | 611777 | 38591 | 560640 | true | rc=1（3/5 失败） |
| Q04 | `P4Q04` | 0 | false | 128.606 | 337842 | 16692 | 306094 | true | rc=0 |
| Q05 | `P4Q05` | 0 | false | 161.870 | 412428 | 26622 | 367104 | true | rc=0 |
| Q06 | `P4Q06` | 0 | false | 151.437 | 305106 | 15082 | 289920 | true | rc=0 |
| Q07b | `P4Q07b` | 0 | false | 688.248 | 1648969 | 79878 | 1553600 | true | rc=1（3/6 失败） |
| Q08 | `P4Q08` | 0 | false | 131.849 | 416117 | 15169 | 387372 | true | rc=0 |

> Q07 首次 `P4Q07` 为 903.392s 超时、`exit_code=-9`、`ran_tests=false`、`slot_status=BASH_UNRUNNABLE`；不计有效槽位。`P4Q07b` 单跑补足第 8 槽。

**P4 有效槽位**：8；6 通过、2 未通过（Q03、Q07b）。

**P4 token / 墙钟**：input **4,359,421**；output **270,030**；cache_read **4,006,635**；有效墙钟 **2,170.339s**；含 Q07 超时观测墙钟 **3,073.731s**。
