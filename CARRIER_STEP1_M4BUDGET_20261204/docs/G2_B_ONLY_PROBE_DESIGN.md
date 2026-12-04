# G2 B-only 难度带探针设计书

- 状态：**设计与装置说明，未执行**。
- 依赖：`G1.2` 通过（候选卡经 ≥3 专有成分检索否证）后，才允许进入本探针。
- 范围：只做 **B 臂**（无候选卡、无模式库提示）；**不跑 A/C 臂**，不碰 holdout，不建 `pattern_lib/`，不宣布 G2 通过。
- 目的：确认 B 是否**因缺少本项目约定而失手**，而不是因为看不懂合成 repo、不会读 issue、工具被拒或测试装置故障。

## 1. 探针槽位与最小样本

- 建议 **6–8 个 dev 探针槽位**；槽位编号 `Q01…Q08`，具体题面、bug、issue 文案由 G1.2 通过后另批，本文不生成正式题面。
- 每个槽位只绑定 1 张候选卡的一个不变量（`INV-01-*` / `INV-02-*` / `INV-03-*`），不得在同一槽位叠加多张卡。
- B 臂只收到：合成 repo 快照、issue 文本、运行测试的命令；**不收到**候选卡、`CONVENTIONS.md` 摘录、模式名、`pattern_lib/` 路径、隐藏测试文件。
- 每槽位 `k=1`；不重试；若工具拒绝或装置错误，标记 `INVALID`，不得改参数重跑后择优。

## 2. 每个槽位的可执行链路

固定使用本派工交付的装置：

1. `harness/run_arm.py --arm B --case Qxx --round <rid> --repo <repo_snapshot> --prompt <issue.txt> --out <out>`。
   - `run_arm.py` 已固定：`--no-session-persistence` 且不传 `--session-id`；唯一 cwd basename；`sitecustomize.py` 禁网；前后 `~/.workbuddy/skills` 与 `~/.workbuddy/memory` 复算。
2. 模型结束后，由审计方在**独立进程**运行 `harness/check_code.py --workspace <cwd> --tests <read-only hidden tests> --json-out <result.json>`；测试目录在 workspace 外且只读。
3. 保存：
   - `run_manifest.json`（argv、cwd basename、usage、`requestModelId`、session/log 增量、skills/memory 前后 sha）；
   - `stdout.json` / `stderr.log`；
   - `check_code` 的 `result.json`（`exit_code`、`patch_lines`、`changed_files`、`test_sha256_*`、`protected_changes`）；
   - `git -C <cwd> diff` 原文（仅用于人工归因，不进入模型提示）。

## 3. 每槽位记录字段

| 字段 | 取值/说明 |
|---|---|
| `case_id` | `Q01…Q08` |
| `bound_invariant` | 如 `INV-01-C`；一个槽位只一个 |
| `requestModelId` | 必须等于 `space-bunny`；不等即 `INVALID` |
| `usage` | 从 `result.usage` 取 `input_tokens` / `output_tokens` / `cache_read_input_tokens` |
| `num_turns`, `duration_ms`, `total_cost_usd` | 原样记录 |
| `test_exit_code` | `check_code` 的 0/1/2 |
| `patch_lines` | `check_code` 统计 |
| `changed_files` | 模型实际改动的文件清单 |
| `failure_class` | `assertion` / `import` / `timeout` / `tool_denied` / `policy` / `none` |
| `cause_label` | `missing_convention` / `code_reading` / `harness_or_tool` / `ambiguous_issue` |
| `cause_evidence` | 失败断言 + diff 中缺失/颠倒的步骤；必须是可复核的文本或行号 |

`cause_label` 只能由人工在看完 diff 与失败断言后填写；不得用模型自述作为归因。

## 4. 判读口径（B-only）

### 4.1 允许继续全量造题的条件（全部满足）

1. 有效槽位 ≥6；`INVALID` 不计入分母，且必须记录原因。
2. 至少 **3 个可复现失败**，且每个失败同时满足：
   - 失败断言能定位到某个 `INV-0x-*`；
   - 模型 diff 确实缺少该不变量要求的步骤，或把步骤顺序写反；
   - `cause_label = missing_convention`，而不是 `code_reading` / `harness_or_tool` / `ambiguous_issue`。
3. 失败不是由以下原因造成：测试目录不可读、`sitecustomize` 误伤、`--tools` 拒绝、repo 自身 import 失败、题面含混、输出被截断。
4. 至少 1 个失败在人工复核中能指出「B 看懂了代码，但没有实现约定顺序」；单纯不会读 Python 不计入。

### 4.2 停止条件（任一满足即停，不得进入全量）

- B 在 6–8 个有效槽位全部通过；说明当前题面未形成缺失约定的难度带。
- 可复现的 `missing_convention` 失败少于 3 个。
- 多数失败被归因为 `code_reading`（看不懂包结构/import/类型）或 `harness_or_tool`。
- `requestModelId` 不是 `space-bunny`，或 `run_manifest` 显示 skills/memory 前后 sha 不一致，或 session/log 出现未解释的跨题增量。
- 任一槽位需要读取候选卡、`CONVENTIONS.md` 摘录或隐藏测试才能完成；说明 B 臂被污染。
- 工具白名单以外的命令被调用，或 `check_code` 报 `protected_files_changed`。

### 4.3 不得写成结论的事项

- 不得把 B 的失败直接写成「模式有效」；B-only 只证明「B 在无卡条件下是否失手」，不证明 C 的增益。
- 不得把 B 的通过写成「模式无效」；只能写「当前槽位未形成难度带」。
- 不得在 G1.2 未过时用本探针结果反向补卡或改卡。

## 5. 隔离与副作用检查

- `run_arm.py` 已固定不传 `--session-id`；每题前后比较 `~/.workbuddy/skills` 与 `~/.workbuddy/memory` 的 sha 清单，必须一致。
- `~/.codebuddy/logs/` 与 `~/.workbuddy/sessions/` **显式排除**在「处理组−对照组文件差集」之外；日志可含完整 prompt，不得当作公共文件参与差集。
- 若 CLI 支持日志重定向，须先做 A/B 实测再启用；本派工**未验证重定向**，因此 `run_arm.py` 不假设可重定向，只记录 `logs_delta`。
- 每个 cwd 的 basename 必须含 `r<round>_<case>_<arm>_<hash8>`；不得复用 cwd。
- 不在本机 `~/.workbuddy/skills`、`~/.workbuddy/memory` 写入任何探针内容。

## 6. 交付与回执

探针结束后应回传：

- 8 槽位（或有效槽位）汇总表：`case_id / bound_invariant / requestModelId / usage / test_exit_code / failure_class / cause_label / cause_evidence`；
- 每个槽位的 `run_manifest.json`、`stdout.json`、`check_code result.json`、`git diff`；
- 停止/继续判定；
- 明确声明：本探针是否执行、有效槽位数、未执行项。

本文件只设计装置与判读，**不包含任何真实运行结果，不宣布 G2 通过**。
