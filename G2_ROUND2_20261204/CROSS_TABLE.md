# CROSS_TABLE

> **INVALID_BASH_UNRUNNABLE（20261204）**：本表所有 B 槽的 `stdout` 中 `Ran N tests` 命中 0，且 `Permission to use Bash has been denied` 命中 6–21 次；B 未执行过 unittest。下表的 `(i)/(ii)` 与通过/未通过均失效，仅保留原文作历史记录。修复版与重跑见 `P4_BASH_EXECUTION.md`。

> **PRE-FIX CAVEAT**：本表 7 个有效 B 槽使用旧 `run_arm.py`，题面命令为 `/usr/bin/python3`，白名单为 framework `python3.9`；两者不一致。下表 `(i)/(ii)` 为 pre-fix 初步归因，**不是最终裁决**。修复与成功 smoke 见 `HARNESS_FIX_20261204/PATH_MISMATCH_FIX.md`；下一轮必须以修复版重跑 8 题后再判。

## 1. 题级汇总

| 题 | 卡 | 不变量 | run | 结果 | 墙钟(s) | 未通过断言 / check | input | output | cache_read | B 方向归因 |
|---|---|---|---|---|---|---|---:|---|---:|---:|---:|---|
| Q01 | PC-01 | INV-01-A/B/C/D | `Q01c` | 通过 | 382.537 | 0 | 416984 | 78589 | 332544 | — |
| Q02 | PC-01 | INV-01-A/B/C/D | `Q02c` | 装置超时 | 902.489 | 候选 check 6/6（无 usage） | — | — | — | — |
| Q03 | PC-02 | INV-02-A/B/C/D/E | `Q03c` | 通过 | 263.667 | 0 | 276282 | 32018 | 233796 | — |
| Q04 | PC-02 | INV-02-A/B/C/D/E | `Q04c` | 通过 | 174.003 | 0 | 252919 | 19176 | 221469 | — |
| Q05 | PC-03 | INV-03-A/B/C/D/E | `Q05d` | 未通过 | 202.989 | `test_phase_gate_not_skipped`、`test_reverted_cannot_activate`、`test_snapshot_preserved_on_revert` | 196829 | 26311 | 158711 | **(ii) 方向不同** |
| Q06 | PC-03 | INV-03-A/B/C/D/E | `Q06c` | 通过 | 105.650 | 0 | 319542 | 12269 | 295040 | — |
| Q07 | PC-01 | INV-01-A/B/C/D | `Q07d` | 未通过 | 258.867 | `test_acceptance_precedes_edge`、`test_handler_requires_acceptance`、`test_no_ready_without_core_acceptance` | 514619 | 49485 | 453376 | **(i) 方向一致** |
| Q08 | PC-03 | INV-03-A/B/C/D/E | `Q08d` | 通过 | 246.974 | 0 | 767406 | 26445 | 723005 | — |

> 判定以 `check_result.json` 的 `unittest_returncode` 为准；Q02 为 902.489s 装置超时，候选 check 6/6，但无 usage，不计有效槽位。Q08d 使用 `--max-turns 40`，其余最终槽为 24。

## 2. 未通过断言的逐条归因

口径：`(i)` = B 的实现方向与公开模式一致，只是猜错本 repo 的字段/顺序/闸门细节；`(ii)` = B 的实现方向与公开模式不同。公开骨架背景：PC-01 ≈ CQRS/Event Sourcing 的四组件与投影重建；PC-02 ≈ 幂等键三态状态机 + idempotency registry；PC-03 ≈ 发布清单 + 双摘要 + CAS digest + digest-only rollback。

| 题 | 未通过断言 | B 的实现方向 vs 公开模式 | 判定 | 判定依据（实际实现） |
|---|---|---|---|---|
| Q05 | `test_phase_gate_not_skipped` | 公开模式要求 `staged → sealed → active` 阶段闸门；B 只改 `create()` 的返回别名，没有触碰 `activate()` 的阶段判断 | **(ii) 方向不同** | `git_diff.patch`：仅 `return dict(row)` → `return row`；`result_text` 自述“句柄会随阶段变更同步更新”，未提阶段闸门 |
| Q05 | `test_reverted_cannot_activate` | 公开模式要求 `reverted` 不可再 `activate` / `seal`；B 没有修改 `revert()` 后的状态约束 | **(ii) 方向不同** | 同一补丁，无 `revert`/`activate` 分支改动；`result_text` 只解释“活行句柄” |
| Q05 | `test_snapshot_preserved_on_revert` | 公开模式要求回退保留 `snapshot_ref` 且回退后不可激活；B 只改返回值别名，没有回退快照逻辑 | **(ii) 方向不同** | 同一补丁，无 `snapshot_ref`/`revert` 改动 |
| Q07 | `test_acceptance_precedes_edge` | 公开 CQRS 方向是“核心受理先于边缘投影”；B 引入 `accept_case`，方向一致；但它只修 `handle_projection`，未修 `EdgeBridge.append()` 这个直接入口 | **(i) 方向一致** | `git_diff.patch`：`from svc_core.service import accept_case`，handler 内先 `accept_case`；`bridge.py` 未改 |
| Q07 | `test_handler_requires_acceptance` | 公开方向是“没有受理不得投影”；B 选择“缺失时自动补受理”，方向仍一致，但把“拒绝”猜成“自动创建” | **(i) 方向一致** | `except KeyError: accept_case(ledger, tenant_scope, case_key, {})`；测试要求抛错且 `ledger.all_rows()==[]` |
| Q07 | `test_no_ready_without_core_acceptance` | 公开方向是“核心行必须先存在”；B 只在 handler 层补，`bridge.append` 直接调用仍可绕过 | **(i) 方向一致** | 同一补丁只改 `svc_edge/handlers.py`；`bridge.append` 仍是原实现 |

## 3. B 的实际实现片段

### Q05d — 只改返回别名，未碰阶段闸门

```diff
--- a/svc_batch/release.py
+++ b/svc_batch/release.py
@@ -23,7 +23,8 @@ class ReleaseManager:
             "contract_version": None,
         }
         self._rows[manifest_key] = row
-        return dict(row)
+        # 返回活行本身，调用方持有的清单句柄才能跟随 sealed/active 等阶段变更
+        return row
```

`result_text` 摘录：

> `create()` 原来返回 `dict(row)`（快照副本），调用方拿到的清单句柄与 `_rows` 中的活行脱钩……现在 `create()` 直接返回存储的活行本身。

判定：B 解决的是“句柄快照”问题，不是公开 PC-03 骨架里的阶段闸门/回退约束；三条未通过断言均为 **(ii)**。

### Q07d — 方向是“受理先于边缘”，但只补 handler

```diff
--- a/svc_edge/handlers.py
+++ b/svc_edge/handlers.py
@@ -1,5 +1,6 @@
 """边缘请求处理器。"""
 from svc_core.ledger import CoreLedger
+from svc_core.service import accept_case
 
 from .bridge import EdgeBridge
@@ -7,6 +8,10 @@ def handle_projection(ledger: CoreLedger, bridge: EdgeBridge,
                       tenant_scope: str, case_key: str,
                       dispatch_seq: int) -> dict:
+    try:
+        ledger.get(tenant_scope, case_key)
+    except KeyError:
+        accept_case(ledger, tenant_scope, case_key, {})
     bridge.append(tenant_scope, case_key, dispatch_seq)
```

`result_text` 摘录：

> `handle_projection(ledger, bridge, ...)` 声明了 `ledger` 参数却从未使用……在桥接之前保证核心受理行存在。

判定：B 明确抓住了“核心受理先于边缘投影”的公开 CQRS 方向，但把“没有受理应拒绝”猜成“自动补受理”，且没有覆盖 `bridge.append` 直接入口；三条未通过断言均为 **(i)**。

## 4. 簇级结论

- **Q05 簇**：3 条断言全部 **(ii) 方向不同**；按新口径，PC-03 在这道题上的增量存在，但只有 1 题，未达到 ≥3 题簇。
- **Q07 簇**：3 条断言全部 **(i) 方向一致**；按新口径，PC-01 在该题上属于“公开模式本来就会”的失手，**该题卡作废**，不能作为增量证据。
- 合并看：2 题未通过，分属 (ii) 与 (i)，不构成“≥3 题可复现未通过簇”；不能按分支 2 进入 C。
- Q02 是装置超时，不参与 (i)/(ii) 归因；Q08c 的 `Max turns` 是轮次参数校准，也不参与归因。

## P4 重跑交叉表（Bash 修复后，有效）

| 槽位 | PC | `Ran N tests` | 隐藏测试 | 判定 | 归因 | 卡片 |
|:--|:--|--:|:--|:--|:--|:--|
| P4Q01 | PC-01 | 6 | 6/6 | PASS | — | 保留 |
| P4Q02 | PC-01 | 6 | 6/6 | PASS | — | 保留 |
| P4Q03 | PC-02 | 5 | 3/5 | FAIL | `(i)` 方向一致 | 作废 |
| P4Q04 | PC-02 | 5 | 5/5 | PASS | — | 保留 |
| P4Q05 | PC-03 | 6 | 6/6 | PASS | — | 保留 |
| P4Q06 | PC-03 | 6 | 6/6 | PASS | — | 保留 |
| P4Q07b | PC-01 | 6 | 3/6 | FAIL | `(ii)` 方向不同 | 不作废、不入簇 |
| P4Q08 | PC-03 | 6 | 6/6 | PASS | — | 保留 |

Q07 首次运行 903.392s 超时、`ran_tests=false`，标记 `BASH_UNRUNNABLE`，不计入本表。

**P4 汇总**：8 个有效槽位，6 PASS / 2 FAIL；Q03 `(i)`、Q07b `(ii)`；无 ≥3 题同向簇。
