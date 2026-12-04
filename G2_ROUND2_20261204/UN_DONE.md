# 未做项声明

1. **Q02 有效槽位**：Q02c 在 902.489s 触发装置超时，`result.usage` 缺失。候选代码的隐藏 check 为 6/6，但按规则不计入 8 个有效槽位，也没有把它的 token 估算进均值。未用第二个 Q02 回合补 slot。
2. **P2 重命名**：审计方已在 `[HE-G2-ROUND2-JUDGE-20261204]` 撤回该建议；本轮确认不执行，保留 `replay_state`，见 `P2_RENAME_NOTE.md`。
3. **C 臂**：未启动。原因见 `JUDGMENT_BOOK.md`：有效槽位 7/8，未形成 ≥3 题未通过簇。
4. **正式题库**：8 道均为探针题，未写入正式题库；未触碰 holdout / candidate / golden_v22 / prod ledger / `eval/RUN.lock` / A2A-VEC v5 冻结文件。
5. **全量生成**：未做；未创建 `pattern_lib/`。
6. **并发首跑**：Q05c / Q07c 在并发压力下进程被系统终止、无 manifest；已分别用 Q05d / Q07d 单跑补齐。未把无 manifest 的并发回合计入结果。
7. **历史快照**：`G2_PROBE_20261204/harness/`、`G2_BONLY_PROBE_20261204/harness/` 未覆盖；`harness_fix/` 是独立副本。
8. **Q08 轮次差异**：Q08d 使用 `--max-turns 40`，其余最终槽为 24；差异已在 `run_manifest.json` 与 `EXECUTION_RECEIPT.md` 标注。Q08c 的 24 轮 `Max turns` 只作校准，不作题目结论。

## P4 更新（20261204）

1. **P4 Q02**：已重跑并通过（6/6）；旧 Q02c 的 902.489s 超时只作历史记录。
2. **P4 Q07**：首次 903.392s 超时、`ran_tests=false`，标记 `BASH_UNRUNNABLE`，不计有效槽位；Q07b 单跑 688.248s、`ran_tests=true`，补足第 8 槽，隐藏 3/6 失败。
3. **P4 有效槽位**：8 / 8；6 PASS / 2 FAIL（Q03、Q07b）。Q03 `(i)`、Q07b `(ii)`；没有 ≥3 题同向簇。
4. **C 臂**：未启动；判读为停止，不扩题、不进入全量生成。
5. **P4 轮次**：8 个有效槽均 `max_turns=40`；Q07b 为 `60`（仅重试槽），其余与 P4 一致。Q07 超时槽也使用 40。
6. **可见 smoke test**：8 个 base 各加入 `tests/test_harness_smoke.py`，只验证 Bash/unittest 可执行，不暴露隐藏断言；`tests/` 受 `check_code.py` 保护。
7. **旧轮**：第二轮旧 B 槽和旧 `(i)/(ii)` 全部标 `INVALID_BASH_UNRUNNABLE`，不再用于结论；第一轮 6/6 不受影响（第一轮 `python_abs` 与题面同为 `/usr/bin/python3`）。

## 定稿判据（20261204 追加）

- `run_arm.py` 已采用 `[HE-G2-DETECT-IMPL-20261204]` 的 `P1/P2/P3`；`P1` 为唯一充分条件，`N>=1`，且先解码 codebuddy JSON 事件流。
- T1/T1b/T2/T3/T4/T5/T6 验收 7/7；旧第二轮 8 个最终槽位 `p1_test_executed=false`；P4 8 个有效槽位 `p1_test_executed=true`、`p1_ran_n=1`。
- 未重跑 B 臂：只对既有 `stdout.json` 用新判据重算；隐藏测试仍由 `check_code.py` 在 workspace 外执行。
