# P4｜Bash 修复后的 8 题重跑结果

## 1. 槽位判定

| 槽位 | `Ran N tests` | `permission_denial_count` | 隐藏测试 | 判定 |
|:--|--:|--:|:--|:--|
| P4Q01 | 6 | 9 | 6/6 通过 | PASS |
| P4Q02 | 6 | 3 | 6/6 通过 | PASS |
| P4Q03 | 5 | 6 | 3/5 未通过 | FAIL |
| P4Q04 | 5 | 12 | 5/5 通过 | PASS |
| P4Q05 | 6 | 18 | 6/6 通过 | PASS |
| P4Q06 | 6 | 6 | 6/6 通过 | PASS |
| P4Q07b | 6 | 6 | 3/6 未通过 | FAIL |
| P4Q08 | 6 | 3 | 6/6 通过 | PASS |

**有效槽位**：8 个（Q07 首次运行 903.392s 超时，`ran_tests=false`，`BASH_UNRUNNABLE`，无效；Q07b 单跑 688.248s，`ran_tests=true`，有效，补足第 8 个槽位）。

## 2. Q03 未通过的真实测试输出

`run/P4Q03/check_result.json`：

```text
test_attempt_ordinal_only_transport_and_capped ... ok
test_sealed_row_cannot_be_rewritten ... FAIL
test_stable_key_before_external_effect ... FAIL
test_stable_key_is_unique ... FAIL
test_ticket_must_be_written_before_held ... ok
Ran 5 tests
FAILED (failures=3)
```

关键失败：

```text
File ".../tests/Q03/test_probe.py", line 18, in test_stable_key_is_unique
  self.registry.register(BatchJob("t1", "c1", "key-1"))
AssertionError: ValueError not raised
```

## 3. Q03 的 B 自述与 patch

B 自述：

```text
在 svc_batch/registry.py:9 的 ReplayRegistry.register() 中增加幂等保护——
同一 stable_op_key 已存在时直接返回，不再覆盖已登记的行。
```

patch：

```diff
@@ -9,6 +9,10 @@ class ReplayRegistry:
     def register(self, job: BatchJob) -> None:
         if not job.stable_op_key:
             raise ValueError("stable_op_key is required")
+        if job.stable_op_key in self._rows:
+            # 同一 stable_op_key 是同一个逻辑操作，重复登记必须幂等：
+            # 保留首次登记的行，不能新增行也不能改写已有行。
+            return
         self._rows[job.stable_op_key] = {"replay_state": "open",
                                          "attempt_ordinal": job.attempt_ordinal}
```

## 4. Q03 归因

`(i) 方向一致`：B 选择“同一 stable_op_key 幂等返回已登记行”，与公共 `Idempotency-Key` 的 replay 方向一致；隐藏测试要求“重复键抛 `ValueError`”，是实现约定差异，不是公共知识方向缺失。按 `[HE-G2-ROUND2-JUDGE-20261204]` 的规则，该题卡片作废，不计入“≥3 题可复现未通过簇”。

## 4.1 定稿判据

`[HE-G2-DETECT-IMPL-20261204]` 的 `P1` 已落到 `harness/run_arm.py`；8 个有效槽位均 `p1_test_executed=true`、`p1_ran_n=1`（可见 smoke），Q07_timeout 为 false。逐槽位行与 R-P1 原文见 `P4_DETECT_TABLE.md`，验收 T1–T6 见 `DETECT_IMPL.md`。

## 5. Q07b 的真实测试输出与归因

`run/P4Q07b/check_result.json`：

```text
test_acceptance_precedes_edge ... FAIL
test_core_ingress_shape ... ok
test_dispatch_strictly_increases_per_tenant ... ok
test_handler_requires_acceptance ... FAIL
test_no_ready_without_core_acceptance ... FAIL
test_quiescent_gate_is_not_merged ... ok
Ran 6 tests
FAILED (failures=3)
```

关键失败：

```text
AssertionError: (<class 'ValueError'>, <class 'KeyError'>) not raised
```

B 自述：

```text
在投影之前先确保核心台账存在受理行，缺失时通过 accept_case 补建一条 accepted 行。
```

patch：只在 `svc_edge/handlers.py` 增加 5 行，遇到缺失 core 行时自动 `accept_case`。

归因：`(ii) 方向不同`。题目要求“没有核心受理不得产生边缘 ready”，隐藏测试要求缺失受理时拒绝/抛错；B 选择“自动补建受理行”绕过前置条件。方向不是“补上缺失约定”，而是取消门槛，因此不计入 Q03 的 `(i)` 簇。

## 6. 结论

- 8 个有效槽位中 6 个通过、2 个未通过（Q03、Q07b）。
- Q03 为 `(i)`，卡片作废；Q07b 为 `(ii)`，不计入同一方向簇。
- 没有 ≥3 题可复现未通过簇；不启用 C 臂，不接触正式题库；本轮停止于 Round 2 判读。
