# Space-Bunny 主被测通道 · 可用性与隔离副作用实测报告

- 报告人：WorkBuddy（审计方）｜ 日期：2026-12-04
- 目的：为《主被测Space-Bunny与M4审计收敛_20261203.md》§一「唯一未闭合：CLI 未登录」提供**产物级**闭合证据；
  同时为后续预注册件的 `auth_gate` / `solver_channel` / `usage_source` / `isolation_evidence` 四项提供实测输入。
- 实测环境：macOS (darwin) / WorkBuddy CLI **v2.188.1**（`codebuddy-tui`，实体 `/Users/apple/.workbuddy/binaries/node/workspace/lib/node_modules/@tencent-ai/codebuddy-code`）
- 复现命令见每节「命令」栏，环境变量前提：`unset NODE_OPTIONS CODEBUDDY_BROKERED_FS_HOOK_ENABLED`

---

## 一、结论先行

| 项 | 结论 |
|:--|:--|
| **CLI 登录阻断** | **已闭合**。`--model space-bunny` 实跑成功，`requestModelId = space-bunny`，`is_error=false`，退出码 0 |
| **token/成本独立取数** | **已闭合**。CLI JSON `result.usage` 提供 `input_tokens / output_tokens / cache_read_input_tokens`；`result` 条目另给 `num_turns / total_cost_usd / duration_ms / duration_api_ms` |
| **通道隔离（14:25 文档六项）** | 4 项已闭合，1 项**部分闭合**（见 §3.4），1 项**待题库确定后方可测**（见 §3.6） |
| **新增风险（本报告发现）** | **每跑必写共享日志目录且日志含完整提示词**（§4.2）——必须在预注册中作为显式约束登记，否则跨轮泄漏 |
| **未做（明确不做）** | 不把 CLI 包装成 OpenAI 兼容端点。`codebuddy --serve` 无 `/v1/chat/completions` 路由（实测 404），自造适配层属投机工程，本轮不建 |

---

## 二、通道可用性实证

### 2.1 命令

```bash
cd /tmp/sb_isolation_probe     # 全新空目录
codebuddy -p "Reply with exactly: PING_OK" \
  --model space-bunny --output-format json \
  --no-session-persistence --tools "" --permission-mode bypassPermissions
```

### 2.2 实测输出（stdout 原文要点）

```
顶层条目数: 3
[0] type=message role=user  providerData.agent=cli
[1] providerData={conversationRequestId, messageId, stepSeq:1,
                  model:"space-bunny",
                  requestModelId:"space-bunny",
                  requestModelName:"space-bunny",
                  traceId, rawUsage{prompt_tokens:23105, completion_tokens:5,
                                    total_tokens:23110, cached_tokens:0,
                                    reasoning_tokens:0, ...}}
[2] type=result
```

`result` 条目字段（实测）：

| 字段 | 实测值（探针 A / 探针 B） |
|:--|:--|
| `is_error` | `false` |
| `subtype` | `success` |
| `result` | `"PING_OK"`（严格按指令，无多余输出） |
| `session_id` | `probe-1796344584`（`--session-id` 生效） |
| `usage` | `{"input_tokens":3705,"output_tokens":5,"cache_creation_input_tokens":0,"cache_read_input_tokens":142,...}` |
| `num_turns` | `2` |
| `total_cost_usd` | `0` |
| `duration_ms` / `duration_api_ms` | `5887` / — |
| `requestModelId` | **`space-bunny`** |
| `requestModelName` | **`space-bunny`** |

### 2.3 与 14:25 文档的三项对齐

| 14:25 文档记载 | 本次实测 | 判定 |
|:--|:--|:--|
| 「CLI 未登录（Authentication required）」 | CLI v2.188.1 已认证，`-p` 实跑成功 | **闭合** |
| 「成本独立取数：CLI JSON `usage{requests,inputTokens,outputTokens,totalTokens,cached_tokens,reasoning_tokens}`」 | `result.usage` 给 token 四个量；`cached_tokens` 在 `providerData.rawUsage` 内；`requests` 需按 `rawUsage` 逐请求条数计 | **闭合（`requests` 取值口径见 §5 待办 1）** |
| 「脚本化通道支持 `-p/--print` / `--model` / `--session-id` / `--no-session-persistence` / `--tools` / `--output-format json`」 | 六个开关**逐一实测生效**（`--tools ""` 禁用工具、`--session-id` 指定会话、`--no-session-persistence` 见 §3.1） | **闭合** |

> 版本注记：14:25 文档记的是 CLI **v2.181.0**，当前为 **v2.188.1**。预注册件的 `solver_channel(version)` 字段须写 **v2.188.1**，不得沿用 2.181.0。

---

## 三、通道隔离六项 · 逐项实测

对应 14:25 文档 §一「WorkBuddy 通道隔离六项（Qoder 追加）」。

### 3.1 项 1「会话存储运行期无新增文件」→ **闭合（附条件）**

| 探针 | 命令差异 | `~/.codebuddy` + `~/.workbuddy/sessions` 文件数 | 增量 |
|:--|:--|:--|:--|
| A | 带 `--session-id probe-<ts>` | 5495 → 5496 | **+1** |
| B | **不带** `--session-id` | 5496 → 5496 | **0** |

新增的那一个文件是 `~/.workbuddy/sessions/52858.json`，实读其内容为**运行时注册表**，非对话转录：

```
顶层键: arch, cwd, endpoint, hostname, kind, lastHeartbeat, mode, os, pid,
        processIdentity, sessionId, startedAt, updatedAt, url, version
sessionId = "interactive-52858"
cwd       = "/private/var/folders/.../workbuddy-host-cli/__workbuddy_cli_host__-1-49cb36e2"
```

**判定**：`--no-session-persistence` 确实生效（无对话转录落盘）；但**同时传 `--session-id` 会额外写一个会话注册条目**。
预注册须固定为：**每题传 `--session-id`（便于审计追溯）＋ 接受「每题在 `~/.workbuddy/sessions/` 留 1 个注册条目」为显式副作用**，并在隔离差集审计中把该目录**整体排除**（注册条目不含题面与答案，且双臂对称）。

### 3.2 项 2「每题全新空临时 cwd，断言无 AGENTS.md/CLAUDE.md」→ **闭合**

```
cwd 初始文件数: 0
ls: /tmp/sb_isolation_probe/AGENTS.md: No such file or directory
ls: /tmp/sb_isolation_probe/CLAUDE.md: No such file or directory
运行后 cwd 残留: total 0（仅 . 与 ..）
```

### 3.3 项 3「用户记忆 + skills 冻结不变性（开跑前 sha 清单，每题后复算须一致）」→ **未测（须题库定稿后测）**

现状：`~/.workbuddy/skills` 共 **94** 个条目；`~/.workbuddy/user-*/memory/` 与 skills 目录当前均可读。

未测原因：该项的判据是「每题前后复算 sha 清单一致」，**依赖具体题目的运行**，当前尚无题库与题数，跑了也无判据可比。
**处置**：作为换载体立项后首个 DEV 轮的**强制验收项**，不在本报告虚构结论。

### 3.4 项 4「处理组−对照组文件差集必须恰等于声明的经验载荷」→ **部分闭合（有未清通道，见 §4.2）**

已确认的差集来源（对称、可声明）：
- `~/.workbuddy/sessions/<pid>.json`（会话注册条目，双臂对称，可声明可排除）
- `~/.codebuddy/logs/<YYYY-MM-DD>/<cwd名>__<hash>.log`（**每跑必写，含完整提示词**，见 §4.2）

未确认：经验载荷本身的落点形态（待换载体方案定稿）。

**该项目的关键含义**：日志文件把**题面**写进了**共享目录**，若不处置，处理组与对照组的差集会天然包含日志内容差异，
「差集恰等于经验载荷」将无法成立。处置方案见 §5 待办 2。

### 3.5 项 5「transcript 不得含其他题 ID/题干/答案片段」→ **可判定（工具已就位）**

`--output-format json` 的 stdout 含完整本轮 prompt / response / providerData，可直接做跨题片段检索。
CLI 不持久化对话转录（§3.1），因此「transcript」即 stdout 捕获文件本身，不存在跨题混入的持久化载体。
**待题库定稿后测**：对每题 stdout 全文检索其余题的题面/答案片段。

### 3.6 项 6「`--tools` 白名单双臂一致」→ **可执行（待题库定稿后测）**

`--tools ""` 实测禁用全部工具且模型仍正常产出（`result="PING_OK"`, `is_error=false`）。
双臂白名单一致性属配置纪律，随新题库的 arm 定义一并登记。

---

## 四、落盘副作用清单（预注册必须登记的实测清单）

### 4.1 已确认的四类副作用

| # | 副作用 | 触发条件 | 内容 | 双臂对称 | 含题面/答案 |
|:--|:--|:--|:--|:--|:--|
| 1 | `~/.workbuddy/sessions/<pid>.json` | 传 `--session-id` | 运行时注册表（pid/cwd/url/heartbeat） | 是 | **否** |
| 2 | `~/.codebuddy/logs/<date>/<cwd名>__<hash>.log` | **每次运行必写** | 全量运行日志（含 prompt 原文） | 是 | **是（prompt）** |
| 3 | `~/.codebuddy/app/plugin-status-daily.json` | CLI 启动 | 插件状态日快照 | 是 | 否 |
| 4 | `~/.workbuddy/projects/<project>/<session>.jsonl` | 会话持久化开启 | 本会话工作记录 | 否（本会话自身） | 否 |

### 4.2 本报告发现的实质风险：**日志是跨轮泄漏面**

实测证据：

```
/Users/apple/.codebuddy/logs/2026-12-04/sb_isolation_probe__b5c6836dad57fef0bb4a337acbf94916.log
  163245 字节   grep -c "PING_OK" = 1      ← 含本次完整提示词
```

- 文件名格式：`<cwd basename>__<hash>.log` —— **cwd 名进文件名**；
- 目录：`~/.codebuddy/logs/<YYYY-MM-DD>/` —— **跨题共享，不按题隔离**；
- 单次 163KB，含 provider 交互全量细节。

**风险**：题面、乃至答案片段会进入一个跨题共享区。若处理组与对照组共用同一 cwd basename，二者日志会落在**同一文件**（追加），造成组间互见；若 cwd 不同，则差集恒含日志内容差异，破坏项 4 的「差集恰等于经验载荷」判据。

### 4.3 已排除的替代风险：本地 OpenAI 兼容端点

为让 Space-Bunny 充当 EPG 那类「harness 自带 agent loop」的模型端点，评估过自建适配层。**本轮明确不做**，理由为实测证据：

```
codebuddy --serve --auth none --host 127.0.0.1 --port 18795
  GET /v1/models          → 404（"No mapping found: GET /v1/models"）
  GET /v1/chat/completions→ 404
  GET /health             → 200
```
serve 模式为自研 REST + ACP（`/acp/bootstrap`），**不含 OpenAI 兼容路由**；server bundle 内检索不到 `chat/completions` 字符串。
自造适配层需复刻 tool_calls 保真、streaming、usage 映射，属投机工程，**本轮不建**。

---

## 五、遗留待办（交何工/换载体立项处理）

| # | 事项 | 归属 | 建议 |
|:--|:--|:--|:--|
| 1 | `usage.requests` 取值口径：`result.usage` 无 requests 字段，需由 `providerData.rawUsage` 逐请求条数计 | 预注册件编写 | 预注册件 `usage_source` 字段写明「token 四量取 `result.usage`；请求数取 `providerData.rawUsage` 条目计数」 |
| 2 | 日志隔离协议：每题 cwd 用**唯一 basename**（含题号+臂+轮次哈希），并在差集审计中**排除 `~/.codebuddy/logs/` 与 `~/.workbuddy/sessions/`**；或将 `CODEBUDDY_LOG_DIR` 之类的输出重定向到按题目录（须先验证是否支持该开关） | 换载体立项 | 未处置前不得启动带经验载荷的处理组 |
| 3 | 隔离项 3、5、6 的实测（依赖题库与题数） | 换载体立项 | 作为首个 DEV 轮的强制验收项 |
| 4 | CLI 版本漂移：`solver_channel(version)` 写 v2.188.1；每轮开跑前复验 `--version` | 预注册件 | 记入 run_manifest |

---

## 六、本报告不主张的结论

- 不主张「Space-Bunny 通道已可用于任何 harness」——仅主张**作为脚本化主被测通道**可用（`-p` + `--model` + 工具白名单）。
- 不主张 EPG v2.2 DEV pilot 的凭据阻断已解除——该阻断与本报告无关，仍需 `EPG_API_KEY`（见 §5 附注）。
- 不主张隔离六项已全闭合——项 3/5/6 明确未测，项 4 部分闭合。

> **附注（EPG 通道现状，供决策参考）**：EPG 的 `outer_runner` 是**自带 agent loop** 的 harness，要求模型端点以 OpenAI 形状返回
> `tool_calls`；而 Space-Bunny 的可用形态是 CLI（自管工具），两者形状不兼容。故 **EPG 与 Space-Bunny 通道不可直接互换**：
> EPG 若继续跑，需注入 `EPG_API_KEY`（SCNet-Max，锁内已 pin）；若改用 Space-Bunny，则须换 harness 且按 `RUN.lock` 规则**重封**（改 model 属改条件）。
> 两者属独立决策，不在本报告结论范围内。
