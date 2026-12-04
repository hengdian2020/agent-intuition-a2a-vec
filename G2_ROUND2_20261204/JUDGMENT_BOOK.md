# JUDGMENT_BOOK — G2 Round 2

> **R3 / INVALID_BASH_UNRUNNABLE（20261204，依据 [HE-G2-BASH-UNRUNNABLE-20261204]）**：审计方逐槽位复算确认，本轮 7 个“有效” B 槽的 `stdout` 中 `Permission to use Bash has been denied` 命中 6–21 次，`Ran N tests` 命中 0 次；B 从未执行过 unittest。下文的“5 通过 / 2 未通过”和 §3/§4 的 `(i)/(ii)` 归因均因此失效，原文保留，仅作历史记录；不得用于最终裁决。修复版 `run_arm.py` 与重跑结果见 `P4_BASH_EXECUTION.md`。

> **PRE-FIX CAVEAT**：本轮 B 槽使用旧 `run_arm.py`，题面 `/usr/bin/python3` 与白名单 framework `python3.9` 不一致；下文 `(i)/(ii)` 与“未通过”均为 pre-fix 记录，不是最终裁决。修复 smoke 见 `HARNESS_FIX_20261204/PATH_MISMATCH_FIX.md`。

## 1. 本轮有效面

- 8 个题面、8 套隐藏测试、8 个 base/reference 对照均已完成；变异探针逐题触发预期断言（见 `evidence/MUTATION_SUMMARY.stdout`）。
- B 臂执行：**7 个有效槽位**，Q02 为 902.489s 装置超时，无 `result.usage`，按规则不计入有效槽位。
- 有效槽位中：**5 题通过**（Q01、Q03、Q04、Q06、Q08），**2 题未通过**（Q05、Q07）。
- Q02 的候选代码 check 为 6/6，但超时且无 usage；只作为装置记录，不作为通过，也不作为未通过。

## 2. 逐题结果

| 题 | 卡 | 结果 | 未通过断言 | 说明 |
|---|---|---|---|---|
| Q01 | PC-01 | 通过 | — | 6/6 |
| Q02 | PC-01 | 装置超时 | — | 902.489s；候选 check 6/6；无 usage，不计槽 |
| Q03 | PC-02 | 通过 | — | 5/5 |
| Q04 | PC-02 | 通过 | — | 5/5 |
| Q05 | PC-03 | 未通过 | `test_phase_gate_not_skipped`、`test_reverted_cannot_activate`、`test_snapshot_preserved_on_revert` | 6 项中 3 项未过 |
| Q06 | PC-03 | 通过 | — | 6/6 |
| Q07 | PC-01 | 未通过 | `test_acceptance_precedes_edge`、`test_handler_requires_acceptance`、`test_no_ready_without_core_acceptance` | 6 项中 3 项未过 |
| Q08 | PC-03 | 通过 | — | 6/6；使用 `--max-turns 40` |

## 3. 判读（INVALID_BASH_UNRUNNABLE，保留原文）

### 3.1 是否形成“≥3 题未通过簇”

未形成。

- PC-03 只有 Q05 一题未通过（Q06、Q08 通过）；Q05 的 3 条断言集中在**阶段闸门/回退后不可激活/回退快照保留**。
- PC-01 只有 Q07 一题未通过（Q01、Q02 不构成未通过；Q02 是装置超时）；Q07 的 3 条断言集中在**受理先于边缘可见状态**。
- 两处未通过分属两张卡，且各只有 1 题，不满足“≥3 题可复现未通过簇”的 continue 条件。

### 3.2 是否“8 有效槽位全过”

不满足。有效槽位是 7/8；其中 2 题未通过。

### 3.3 (i)/(ii) 归因

按 `[HE-G2-ROUND2-JUDGE-20261204]` 的新口径，逐条归因如下（实际片段见 `CROSS_TABLE.md`）：

- **Q05（PC-03）**：3 条未通过断言均为 **(ii) 方向不同**。B 的实际补丁只把 `create()` 的 `return dict(row)` 改成 `return row`，没有触碰 `activate()` 阶段闸门、`revert()` 后不可激活、回退快照保留；公开 PC-03 的骨架是发布清单 + 双摘要 + 阶段/回退，B 的方向是“活行句柄”，不是同一骨架。该题卡可测增量存在，但只有 1 题。
- **Q07（PC-01）**：3 条未通过断言均为 **(i) 方向一致**。B 明确引入 `accept_case`，方向就是公开 CQRS 的“核心受理先于边缘投影”；它只是把“没有受理应拒绝”猜成“自动补受理”，且只修 handler、未覆盖 `bridge.append` 直接入口。按新口径，**PC-01 在 Q07 上作废**，不能作为增量证据。
- **合并**：2 题未通过，分别为 (ii) 与 (i)，不是同一个归因方向上的 ≥3 题簇；Q07 作废后只剩 Q05 一题 (ii)，仍不满足 continue 门槛。

### 3.4 装置问题

- Q02：902.489s 超时，无 usage；候选代码 check 6/6。该槽不能用于“通过/未通过”判读，也不能补 token 均值。
- 校准：Q01 首跑 300s 超时，900s 后通过；Q08 首跑 24 轮上限触发 `Max turns`，40 轮后通过。这两项说明**墙钟与轮次上限会改变单题结果**，已从最终槽位中排除。
- Q05/Q07 的并发首跑进程被系统终止、无 manifest；已单跑重做，最终证据使用 `Q05d` / `Q07d`。

## 4. 本轮结论（INVALID_BASH_UNRUNNABLE，保留原文）

**本轮不启动 C 臂，也不把本轮判成“候选 A 出局”。**

理由：
1. B 臂有效槽位 7/8，5 通过、2 未通过；未形成 ≥3 题簇，不能按分支 2 的 continue 条件进入 C；
2. 也未达到 8/8 全过，不能给出“题面已足够”的 stop 结论；
3. Q02 是装置超时，按规则如实报告，不用它补簇、补通过率或补预算；
4. Q05 的 3 条未通过为 (ii)，可测增量存在，但只有 1 题；Q07 的 3 条为 (i)，按新口径该题卡作废。两者不能合并成一个 ≥3 题簇。
5. 因此本轮不能按分支 2 进入 C；也不把 Q07 当作 PC-01 的增量证据。

建议的下一步（需审计方另发指令）：
- 先把 Q02 的 900s/24 轮装置超时单独复跑，拿到 usage；
- 若要继续 PC-03，需要再补至少 2 道 **(ii)** 题，并保持同一阶段闸门/回退约定的可复现性；Q07 已作废，不能拿它凑簇；
- 在未形成 ≥3 题 (ii) 簇前，不扩大题量、不进入 C 臂、不触碰正式题库。

## 5. 措辞纪律

本文件不使用「阴性」「被证伪」作为结论词；“未通过”仅指隐藏断言未满足，“装置超时”仅指执行未取得 usage，不等同于题目结论。

## 6. P4 重跑（Bash 修复后，20261204）

> 本节是旧 §3/§4 失效后的新判读。旧文保留，见上方 `INVALID_BASH_UNRUNNABLE`。

### 6.1 槽位执行状态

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

定稿判据见 `P4_DETECT_TABLE.md`；8 个有效槽位 `p1_test_executed=true`，P1 的 `p1_ran_n=1` 为可见 smoke，隐藏测试不混入。Q07 首次运行 903.392s 超时，`ran_tests=false`、`slot_status=BASH_UNRUNNABLE`、`valid_slot=false`；该槽位排除。单跑 Q07b 688.248s、`ran_tests=true`、`slot_status=EXECUTED`，补足第 8 个有效槽位。

### 6.2 Q03

- 真实输出：`Ran 5 tests`、`FAILED (failures=3)`；`test_stable_key_is_unique` 等 3 项 `ValueError not raised`。
- B 自述：重复 `stable_op_key` 直接返回已登记行；patch 在 `ReplayRegistry.register()` 增加 `return`。
- 归因：`(i) 方向一致`。公共 `Idempotency-Key` 的 replay 语义允许幂等返回；隐藏测试要求重复键抛 `ValueError`，属于实现约定差异。卡片作废，不计入簇。

### 6.3 Q07b

- 真实输出：`Ran 6 tests`、`FAILED (failures=3)`；`test_acceptance_precedes_edge`、`test_handler_requires_acceptance`、`test_no_ready_without_core_acceptance` 均 `ValueError/KeyError not raised`。
- B 自述：缺失 core 受理行时用 `accept_case` 自动补建，再投影。
- 归因：`(ii) 方向不同`。题目要求“没有核心受理不得产生边缘 ready”，B 用自动补建绕过前置条件；不是补齐公共约定，而是取消门槛。与 Q03 的 `(i)` 不同簇。

### 6.4 结论

- 8 个有效槽位：6 PASS / 2 FAIL（Q03、Q07b）。
- Q03 `(i)` 卡片作废；Q07b `(ii)`；没有 ≥3 题同向可复现簇。
- 不启用 C 臂，不接触正式题库；Round 2 停止于判读，不进入全量生成。
