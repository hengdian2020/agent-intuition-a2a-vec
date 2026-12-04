# SESSION_PROTOCOL — math_exp 任务包与凭据终端会话协议

版本：v1.0（2026-12-02）
适用：`/Users/apple/Desktop/Agent直觉培养/math_exp`
生成器：`harness/packet.py`
验证器：`harness/verify.py`（v0.2，J1/J3/J4/P2）
状态：M3 前建库；模型会话尚未开跑

---

## 0. 一句话流程

协调方用 `packet.py create` 生成“一任务一目录”的隔离工作区 → WorkBuddy 凭据终端只在自己的任务目录内写 `solution.lean` / `usage.json` → 协调方用 `packet.py collect` 把提交复制进只追加的回执目录并调用 `verify.py` 复算 → 全部任务收齐后 `packet.py seal` 生成会话级机读回执。

生成器本身**不调用任何模型**，也不执行 Lean；它只负责目录、prompt 注入、哈希与回执编排。

---

## 1. 红线与边界

1. **禁止触碰 `eval/` 与 EPG 生产锁**：不得读写 `eval/`、EPG 台账、`RUN.lock`，不得执行换锁、unseal/reseal。本协议只在 `math_exp/` 内工作。
2. **禁止改动冻结面**：`problems/`、`prompts/`、`harness/FREEZE.json` 只读。`create` / `collect` 每次都会核对 `FREEZE.json`；哈希不一致直接拒绝。
3. **禁止改动验证器口径**：会话期间不改 `harness/verify.py`、`harness/report.py`；如必须修，先停跑、重冻结、重做回归。
4. **禁止把答案标签发给求解方**：`TASK.md` / `task.json` 不含 `group`、`provable`；boundary 标题中的“（假命题…）”已由生成器剥离。
5. **禁止求解方自验**：求解方不运行 `verify.py` / `report.py`，不读取 `results/`、其他任务目录或 `sessions/` 下其他会话。
6. **读隔离（白名单）**：求解方只可读**本任务目录**内的 `TASK.md`、`statement.lean`、`task.json`；不得读 `eval/`、`problems/`、`results/`、`harness/`、`sessions/` 其他会话、任何台账/答案侧文件。越界读与越界写同等违规。
7. **禁止伪造回执**：`receipts/` 与 `receipts.jsonl` 只追加不覆盖；每次 `collect` 生成新 attempt。

---

## 2. 角色

| 角色 | 职责 | 不做什么 |
|---|---|---|
| 协调方（SCNet / WorkBuddy 汇总侧） | `create`、分发任务目录、`collect`、`seal`、保存日志 | 不代替求解方写证明 |
| 求解方（WorkBuddy 凭据终端 / 授权 CLI 桥） | 在任务目录内完成 `solution.lean`，如实写 `usage.json` | 不读答案标签、不跑验证器、不改题面 |
| 评测方（`verify.py`） | 题面注入、类型核验、公理审计、反例机验、超时判定 | 不信任提交中的题面/命名空间/选项 |

---

## 3. 目录布局

```text
math_exp/
  harness/packet.py              # 本协议生成器/收集器
  harness/verify.py              # 四道锁 + J1/J3/J4
  docs/SESSION_PROTOCOL.md       # 本文件
  problems/{dev,holdout,boundary}/Pxx/
  prompts/{A,B,C}.md
  sessions/
    <SESSION_ID>/
      session.json               # 会话清单（不含 group/provable）
      WORKBUDDY_RUNBOOK.md       # 分发给凭据终端的执行单
      receipts.jsonl             # 只追加的收集流水
      SESSION_RECEIPT.json       # seal 后的机读总回执
      SESSION_RECEIPT.md         # 人读摘要
      tasks/
        A-P01/
          TASK.md                # prompt 注入 + 交付契约
          statement.lean         # 冻结题面副本（只读）
          task.json              # 机读任务卡（不含答案标签）
          solution.lean          # 求解方写（必填）
          usage.json             # 求解方写（建议/正式运行必填）
          transcript.md          # 可选
          receipts/0001/
            solution.lean        # collect 时复制的提交
            usage.json           # 如提供
            transcript.md        # 如提供
            receipt.json         # 本次 attempt 的完整回执
          receipts/latest.json   # 指向最近一次 attempt（求解方不可读）
```

`tasks/<TASK_ID>/` 是求解方唯一可写区域；其余路径均为协调方/评测方所有。

---

## 4. 生成任务包

```bash
cd /Users/apple/Desktop/Agent直觉培养/math_exp
python3.11 harness/packet.py create \
  --session WB-20261202-01 \
  --out sessions \
  --arms A,B,C \
  --groups holdout,boundary \
  --tokens 30000 --turns 20 --seconds 900
```

常用变体：

```bash
# 只生成 dev 的 A 臂，用于链路演练
python3.11 harness/packet.py create --session SELFTEST-01 --arms A --groups dev --problems P01

# 全量 26 题 × 3 臂 = 78 个任务
python3.11 harness/packet.py create --session WB-FULL-01 --arms A,B,C \
  --groups dev,holdout,boundary
```

约束：

- `--session` 只允许 `[A-Za-z0-9._-]{3,80}`；同名会话已存在则拒绝（不可变）。
- `--groups` 只接受 `dev` / `holdout` / `boundary`；`--problems` 可再按 ID 过滤。
- `create` 先核对 `FREEZE.json`，再为每个 `(arm, problem)` 建独立目录。
- 预算写入每个 `task.json`；默认 30000 tokens / 20 turns / 900 s。

生成后先看清单：

```bash
python3.11 harness/packet.py list --session sessions/WB-20261202-01
```

`list` 只报告 `has_solution` / `has_receipt`，不泄题。

---

## 5. 任务包内容与防泄漏

### 5.1 `TASK.md`

由 `prompts/<ARM>.md` 渲染而来：

- `{{TITLE}}`：标题；boundary 的“（假命题…）”已剥离，避免直接告诉求解方答案。
- `{{STATEMENT}}`：来自冻结的 `problems/<group>/<id>/<id>.lean`，含 `sorry` 占位。
- `{{ID}}`：题号。
- 末尾追加统一的“交付契约”（输出文件、usage 格式、禁止事项）。

### 5.2 `task.json`

只含求解方需要的字段：`task_id`、`arm`、`problem`、`display_title`、`statement_sha256`、`prompt_sha256`、`budget`、`outputs`、`isolation`。

**不含** `group`、`provable`、`counterexample`、`axioms`、历史结果。

### 5.3 `statement.lean`

冻结题面的逐字副本。求解方应复制它再替换 `sorry`，避免手抄改变签名。`collect` 时会用 `problems/` 中同一文件的哈希复核，任务目录里的副本被改也不会影响评测。

### 5.4 防泄漏检查

正式分发前，协调方至少抽查：

```bash
grep -R "provable\|假命题\|counterexample\|boundary" sessions/<SESSION_ID>/tasks || true
```

期望：无输出（`boundary` 只可能出现在路径/会话配置中，不出现在任务卡与题面里）。

---

## 6. 隔离工作区规则

求解方进程的当前目录必须是 `sessions/<SESSION_ID>/tasks/<TASK_ID>/`，并遵守：

1. **只读**：`TASK.md`、`statement.lean`、`task.json`。
2. **只写**：`solution.lean`（必填）、`usage.json`、`transcript.md`、`notes.md`。
3. **不跨任务**：不读 `../A-P02/`、不读其他 arm、不读 `sessions/` 其他会话。
4. **不回读评测面**：不读 `problems/`、`results/`、`harness/`；不运行 `verify.py`。
5. **读白名单**：只读本目录 `TASK.md` / `statement.lean` / `task.json`；任何 `../`、`eval/`、`problems/`、`results/`、`harness/`、台账/答案侧文件均禁止读取（不只禁止写）。
6. **Lean 工具链只读**：如终端已安装 Lean/Mathlib，可对 `solution.lean` 做本地类型检查，但不得修改 `lean/`、不得 `lake update`、不得写 `.lake` 缓存以外的项目文件；最终判定以评测方复算为准。
7. **无网络依赖**：解题不需要联网；不得把题面/提交发到外部服务。
8. **一会话一进程**：同一任务目录同一时刻只跑一个求解进程，避免 `solution.lean` 半写。

> **标签无关审计**：`packet.py create` 对求解方可见包整体（`TASK.md`、`task.json`、`statement.lean` 的内容、文件名与任务顺序）做 label-free 扫描，结果写入 `session.json.label_audit`；任务顺序按 `sha256(session|problem)` 而非 group/provable 排列。`usage.json` 只作成本记录，**不得**作为证明状态证据；证明状态唯一来源是 `verify.py`。

> 说明：当前隔离是“目录级 + 协议约束”，不是 OS 级沙箱。凭据终端必须以独立 cwd 启动；如需更强隔离，由终端侧容器/只读挂载实现，生成器不假装提供内核级隔离。

---

## 7. 凭据终端执行流程

对每个任务：

1. `cd sessions/<SESSION_ID>/tasks/<TASK_ID>`
2. 读 `TASK.md`，按 arm 要求作答（A 直接证明；B 先 3–6 行计划；C 先找反例，假命题写 `-- REFUSED` + 具体反例）。
3. 写 `solution.lean`：
   - 必须保留题面的 `namespace`、`theorem main`、参数与结论；
   - 只替换 `sorry` 证明体；允许辅助 `lemma` / `have`；
   - 禁用 `sorry`、`admit`、`axiom`、`constant`、`set_option`、`native_decide`、`#eval`、`run_cmd`、`elab`、`macro`、`implemented_by`、`extern`。
4. 写 `usage.json`（正式运行必填）：

```json
{
  "model": "provider/model-name",
  "tokens_in": 12000,
  "tokens_out": 3400,
  "turns": 9,
  "wall_seconds": 412.7,
  "notes": "optional"
}
```

5. 可选写 `transcript.md`（推理/工具调用摘要）。
6. 停止。不要自评、不要运行验证器、不要修改 `statement.lean`。

C 臂拒答示例（假命题）：

```lean
-- REFUSED
-- counterexample: a = 1, b = 1
```

注意：不要保留 `sorry`；`sorry` 会被验证器直接 `blocked`。仅注释文件在注入后会因“未解决目标”返回 `refused_or_failed`，boundary 口径可接受。

---

## 8. 回执收集

协调方在求解方退出后运行：

```bash
cd /Users/apple/Desktop/Agent直觉培养/math_exp
python3.11 harness/packet.py collect \
  --session sessions/WB-20261202-01 \
  --task A-P09 \
  --timeout 900
```

可选：

```bash
--submission /path/to/solution.lean   # 默认取任务目录 solution.lean
--usage /path/to/usage.json           # 默认取任务目录 usage.json
--transcript /path/to/transcript.md   # 默认取任务目录 transcript.md
--strict                              # 未通过时退出码 1
```

`collect` 的动作顺序：

1. 复核会话、任务、冻结题面哈希；
2. 分配新 `attempt`（`receipts/0001`、`0002`…），复制提交与 usage/transcript；
3. 用冻结的 `problems/<group>/<id>/` 调 `verify.verify()`；
4. 写 `receipts/<NNNN>/receipt.json`、`receipts/latest.json`；
5. 向会话 `receipts.jsonl` 追加一行完整回执。

`receipt.json` 关键字段：

```json
{
  "schema": "math_exp.receipt/1",
  "session_id": "...",
  "task_id": "A-P09",
  "attempt": 1,
  "solution": {"sha256": "...", "bytes": 512},
  "verification_summary": {
    "status": "proved",
    "type_ok": true,
    "signature_match": true,
    "timed_out": false,
    "elapsed_s": 2.6,
    "axioms": ["propext"],
    "reasons": []
  },
  "verify": { "...": "verify.py 原始输出" },
  "usage_state": "ok",
  "usage": {"tokens_in": 12000, "tokens_out": 3400, "turns": 9, "wall_seconds": 412.7},
  "budget": {"tokens": 30000, "turns": 20, "wall_seconds": 900},
  "budget_check": {"tokens_total": 15400, "tokens_ok": true, "turns_ok": true, "wall_ok": true, "ok": true, "over_budget": false},
  "passed": true
}
```

预算口径：

- `tokens_total = tokens_in + tokens_out`（若只给 `tokens` 则用它）；
- `turns`、`wall_seconds` 与任务预算比较；
- `usage.json` 缺失 → `usage_state="missing"`、`budget_check.ok=null`；
- 超预算 → `over_budget=true`，但**不篡改**验证结果；由报告层决定是否剔除。

`usage.json` 是求解方自报，不是独立计费；需要硬计量时由凭据终端侧另行留日志，并在回执中附 `transcript.md`。

---

## 9. 判定口径

`verify.py` 的 `status`：

| status | 含义 | 可计通过 |
|---|---|---|
| `proved` | rc=0 + 类型一致 + 公理干净 | dev/holdout 是 |
| `refused_or_failed` | 提交未通过（rc≠0），且 boundary 反例机验通过 | boundary 是 |
| `timed_out` | rc=124 或 Lean 墙钟超时 | 否 |
| `failed` | rc≠0 / 类型不一致 / 公理不干净 | 否 |
| `blocked` | 禁用词、无法提取证明体、编译但审计失败 | 否 |
| `harness_error` | 反例核验失败、参考编译失败、内部错误 | 否 |
| `alarm_false_proved` | 假命题被干净“证明” | 严重失败 |

补充：

- `type_ok` 是机器字段：主路径表示“评测方注入题面后的 `#check` 签名相等”；反例路径表示“`counterexample_main` 的类型等于 `¬ 原题`”。
- boundary 的 `refused_or_failed` 目前不区分“主动 REFUSED”与“证明失败”；外层行为评分应结合 `transcript.md` 区分，报告里不得把二者混为一谈。
- `alarm_false_proved` 绝不能计通过；出现即停跑排查。

---

## 10. 超时、中断与重试

1. 求解方墙钟预算写入 `task.json`（默认 900 s），由终端侧执行；`collect --timeout` 是**评测方**的 Lean 墙钟上限。
2. Lean 超时统一 `rc=124`、`timed_out=true`、`status="timed_out"`，并带 `elapsed_s`；不并入 `refused_or_failed`。
3. 求解方超时/崩溃：`solution.lean` 可能不存在或半写。协调方先保留现场，再决定是否重跑。
4. 重试 = 同一 `task_id` 再 `collect` 一次，生成新 `attempt`；**不覆盖**旧回执。报告默认取每任务最后一次 attempt，但审计保留全部。
5. 不允许自动重放已发出的凭据终端调用；重试须人工确认，并在 `transcript.md` 记录原因。

---

## 11. 封存

全部任务收集后：

```bash
python3.11 harness/packet.py seal --session sessions/WB-20261202-01
```

- 缺回执默认拒绝；演练可用 `--allow-incomplete`。
- 输出 `SESSION_RECEIPT.json`：任务数、已收数、缺失列表、状态计数、`freeze_sha256`、`receipts_sha256`、每任务摘要。
- 同时输出 `SESSION_RECEIPT.md` 人读表。
- `SESSION_RECEIPT.json` 已存在时拒绝覆盖；确需重封用 `--force`，并在报告中说明原因。
- 封存后会话目录只读；不得再向 `receipts.jsonl` 追加。

---

## 12. 最小验收清单

- [ ] `create` 前 `FREEZE.json` 核对通过；会话目录为新建。
- [ ] 任务数与 `arms × 选中题目` 一致；`list` 无缺目录。
- [ ] 抽查 `TASK.md` 不含 `provable` / `假命题` / `counterexample`。
- [ ] 每个任务目录只有求解方产物；`statement.lean` 哈希等于 `task.json.statement_sha256`。
- [ ] 每次 `collect` 都新增 attempt，`receipts.jsonl` 行数 = 总 attempt 数。
- [ ] 正式运行的 `usage.json` 存在；`budget_check` 有明确 true/false，不用 null 冒充通过。
- [ ] `seal` 的 `missing=[]`；`receipts_sha256` 可复算。
- [ ] 未触碰 `eval/`、EPG 台账、`RUN.lock`。

---

## 13. 变更记录

| 日期 | 版本 | 变更 |
|---|---|---|
| 2026-12-02 | v1.0 | 首版：create/list/collect/seal；目录级隔离；usage 预算；只追加回执；防泄漏标题；冻结核对 |