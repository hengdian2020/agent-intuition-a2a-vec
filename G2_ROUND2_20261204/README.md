# G2 Round 2 — 题面去泄漏 + 断言强化 + B 臂复探

本目录是 `[HE-G2-ROUND2-20261204]` 的完整交付，承接 `[HE-G2-BONLY-PROBE-20261204]` 的停止判定与审计方改造项。

## 1. 结果摘要

- 8 个题面已改为“只描述可观测现象”，不写规则、不变量、顺序、闸门名称；逐题泄漏自证见 `QUESTIONS.md`。
- 8 套隐藏测试的 `assert` 调用数均不少于对应不变量数；矩阵见 `TEST_MATRIX.md`。
- 变异探针：每个 base 触发预期断言，每个 reference 通过；见 `evidence/MUTATION_SUMMARY.stdout` 与 `evidence/MUTATION/`。
- **旧 B 臂结果整体失效**：第二轮旧 8 槽的 `stdout` 中 `Ran N tests` 命中 0、`Permission to use Bash has been denied` 命中 6–21；B 未执行过测试。旧“5 通过 / 2 未通过”与 `(i)/(ii)` 已标 `INVALID_BASH_UNRUNNABLE`，只保留原文作历史记录。
- **P4 重跑（修复后）**：8 个有效槽位，6 通过、2 未通过（Q03、Q07b）；Q07 首次超时 `BASH_UNRUNNABLE`，Q07b 单跑 688.248s 补足。Q03 为 **(i) 方向一致**（卡片作废）；Q07b 为 **(ii) 方向不同**。无 ≥3 题同向可复现簇，不进入 C 臂、不扩题。详见 `P4_RERUN_RESULTS.md`、`CROSS_TABLE.md`、`JUDGMENT_BOOK.md`。
- **pre-fix 标记**：旧 B 槽与旧 `(i)/(ii)` 均已作废，不再用于最终裁决。

## 2. 六项交付对照

| # | 交付 | 位置 |
|---|---|---|
| 1 | 8 题面 + 泄漏自证 | `QUESTIONS.md`、`issues/Q01.md`–`Q08.md` |
| 2 | 强化隐藏测试 + 变异探针 stdout | `tests/Q01`–`Q08`、`evidence/MUTATION_SUMMARY.stdout`、`evidence/MUTATION/` |
| 3 | B 臂 8 格执行留证（P4 修复后） | `run/P4Q01`–`P4Q06`、`P4Q07b`、`P4Q08`；Q07 首次超时留 `P4Q07_timeout`；汇总见 `P4_RERUN_RESULTS.md`、`EXECUTION_RECEIPT.md` |
| 4 | token / 墙钟表 + 对照 + 预估 | `TOKEN_AND_WALL.md` |
| 5 | P0–P4 落地自检 | `P0_NETWORK_BLOCK.md`、`P1_BOOTSTRAP_CLEANUP.md`、`P3_EDIT_PERMISSION.md`、`P4_BASH_EXECUTION.md`、`P2_RENAME_NOTE.md`、`harness_fix/`、`evidence/HARNESS/` |
| 6 | 未做项声明 | `UN_DONE.md` |

## 3. 逐格证据

每个 run 目录包含：
- `run_manifest.json`（argv、prompt sha、cwd、isolation、bootstrap、usage、result_text）；
- `stdout.json` / `stderr.log`；
- `git_diff.patch`、`git_status.txt`；
- `check_result.json` / `check_result.stdout`；
- `runner.out` / `runner.err`。

P4 的 Q07 首次运行 `timed_out=true`、`exit_code=-9`、`ran_tests=false`、`slot_status=BASH_UNRUNNABLE`，保留在 `run/P4Q07_timeout`，不计有效槽位；Q07b 单跑 `exit_code=0`、`ran_tests=true`、688.248s，补足第 8 槽。P4 全部槽位 `max_turns=40`；Q07b 为 `60`。校准见 `EXECUTION_RECEIPT.md`。

## 4. 关键数字

- P4 8 个有效槽位 input：**4,359,421**；output：**270,030**；cache_read：**4,006,635**；墙钟：**2,170.339s**。
- 单题均值：input **544,928**；output **33,754**；墙钟 **271.292s**。
- 含 Q07 首次超时的观测墙钟：**3,073.731s**。
- 32 槽外推（仅观测外推，不是预算授权）：`544,928 × 32 ≈ 17.44M` input；区间约 8.71M–34.88M。

## 5. 边界

- 未创建 `pattern_lib/`、未做全量生成、未跑 C 臂、未触碰 holdout / candidate / golden_v22 / prod ledger / `eval/RUN.lock` / A2A-VEC v5 冻结文件。
- 探针题不进入正式题库；`G2_PROBE_20261204/harness/` 与 `G2_BONLY_PROBE` 历史快照未被覆盖。
- codebuddy gateway 密码不在任何文件中。

## 6. 目录

```text
G2_ROUND2_20261204/
├── README.md / JUDGMENT_BOOK.md / EXECUTION_RECEIPT.md
├── CROSS_TABLE.md / ISOLATION_TABLE.md / TOKEN_AND_WALL.md
├── QUESTIONS.md / TEST_MATRIX.md / UN_DONE.md
├── P0_NETWORK_BLOCK.md / P1_BOOTSTRAP_CLEANUP.md / P3_EDIT_PERMISSION.md / P4_BASH_EXECUTION.md / P2_RENAME_NOTE.md
├── P4_RERUN_RESULTS.md
├── DETECT_IMPL.md / P4_DETECT_TABLE.md
├── issues/            # 8 题面
├── tests/             # 8 套隐藏测试（只读）
├── base/ reference/   # 8 组对照
├── harness/           # run_arm.py / check_code.py / sitecustomize.py / selftests
├── harness_fix/       # P0–P4 的独立 FIX 包副本与原始证据
├── evidence/          # mutation / P0 / P1
├── run/               # 8 格 + 校准
└── tools/             # mutation_probe.py
```
