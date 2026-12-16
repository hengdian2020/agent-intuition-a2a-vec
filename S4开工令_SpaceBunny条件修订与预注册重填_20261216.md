# S4 开工令 · Space-Bunny 条件修订与预注册重填（何工 2026-12-16 正式指示）

**签发**：何晓健（何工）｜**统筹/审计**：WorkBuddy｜**审监**：Antigravity｜**承接**：SCNet｜**独立封闭盲审**：Qoder
**日期**：2026-12-16｜**状态**：条件修订案——模型由 `SCNet-Max` 改为 `space-bunny`，属修改条件，须换 CLI harness + 重封板 + 预注册重填
**前置**：原 S4 开工令（`S4开工令_何工签发_20261216.md`）的金 `v22` 补丁路径作废，改用 Space-Bunny CLI harness

---

## 0. 不可比硬条款（写死，违反即整轮退回）

> **模型变更为 `space-bunny` 后，与 T3-7 / dev 40 格（`SCNet-Max`）跨批不可比。** 不得跨池比较首过率/采纳率/轮次/token 等指标。
> **仅 S4 内部 4 臂（`A@on` / `B@on` / `C@on` / `C@off`）在同一 `space-bunny` 模型下严格对照。**
> S4 全部交付件须在显著位置注明 `solver_model_id=space-bunny`、`solver_channel=codebuddy v2.188.1`，并声明与 `SCNet-Max` 批次不可比。

## 1. RUN.lock 重新封板（前后锁哈希）

| 项 | 旧锁（已归档） | 新锁（现行） |
|:--|:--|:--|
| 路径 | `eval/archive_locks/RUN-2026-12-02.lock` | `eval/RUN.lock` |
| sha256 | `889007324f171b89d17e3612c839377c384f4d67026f264f7c453020bc921768` | `946e7084bbe837ac373e44e8cad455ad166391c125e4c73465d1cc1ebf71adf7` |
| mode | 444（原样归档，内容未改） | **444** |
| model | SCNet-Max | **space-bunny** |
| model_version | SCNet-Max@2026-11-27 | space-bunny@2026-12-16 |
| solver_channel | （无此字段） | **codebuddy v2.188.1** |
| thinking_level | high | N/A (CLI) |
| sealed_at | 2026-12-02 | 2026-12-16 |
| sealed_by | Gemini/SCNet/何晓健 | WorkBuddy/Antigravity/何晓健 |
| round_id | R-20261127-01 | **R-20261216-S4-spacebunny** |
| golden_v22_sha256 | 6da738d38baf… | **6da738d38baf…（逐字不变）** |

**逐字保持不变的哈希**：`tools_snapshot_sha256=7807afd6…`、`system_prompt_sha256=9c140c06…`、`routing_sha256=2a06ac5b…`、`golden_dev_sha256=d25a45b9…`、`golden_holdout_sha256=a91751e1…`、`golden_v22_sha256=6da738d3…`、`delta_ni=0.05`（题池与基线未变）。旧锁原样归档、原记录不动。

## 2. 预注册四项 · 12-04 实测重填表

出处：`Space-Bunny通道可用性与隔离副作用实测_20261204.md`（§1 L5 指明四项；12 项字段全清单见 `主被测Space-Bunny与M4审计收敛_20261203.md` L23）。封板 v0.5 正文 sha `8eded2e9…` 逐字节冻结，改字段须走新版本 + 双 sha 登记 + diff 证明。

| 字段 | 重填值（12-04 实测） | 出处 |
|:--|:--|:--|
| `auth_gate` | CLI v2.188.1 已认证；`-p` 实跑成功；`is_error=false`；`requestModelId=space-bunny`（不开 OpenAI 兼容端点，`--serve` 无 `/v1/chat/completions`） | 报告 §2.2 L51-62 / §2.3 L68 / §6 |
| `solver_channel(version)` | **v2.188.1**（不得沿用 2.181.0；每轮开跑前复验 `--version`，CLI 实测 2.188.1） | 报告 §2.3 L72 / §5 待办 4 |
| `usage_source` | token 四量取 `result.usage`（input/output/cache_read/cache_creation）；请求数取 `providerData.rawUsage` 条目计数；`total_cost_usd=0` 如实记录 | 报告 §2.2 L57-60 / §5 待办 1 |
| `isolation_evidence` | 按 12-04 实测登记：每题 cwd 唯一 basename；跑前/跑后 `~/.workbuddy/skills` 与 `~/.workbuddy/memory` sha 清单；差集审计**排除** `~/.codebuddy/logs` 与 `~/.workbuddy/sessions`（含完整 prompt）；**本 S4 CLI harness 采用 `run_arm.py` 升级后的更强隔离：`--no-session-persistence` 且无 `--session-id`** | 报告 §3.1 L97 / §4.1 L145 / §5 待办 2 |

**通道隔离六项如实登记**（报告 §3）：项1 闭合（附条件）、项2 闭合、项3 未测（须题库定稿后测）、项4 部分闭合（日志副作用未清通道，见 §4.2）、项5 可判定（工具就位）、项6 可执行（待题库定稿）。⇒ 封板后须把项3/项4 状态如实写入 `isolation_evidence`，不得隐去。

## 3. 口径与红线（不变）

- 池 `golden_v22`（14 = 12 正 + 2 反），4 臂 `A@on/B@on/C@on/C@off`（**无 C′**），共 56 槽；`--pool v22`。
- 独立 S4 输出目录 `eval/runs/S4-20261216-spacebunny/`；严禁写生产台账 `245d48b9…`、`RUN.lock`（444 已重封）、`golden_v22` 内容、holdout、v5 冻结件、`metrics/record_loader/pair_provenance` 判据、`tri_agent_mcp.py`。
- Git 纪律：禁 amend/rebase/reset --hard；先提交源码再刷新基线；禁 `git add -A`；源码 sha 早于基线 sha。
- 外部 `boundary_ledger.jsonl`（复合键 `(request_id, boundary_id)`，append-only，不改 EvalRecord/M3 schema）。

## 4. 衔接

- 本修订案 + CLI harness 派工单（`A2A-VEC_S4_SpaceBunny_CLI_Harness派工单_20261216.md`）经何工审阅后派 SCNet coding。
- harness 交付并双重验收后，由何工终端一键启动（Space-Bunny 走 CLI，**无需 `EPG_API_KEY`**）。
- 跑完 → WorkBuddy 复核 → Qoder `qoder_run` 独立封闭盲审（不看 SCNet 自报）。
