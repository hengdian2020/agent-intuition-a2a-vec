# `[HE-CARRIER-STEP1-M4BUDGET-20261204]` 交付包

- 状态：**A1–A7 已落盘；B 已起草；未开跑模型、未建模式库、未造正式题面。**
- 性质：派工 A 的“换载体第一小步”＋派工 B 的“M4 载体段/0.2 接线/预算表”草案；不是 G1/G2 通过声明，不是 M4 开工授权。
- 交付方式：本目录整体；包外 append-only；未改 v5 zip / `MANIFEST` / `RUN.lock` / 生产台账 / holdout / candidate / golden_v22。

## 目录

| 路径 | 内容 | 状态 |
|---|---|---|
| `repo_skeleton/` | A1 私有合成 repo（`svc_core` / `svc_edge` / `svc_batch`，每包 4 模块） | 完成 |
| `repo_skeleton/CONVENTIONS.md` | A2 项目自有约定 `CONV-01…06` | 完成 |
| `candidate_pattern_cards/` | A3 三张候选模式卡（PC-01/02/03） | 完成；检索否证未执行 |
| `harness/check_code.py` | A4 隐藏测试检查器（stdlib `unittest`，0/1/2） | 完成并自检 |
| `harness/sitecustomize.py` | A5 进程级禁网层（`NETWORK_BLOCKED_BY_EVAL_HARNESS`） | 完成并自检 |
| `harness/run_arm.py` | A6 单臂 CLI 封装（默认 print-only） | 完成并自检；未调用真实模型 |
| `docs/G2_B_ONLY_PROBE_DESIGN.md` | A7 G2 B-only 探针设计与判读 | 完成；未执行 |
| `docs/M4_CARRIER_SECTION_AND_BUDGET_DRAFT.md` | B M4 载体段 + 0.2 硬规则接线 + 预算表 | 完成草案；待何工确认数字 |
| `receipts/A3_CANDIDATE_CARDS_RECEIPT.md` | A3 单独回执 | 完成 |
| `receipts/HE_CARRIER_STEP1_M4BUDGET_RECEIPT_20261204.md` | 本派工总回执 | 完成 |
| `evidence/` | A3–A6 自检 stdout/JSON | 完成 |

## 关键边界

- **A3 是当前关键路径**：审计方拿到三张卡后先做 G1.2 检索否证；A3 回执已单独落盘，不等待 A4–A7。
- **A3 卡只作候选**；G1.2 未过前不建 `pattern_lib/`、不写正式题面。
- **A6 默认 `--print-only`**；真实 B 臂由审计方在 G1.2 通过后执行；本包没有真实模型 token/费用/墙钟读数。
- **A4 的隐藏测试**必须位于 workspace 外且只读；测试改动、`tests/`、`.github/`、`harness/` 改动均判策略错误。
- **A5 必须与白名单配对**；单独放 `sitecustomize.py` 不能阻止换解释器或改文件。
- **A6 固定**：`space-bunny`、`--output-format json`、`Bash(<abs python> -m unittest:*),Read,Edit`、`--disallowedTools WebFetch WebSearch`、`--permission-mode dontAsk`、`--no-session-persistence`、不传 `--session-id`。
- **日志/会话排除**：`~/.codebuddy/logs/` 与 `~/.workbuddy/sessions/` 从处理组−对照组差集中排除；日志可能含完整 prompt。
- **key 不经手**：本包不含任何 key、key 片段或长度；EPG key 由审计方在本机注入。

## 明确未做项

| 项 | 状态 | 原因 |
|---|---|---|
| G1.2 公开检索否证 | 未执行 | 本派工交卡与查询建议；执行/判定由审计方做 |
| G2 B-only 真实臂 | 未执行 | 只在 G1.2 通过后执行；本派工不跑真实臂 |
| `pattern_lib/` | 未建 | G1.2 未过前禁止写 |
| 正式题面 / dev / holdout / 隐藏测试 | 未造 | A.0 明确不做 |
| 真实模型调用 / token / 费用 | 未执行 | 未获开跑授权；A6 仅 print-only 与 fake-CLI 自检 |
| 0.2 硬规则 bundle | 未建 | B 只写接线位置与判读口径 |
| M4 预算签字 | 未取得 | 预算表待何工确认数字 |
| R1–R3 证据 | 未新增 | 本代码载体不替代 EPG/A2A 的 M4 跑批条件 |

## 复算入口

```bash
cd repo_skeleton
python3 -m compileall -q .
PYTHONPATH=. python3 -c "import svc_core, svc_edge, svc_batch; print('IMPORT_OK')"
```

自检证据见 `evidence/`；sha 以 `MANIFEST_SHA256.txt` 为准（脚本生成，非手填）。
