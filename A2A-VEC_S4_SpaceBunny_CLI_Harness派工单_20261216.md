# A2A-VEC · S4 Space-Bunny CLI Harness 派工单（何工 2026-12-16 授权 · 待审阅后派发）

**发起方**：WorkBuddy（审计方）｜**承接方**：SCNet｜**依据**：`S4开工令_SpaceBunny条件修订与预注册重填_20261216.md` + 何工修订指示 + Antigravity L1 工程细节
**状态**：⏸ 本轮仅起草，待何工审阅后派发。本单不实际跑批。

---

## 0. 锁定基准与红线

- HEAD `4b9919a`（派发时以最新为准）；`MANIFEST_SHA256_20261204.txt` 2208 条（新 harness 入库后刷新）；新 `RUN.lock` sha `946e7084…`/444（已重封板）、归档锁 `RUN-2026-12-02.lock` `88900732…`/444；`golden_v22` digest `6da738d38baf`。
- 严禁：写生产台账 `245d48b9…` 与 `RUN.lock`；改 `golden_v22`/holdout/v5/`metrics/record_loader/pair_provenance` 判据/`tri_agent_mcp.py`。
- Git 纪律：禁 amend/rebase/reset --hard；逐文件 `git add`；源码 sha 早于基线 sha；禁 `git add -A`。
- 模型口径硬条款：space-bunny 与 SCNet-Max 跨批不可比，仅 S4 内部 4 臂同模型严格对照；交付件注明 `solver_model_id=space-bunny`/`solver_channel=v2.188.1`。

## 1. 交付物

新建 `A2A-VEC/scripts/run_s4_spacebunny.py`（单文件），作为 S4 Space-Bunny CLI 一键跑批 harness。以 `G2_PROBE_20261204/harness/run_arm.py` 为基础，参照 `outer_runner.py` 的 `golden_v22` 四臂/记账契约。

## 2. 工具契约适配（Antigravity L1 关键细节，必须保留）

**保留 `run_arm.py` 全部隔离硬参数**（不得削弱）：
- `codebuddy -p <prompt> --model space-bunny --output-format json`
- `--tools Bash(<absolute python> -m unittest:*),Read,Edit`（按 CSV 对账题调整：允许必要的 Bash/Read/Write/Edit，禁用网络类工具）
- `--disallowedTools WebFetch WebSearch`
- `--permission-mode dontAsk`
- `--setting-sources project`
- `--no-session-persistence` 且 **NO `--session-id`**（S4 用更强隔离，不同于 12-04 实测的"每题 --session-id"口径——在预注册 `isolation_evidence` 如实注明此升级）
- 每题唯一 cwd basename（含 round/case/arm/hash）
- 跑前/跑后 `~/.workbuddy/skills` 与 `~/.workbuddy/memory` 的 sha 快照（冻结不变性）
- `~/.codebuddy/logs` 与 `~/.workbuddy/sessions` 从差集审计中排除
- 默认 `--print-only`（防误调用），显式开关才真正调模型

**适配 `golden_v22` 题面差异**（Antigravity L1 第二关键细节）：
- `golden_v22` 是 CSV 对账/月结报告题（`summary.csv`/`detail.csv` → 产出报告交 `eval/validators/` 验算），**不是** Python 代码库修复题。
- 工具权限从 `Bash(python3 -m unittest:*)` 调整为适配 CSV 读写/报告生成的工具集（Bash/Read/Write/Edit 的具体白名单须在回执写明并与四臂对称）。
- 四臂注入与 validator/ledger 记账**参照 `outer_runner.py`**：`A@on` 裸模型 / `B@on` 全量常驻 / `C@on` 按需路由 / `C@off` 检索消融；每题每臂产出 `claim`/报告交 `eval/validators/` 验算，`validator_rc` 由真实校验器实算，落独立 S4 `ledger.jsonl`。

## 3. 跑批与收口规格

- 池 `eval/golden_v22.md`（14 题 = 12 正 + 2 反），`--pool v22`，4 臂，`A@on/B@on/C@on/C@off`（无 C′），共 56 槽。
- 独立输出目录 `eval/runs/S4-20261216-spacebunny/`（不碰旧 `S4-20261216/` 的 SCNet-Max 预热物料，避免跨批混淆）。
- 每槽真实落盘 validator 事件；合法失败样本（模型跑完但 validator 未过）记为有效样本并继续，`--resume` 按"有 validator 事件即跳过"（沿用 `run_s4_golden_v22.py` 已修逻辑）。
- 56 槽完成后，显式注入 `PYTHONPATH=/Users/apple/Desktop/Agent直觉培养` 调用 `build_eval_records.py`；生成复合键 `(request_id, boundary_id)` 的 append-only `boundary_ledger.jsonl`；用绝对路径 `/Users/apple/.sclaw/workspace/agent_sop/eval/validators/derive_metrics.py --mode s4` 与 `--mode eval` 出数；落 `delivery_manifest.json`（含产物 sha、槽位完成度、verify 结果、模型标识声明）。

## 4. 开关与自测

- 支持 `--print-only`（默认）/`--dry-run`（打印 56 槽计划与路径校验，无模型调用）/`--resume`/`--cases`/`--limit`（冒烟 1 题 4 臂）/`--self-test`（内联自测：四臂注入、工具白名单对称、隔离硬参数存在、合法失败 resume、boundary 复合键追加）。
- **凭据**：Space-Bunny 走 CLI，**无需 `EPG_API_KEY`**；脚本不得读任何凭据文件、不打印/落盘凭据值。
- 自测门槛：`--self-test` PASS；`--dry-run` 56 槽 rc=0；84/269 回归全绿；双 commit（源码先于基线）+ `gen_manifest_sha256.py --verify` 100%、新 `RUN.lock` 仍 444。

## 5. 交付回执与衔接

回执写明：脚本路径/sha、commit sha、`--self-test`/`--dry-run` 原始 stdout、84/269 结果、隔离硬参数逐项确认清单、工具白名单四臂对称性、verify 100%、`RUN.lock` 444。
交付后 WorkBuddy 独立复核 + Antigravity L1 复审 → 何工终端一键启动 → 跑完 WorkBuddy 复核 → Qoder `qoder_run` 独立封闭盲审。**本单不实际烧 56 次。**
