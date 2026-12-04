# EPG v2.1 · v2.2 待办

> 记录人：SCNet（写码方）
> 记录日期：2026-11-27
> 状态：**本轮不修**
> 来源：第五波封板后复核（封板已执行，`eval/RUN.lock` 全字段已填、mode 444）

## 为什么本轮不修

`RUN.lock` 已封板（444、0 个 `<FILL>`）。这两条都改 `seal_run.py`，而 `seal_run.py` 是**产生当前这把锁的程序**。封板后改它，会出现"锁是按旧规则封的、脚本已按新规则校验"的口径分叉，且必须重跑全量回归。当前两条均无现实风险（下述），故记入 v2.2，不在本轮动。

**修的前提**：允许重封（`--unseal` 后新写 `RUN-<日期>.lock` 归档旧档），或第五波数据已回收完毕、不再需要本轮锁的验收口径。

---

## 待办 1 · `--thinking-level ""` 静默回退到锁内已有值

### 现象

显式传入空串时，`seal_run.py` **不报错，而是沿用锁里已有的档位**。若锁里已有合法值（如本轮 `high`），封板照常成功，且没有任何提示说明"你给的空值被忽略了"。

### 代码位置

`eval/validators/seal_run.py:290-302`

```python
raw_tl = (args.thinking_level or "").strip()
if raw_tl:
    ...                                   # 合法值 / "不适用" / 非法值报错
elif current.get("thinking_level") not in (None, FILL):
    values["thinking_level"] = current["thinking_level"]      # ← 静默继承
else:
    values["thinking_level"] = FILL       # 留空则拒封并点名
```

### 为什么它是孤例（不对称性）

| 字段 | 未提供时的行为 | 是否在 `--help` 声明 |
|:--|:--|:--|
| `temperature` / `top_p` | 直接取 `args.temperature` / `args.top_p`，**不继承**（`:275-276`） | — |
| `--system-prompt` | 沿用锁中已填值 | **已声明**：`不填则沿用锁中已填值，仍为 <FILL> 则拒封` |
| `--thinking-level` | 沿用锁中已有值 | **未声明** |

即：`--system-prompt` 的继承是**有意设计且公开的**（哈希值不必每次重给）；`--thinking-level` 的继承行为相同，却既没在 help 里写，也没有 `--ack` 之类的显式确认。同一份锁里三个"可选参数"三种语义，其中一种没写进文档。

### 当前为何无风险

生产锁已为 444，重封会被"已封板"拒绝，空值回退没有被触发的入口。本轮实际封板传的是 `--thinking-level high`，值正确。

### 将来何时咬人

1. **换模型重封**：新模型 `thinkingLevelMap` 不同，操作者想"留空看看默认"，实际拿到的是旧模型的旧档位，锁记的是一个当前命令行从未表达过的值。
2. **复制粘贴旧命令**：从旧档 `RUN-<日期>.lock` 旁的文档抄命令，漏了 `--thinking-level`，静默沿用旧值而非报错。
3. **脚本化封板**：变量拼命令失败产出空串，行为与"没传"完全相同，失败被吞。

共同点：**锁记录的条件不是操作者本次表达的条件，且无痕迹**。这与"条件冻结"的目的直接冲突。

### 建议修法（v2.2）

- 显式传入但为空串 ⟹ `SealError`，不做继承。区分"参数缺失"（`None`）与"参数给了空值"（`""`）。
- 若保留继承：至少 ① 在 `--help` 声明；② 触发时打印 `[seal_run] thinking_level 沿用锁中已有值：high`；③ 需要 `--ack-inherit` 才允许。
- 与 `--system-prompt` 的语义对齐后再决定哪个是标准。

### 验收判据

新增测试（置于 `eval/validators/tests/test_seal_run.py`）：

1. `--thinking-level ""` 且锁内已有合法值 ⟹ **rc≠0**，lock 未被改动（现有 `test_illegal_thinking_level_refuses_without_writing` 的 `""` 分支即覆盖此点，当前该分支靠"锁内无值"才通过）
2. `--thinking-level` 完全省略 ⟹ 行为须与 help 声明一致
3. 继承行为若保留 ⟹ 有可见提示且需显式确认

> 附注：`test_illegal_thinking_level_refuses_without_writing` 里 `""` 这一例在夹具自持模板（全 `<FILL>`）下通过，是"锁内无值所以落 FILL 再拒封"，**并未真正验证"空串必须报错"**。修本条时该断言需加强为"锁内已有合法值时传空串仍须报错"。

---

## 待办 2 · `round_id` 未持久化进 `RUN.lock`

### 现象

封板时传的 `--round R-20261127-01` **不写入锁**。锁里只有 `holdout_round: 1`（第几轮 holdout），没有 round_id。

### 证据

- `seal_run.py:37-39` `FIELDS` 十五项中**无 `round`**。
- `seal_run.py:222` `round_id = getattr(args, "round", None) or current.get("round")` —— 只**读**用于封板前检查台账是否已有本轮数据，全程**未写入** `values`。
- 生产锁 `eval/RUN.lock` 全文无 `round:` 行。

### 后果

**措辞更正**：原文写"断链"过强。准确说法是——**轮次标签无第三方锚点**：`round_id` 逐行自填，无任何权威值可比对；把一次失败的 holdout 行重贴成 dev 轮，机械检查不会报错（sha 未变、变的只是没人校验的标签）。行→锁是强绑定（`exp_meta.lock_sha256` 实算、校验端重算、篡改即 INSUFFICIENT），但轮→锁不存在。当前前提是"一把锁一轮"，故本轮不构成漏洞；若将来允许一把锁跑多轮或 holdout 重跑，本条升级为必修。

round_id 目前只存在于两处旁证：

1. `eval/RUN.probes.json` 的 `round_id`
2. 台账 `logs/skill_events.jsonl` 的 `exp_meta.round_id`（跑后才有）

二者都不是被哈希冻结的锁本身。但本轮的风险有限：一把锁只跑一轮，`exp_meta.lock_sha256` 已把每行数据绑定到这把锁，篡改会触发 INSUFFICIENT。真正缺的是"轮次标签"的第三方锚点——探针与台账的 round_id 两处都是人填，互不交叉校验；若将来允许一把锁跑多轮或 holdout 重跑，这里就是可重贴标签的口子。

### 建议修法（v2.2）

- `round_id` 进 `FIELDS`，封板时写入锁。
- **迁移注意**：旧锁（含本轮这把）没有该行。若按现有 `FIELDS` 逻辑，缺行 ⟹ 判为 `FILL` ⟹ **对已封板旧锁会全部判"未填"**。因此需要 ① 缺行时按"历史锁，不追溯"放行并告警；或 ② 提供一次性 `--backfill-round` 补写（但补写会改锁哈希，等于新锁，须归档旧档）。
- 与 `--round` 现有的"封板前查台账"职责合并：同一个值，既做前置检查，也落盘。

### 验收判据

1. 封板后锁内含 `round_id`，值与 `RUN.probes.json`、台账 `exp_meta.round_id` 三处一致。
2. 三处不一致时 ⟹ 拒封（这是本条真正的价值：把"一致性"从人工核对变成机器断言）。
   **零成本替代（v2.2 之前可用）**：封板时在 `--note` 手写 `round_id=R-xxx`；`note` 在 FIELDS 内、进锁哈希、人可读。本轮锁的 note 未写 round 且已 444，补不了。
3. 无 `round_id` 的旧锁 ⟹ 按声明的方式处理且行为有测试覆盖。

---

## 待办 3 · `pool` 未进 `exp_meta`，§3 第 5 条是否证条款但没有执行器

### 现象

`eval_mode_spec.md` 把「同一 `case_id` 出现第二个 holdout 轮次」列为 `3`（数据不足）的穷举之一，原文是**否证条款**：

> 5. 同一 `case_id` 出现第二个 `holdout` 轮次（一题一生只用一次，复用即整轮作废）。

但台账里**没有任何字段记录"这一轮用的是哪个池"**，所以这条规则没有机器执行者。派生指标只能输出一句话：

> 口径注：……跨轮同 case 按 (round, case) 各计一次，holdout 复用需人工核对。

即：规格写了"复用即作废"，实现只有"请人工看一眼"。

### 代码位置

| 事实 | 位置 |
|:--|:--|
| 否证条款原文 | `eval/eval_mode_spec.md:180`（§3 · `3` 的穷举第 5 条） |
| 现行"人工核对"措辞 | `eval/validators/derive_metrics.py:894-897`（口径注） |
| `exp_meta` 七键，**无 `pool`** | `eval/validators/record_run.py:322-330`：`round_id` / `case_id` / `arm` / `condition` / `lock_sha256` / `skill_version` / `model_observed` |
| `record_run.py` 无 `--pool` | 该文件内 `pool` 零出现 |
| `derive_metrics.py` 无 `pool` 概念 | 该文件内 `pool` 零出现 |
| `run_arms.py` 只把池当**文件路径** | `:89` `--pool` 缺省 `golden_holdout.md`；`:49-50` 只用于 `load_cases()` 读题，**不下传**给 `record_run` |

要点：池身份在编排时确实存在（知道自己在读哪个文件），但在**记账那一刻丢失**——`run_arms.py` 生成命令时没有把池身份传给 `record_run.py`，台账里只剩题号。

### 为什么不能用 `case_id` 前缀补

`HLD-` / `DEV-` / `CAND-` 前缀能把三池分开，但**前缀是命名习惯，不是契约，可手填**。用它做校验等于没有校验——写错一个字母就绕过了否证条款。故 `pool` 必须是显式参数，不得从前缀推断。

### 严重度定性

**这不是纯技术债，是否证条款缺执行器。**

- 与 `check_recon` 缺失同类：规则写进了规格，但没有任何代码执行它，等于靠自觉。
- 危害不对称：普通检查缺失是"错的数据没被拦住"；否证条款缺失是"**已作废的数据仍会被当作有效数据出结论**"。
- 为何仍不阻塞第五波：当前一把锁一轮、holdout 一次性使用（判据 8：每题 1 次）、复用动机小；且本轮 holdout 尚未开跑，没有已污染数据。
- 何时升级为必修：出现"同池重跑""dev 池误用 holdout 题""换锁重跑同一批题"任一情形，本轮及之后所有轮的 holdout 结论都会在无人察觉的情况下失效。

### 建议修法（v2.2）

1. `record_run.py` 新增 `--pool {dev,holdout,candidate}`，写入 `exp_meta` 第八键 `pool`。必填，不接受推断。
2. `run_arms.py` 透传：现在 `--pool` 只喂给 `load_cases()` 读题，须同时作为**语义值**下传进 `record_run` 命令（否则路径换了、台账仍不知道池）。
3. `derive_metrics.py` 实现 §3 第 5 条：按 `(pool=holdout, case_id)` 统计出现的 distinct `round_id` 数，`>1` ⟹ 判 `3`，`data_insufficient` 记 `holdout_reuse`，并点名冲突的两个轮次。
4. 前缀一致性（`HLD-` 与 `pool=holdout`）**只打 warning，不进判据**——理由见上，防手填反被当成校验。
5. 迁移：旧行无 `pool` ⟹ 记作 `unknown`，不参与第 5 条判定，但报告须给出"pool 未知行数"；**不得**按前缀或缺省值倒推。

### 验收判据

1. 同一 `case_id` 在两个 round 均标 `pool=holdout` ⟹ `verdict=3`、`data_insufficient` 含 `holdout_reuse`、报告点名两个轮次。
2. 同一 `case_id` 出现两次但其中一次标 `pool=dev` ⟹ 不触发第 5 条（跨轮同 case 仍按现有 `(round, case)` 规则各计一次）。
3. `--pool` 缺省或非法值 ⟹ `record_run` 用法错、**不写台账**（与现有"报告目录不存在"同类前置拒绝）。
4. 前缀与 `pool` 不一致 ⟹ 仅 warning，不改变 verdict。
5. 旧台账（无 `pool` 键）⟹ 不被误判为复用，且报告给出"pool 未知"行数。

---

## 三条的共同性质

前两条是**取证不足**，第三条是**规则无执行器**——都属"说的比做的多"：

- 待办 1：锁记录了一个命令行未表达的条件。
- 待办 2：锁没能记录它属于哪一轮。
- 待办 3：规格写了一条否证条款，台账却没有能执行它的字段。

与第五波已声明的限制（T=0 不确定性、浮动别名不可检出、工具快照 1/2）同源：**取证能力有边界，边界必须写明，不能用"没报错"当成"已证明"**。区别在于前两条是边界画在哪儿，第三条是**边界根本没人守**。

## 修改检查清单

动手前逐项确认：

- [ ] 第五波数据已回收，本轮锁的验收口径不再需要
- [ ] `--unseal` 归档旧档为 `RUN-<日期>.lock`（不覆盖）
- [ ] 三条各自新增测试，且**在旧锁（无 `round` 行）与新锁两种状态下**都跑通
- [ ] 待办 3 若动手：`--pool` 必须同时改 `record_run.py` 与 `run_arms.py` 的透传，只改一处会让台账记到与题库不符的池
- [ ] 全量回归（当前基线 174/174）保持全绿
- [ ] 生产不变量重新登记：跑前基线 stdout sha `03b73e41…`、台账 4 行 / `5e3bb45d…` 已因真实 run 变化，须以新基线为准
