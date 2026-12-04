# `[HE-CARRIER-STEP1-M4BUDGET-20261204]` 总回执

- 回执时间：2026-12-04T03:08:56Z
- 状态：**A1–A7 已落盘并自检；B 已起草；未开跑任何模型。**
- 交付目录：`CARRIER_STEP1_M4BUDGET_20261204/`
- 边界：未改 v5 zip / `MANIFEST` / `RUN.lock` / 生产台账 / holdout / candidate / golden_v22；未建 `pattern_lib/`；未造正式题面。
- A3：**已单独回执**，见 `receipts/A3_CANDIDATE_CARDS_RECEIPT.md`；A3 是审计方 G1.2 检索否证的关键路径。

## 1. 逐项结果

| 项 | 结果 | 证据/说明 |
|---|---|---|
| **A1 私有合成 repo 骨架** | **已完成** | `repo_skeleton/`：3 包 × 4 模块；`compileall` rc=0；`IMPORT_OK`；无网络依赖、无 bug 注入、无隐藏测试 |
| **A2 `CONVENTIONS.md`** | **已完成** | 6 条稳定约定 `CONV-01…06`；专有表名/字段名/顺序/不变量；公开模式名扫描 0 命中 |
| **A3 候选模式卡** | **已完成；已回执** | 3 张卡；每张 4 个有序步骤、≥1 不变量、完整约束串、6 个专有成分、多步性自证；检索建议含 ≥3 专有成分；**未预填检索结果** |
| **A4 `check_code.py`** | **已完成并自检** | stdlib `unittest`；pass=0 / fail=1 / policy=2；测试在 workspace 外且只读；记录 changed files、patch lines、test sha；保护 `tests/`、`.github/`、`harness/` |
| **A5 `sitecustomize.py`** | **已完成并自检** | `connect` / `connect_ex` / `create_connection` 均抛 `NETWORK_BLOCKED_BY_EVAL_HARNESS`；需与 A6 白名单配对 |
| **A6 `run_arm.py`** | **已完成；未调用真实模型** | 默认 `--print-only`；真实路径用 fake CLI 验证：唯一 cwd basename、无 `--session-id`、白名单 `Bash(<abs python> -m unittest:*)`、skills/memory 前后一致、session/log 增量 0（fake 路径） |
| **A7 G2 B-only 探针设计书** | **已完成；未执行** | `docs/G2_B_ONLY_PROBE_DESIGN.md`；含 6–8 槽位、字段、允许继续/停止条件、隔离检查；未跑 B 臂 |
| **B M4 载体段 + 0.2 接线 + 预算表** | **已完成草案；未获预算签字** | `docs/M4_CARRIER_SECTION_AND_BUDGET_DRAFT.md`；具体数字见 §3；未改任务卡原文 |

## 2. A6 固定参数与隔离

- `codebuddy -p … --model space-bunny --output-format json`。
- `--tools "Bash(<abs python> -m unittest:*),Read,Edit"`（**带 `:*`**；解释器为绝对路径）。
- `--disallowedTools WebFetch WebSearch`。
- `--permission-mode dontAsk`。
- `--no-session-persistence`，且**不传 `--session-id`**。
- 每题 cwd basename：`r<round>_<case>_<arm>_<sha256[:8]>`；cwd 不复用。
- 每题前后对 `~/.workbuddy/skills` 与 `~/.workbuddy/memory` 做 sha 清单复算；不一致即失败。
- `~/.codebuddy/logs/` 与 `~/.workbuddy/sessions/` 显式排除在“处理组−对照组”差集之外；日志可含完整 prompt。
- 本机 CLI 已由审计方验证 `requestModelId=space-bunny`；A6 会核对 `requestModelId`，不等即 `INVALID`。
- 未假设日志可重定向；A6 只记录 `logs_delta`，不把重定向当已实现。

## 3. B 预算硬上限（待何工确认）

| 项目 | 单 session | 32 session | 说明 |
|---|---:|---:|---|
| `input_tokens` | 60,000 | 1,920,000 | 超限即停，不重试 |
| `output_tokens` | 5,000 | 160,000 | 超限即停，不重试 |
| `cache_read_input_tokens` | 60,000 | 1,920,000 | 单独记录 |
| 观察 token 总量 | 125,000 | **4,000,000** | 三项和；全轮硬停 |
| 计费等效 token | 65,000 | **2,080,000** | `input+output`；全轮硬停 |
| 墙钟 | 180 s | **7,200 s（120 min）** | `--timeout 180`；全轮硬停 |
| 纯执行墙钟 | — | 5,760 s（96 min） | 8×4×180 s |
| 外部现金支出 | 0.00 USD | **0.00 USD** | 内部结算；出现外部账单即停 |
| 自动重试 | 0 | 0 | 重试需新预算授权 |

计算式：`8 × 4 × 1 = 32 sessions`；`32 × 65,000 = 2,080,000`；`32 × 125,000 = 4,000,000`；`32 × 180 = 5,760 s`；全轮上限 7,200 s。

## 4. 明确未做项（逐项）

| 未做项 | 原因/状态 |
|---|---|
| G1.2 公开检索否证 | 未执行；本包只交查询建议（含 ≥3 专有成分），判定由审计方做 |
| G2 B-only 真实探针 | 未执行；须 G1.2 通过后由审计方执行 |
| `pattern_lib/` | 未建；G1.2 未过前禁止写 |
| 正式题面 / dev / holdout / 隐藏测试 | 未造；A.0 明确不做 |
| 真实模型调用与真实 token/费用/墙钟 | 未执行；A6 仅 print-only 与 fake-CLI 自检 |
| 0.2 硬规则 bundle | 未建；B 只写接线位置与判读口径 |
| 预算签字 | 未取得；预算表为草案，何工确认数字后才开跑 |
| R1–R3 新证据 | 未新增；本代码载体不替代 EPG/A2A 的 M4 跑批条件 |
| holdout / candidate / golden_v22 / 生产台账 / `RUN.lock` | 未触碰 |
| key / key 片段 / 长度 | 未接触；本包不含 key 材料 |

## 5. 关键文件 sha256（脚本计算）

| 文件 | 字节 | sha256 |
|---|---:|---|
| `repo_skeleton/README.md` | 267 | `8c3121ebb0892be035403eed7968e233db29b045e005052c4a95415f07d5e415` |
| `repo_skeleton/CONVENTIONS.md` | 1934 | `7fb220afbfac7b14518427a71915d77b2d26e5eb28e43bf8e385956ed04dbb7d` |
| `candidate_pattern_cards/PC-01_core_before_edge.md` | 4767 | `d52df35c415daa6eafb4f4c51b10153012c1423e4037787b8470d7fce105a182` |
| `candidate_pattern_cards/PC-02_stable_opkey_replay.md` | 5036 | `e8e9870a997c2154452e705cd45885ee204accfadc2ac11a81ab8c8ea242afdd` |
| `candidate_pattern_cards/PC-03_manifest_freeze.md` | 5232 | `65e0d6528e7608665b3b3e8ace9d11ac6960f85a48f73664cc05e12614f35b75` |
| `candidate_pattern_cards/README.md` | 731 | `c006bc2d963385006bf27ca5b9ef275150031e32da24f071b60283f2a17c1a7b` |
| `harness/check_code.py` | 7420 | `302e9200a63c23118729d9c25956ce6ec5bd220eff6bc35c9b01509452d5ca48` |
| `harness/sitecustomize.py` | 834 | `e25db58407881f0b17f57d132a3d1d910e6534d1216398c1b192b130fae7e7b3` |
| `harness/run_arm.py` | 10362 | `4940c07e075aad0f2c9416a13463012284edf1a4ae4882e87da214994f2c03ff` |
| `docs/G2_B_ONLY_PROBE_DESIGN.md` | 6148 | `ce945530352d7cdd4432256764bc2bdb8cf5be259d041274d01c9365b67f3046` |
| `docs/M4_CARRIER_SECTION_AND_BUDGET_DRAFT.md` | 9448 | `f2a22319c6a766f0d06a76dab9759eb44a18b885548099d135c1d00fa06fe638` |
| `receipts/A3_CANDIDATE_CARDS_RECEIPT.md` | 1984 | `e427be8d8db07f6ce060639eadb5c616e36e558579cb6289b56991ec48c03fbf` |
| `evidence/A3_CARD_CHECK.log` | 706 | `077a94f19cd61b178547c426056fdcff5d76fc076f4d7bb24ffbc89cd937e79e` |
| `evidence/A4_CHECK_PASS.json` | 736 | `fbd2c7681057e1ceb26f32ac32671c88e8016f60d5ef43ae5b27092ff0238a95` |
| `evidence/A4_CHECK_FAIL.json` | 1139 | `b18e9a9a0333235a5229744b082cb00753df5f66e589843f54aac6ea4f240904` |
| `evidence/A4_CHECK_POLICY.json` | 682 | `ce93c742760991144f003a1e71ee682f2a6a3ac99bfeb685843879b6c344898c` |
| `evidence/A5_SELFTEST.log` | 1357 | `a6b79d6f88eb760427baa5286f87a7c52be40d15ad58cdb3c9991687377130ff` |
| `evidence/A6_PRINT_ONLY.log` | 1852 | `85b8acadd5371c81155c15a50348eff092a856c3627d742f4071216a76c5d9ba` |
| `evidence/A6_FAKE_CLI_MANIFEST.json` | 3197 | `a997f6d4949eee3cf00c003097b2028f4c9adce2b747df94478330e3602b06d7` |
| `evidence/BUILD_SELFCHECK.log` | 1445 | `4b1ba36acc230ab1905cb7cc0108ff6bf979a1ea13596d3f60c2be244b7fef04` |

> 完整文件清单与 sha 见同目录 `MANIFEST_SHA256.txt`；该清单在总回执写完后生成，包含本回执自身。

## 6. 下一步

1. 审计方先做 **A3 → G1.2** 检索否证；未过即停，不建库、不造题。
2. G1.2 通过后，按 A7 执行 **G2 B-only**；确认 B 是否因缺约定失手。
3. B 只作并行草案；何工确认预算数字后，才讨论开跑授权。
