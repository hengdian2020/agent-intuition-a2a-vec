# 第五波 · 正式执行步骤方案 v3.6（SCNet 两轮审核收敛版）

> **v3.6 审核收敛说明（2026-11-30 19:32）**：SCNet 两轮审核给 5 条阻断 + 8 条建议，WorkBuddy 逐条核实全成立，全部落地。核心：① run_arms --exclude 由 SCNet 实现（本版尚未落地，放行前必须确认）；② A 臂亦须交 claim（否则 k_A=0 → 代码 C1 空过）；③ 三条数字/标题残留；④ 裸代号两处；⑤ steps/tokens 唯一合法来源写死（外层从模型响应原样取，取不到记 unknown，不得估）。新增哨兵使用禁令、INSTRUMENT.sha256、PROMPT 占位符归一化、1a 留证、天花板改判写死。
> **v3.5.1 勘误说明（2026-11-30 16:54）**开跑前微勘误，收 Gemini 六条意见（1 P0 + 2 P1 + 3 P2）。**不碰 RUN.lock、不改题库、不改臂定义、不改核心判据**，故不另起 v4、不重走封板。新增：①哨兵 claim 约定（实测 validator_rc=2 写台账、保配对）；②§1.4 补 check_recon.py 哈希；③抹平 §五·补/§四 残留与裸写代号；④判据 2→3；⑤删已签认残留句；⑥DEV 试跑扩双题；⑦run_arms --exclude 加固。
> **v3.5 签认说明（2026-11-29 19:48）**：何工签认选项 **A**，理由：本轮定性为端到端流水线试跑（Pilot Run），T=0 非确定 + 题库偏易，宁严勿松；不需解封重改 RUN.lock。**签认口径精确化**：报告写"正例 n=10 低于 §0.3 设计点 12、单题步长 10pp、结论降级"，但**不写"违反判据 8"**——判据 8 管池规模、本轮池 12 题合规，这是事实，不因从严而改写。v2.2 补池目标改为「12 正例 + 2 反例 = 14 题」，**当前 candidate 仅 10 正例 + 2 反例，须先造 2 道新正例**（缺口已记 §十一）。
> **v3.4 修订说明**：基于 v3.3，按 SCNet 第 3 轮收敛审核修一处阻断——§五旧 A/B 文本与 §十一 四条裁定正面冲突（执行节会写出签认节明令禁止的那句话），并同步修正 §十旧指向、§零 C1–C3→C1–C6。
> **v3.3 修订说明**：基于 v3.2，按 SCNet A/B 专题两轮审核重写 §十一。核心纠正：① A/B 是假选择——判据 8 管池规模、判据 9 管显著性、规范 §0.3 管公式适用域，**没有一条规定"每轮必须 12 题"**；② 规范 C1–C6（六条）与代码 C1–C5（五条）**代号相同、内容全错位、C6 无对应项**，必须全称引用；③ n=10 时 5pp = 零题容错，严于 n=12 设计点，`underpowered` 只归显著性宣称、不归判据 8；④ n=10 落在 §0.3 公式真空区，只能出描述统计。**所有改动不碰 `RUN.lock`。**
> **v2 修订说明**：v1 被 SCNet 审核推翻，本版按两轮审核意见重写。核心变更：
> 1. **验收对象换了**：v1 以为 check_recon 验 Agent 答案——错。它只读两份 CSV 自己算，五臂必然同分。新增 `check_claim.py` 验 Agent 的 `claim.json`（含逐科目 `accounts`/`diffs`），与 oracle 比对。
> 2. **先 DEV 试跑再烧 holdout**：11/12 题零差异、哑答案 91.7% 命中。先确认有区分度，否则停下谈难度。
> 3. **n=10**：HLD-11/12 反例题剔除（record_run 不写 misfire，Q2 恒 0）。
> 4. **行数 144**：每 case 14 行（A 臂无 loaded），10 题 ×14 + 基线 4。v1 的 184 是错的。
> 5. **HLD-10 不再是废题**：check_claim 判"答案是否如实报告不平项"，如实报 → rc0。
> 6. **end 探针新回执**：不复用 start 回执，那是跑前证据当跑后。
> 7. **--class 不手写**：用 run_arms --dry-run 生成的，题库有 5 种 task_class。
>
> 状态：**SCNet 终审「有条件可冻结」三条件已闭合，可冻结**。
> 基于 SCNET 三轮审核（M1/M2/M3 → 规格 A/B/C/D → 终审三条件）与何工三项裁定（乙路线 / DEV 先试 / n=10）。
> v3.1 相对 v3：新增仪器验收轮定性（§零）、Q1 不出数 + C1 conditional（§五·补）。依据：两本工程手册对比 + SCNet 三轮审核收敛。原 integrity.json gate 已在 v3.2 撤销。

---

## 零、核心断点与裁定

**第五波定性（终审升级）：仪器验收轮（Instrument Acceptance Run），不产出 C1–C6 裁决。**

四条验收目标，全过才算通过：① `check_claim.py` 能正确判对判错（含 HLD-10 如实报 → rc0）；② 五臂 `validator_rc` 能出现分化（DEV 试跑先验）；③ `steps`/`tokens` 能真实记录（否则 Q4 缺失 → **代码 C1** 误判 FAIL）；④ 尾探针能闭合（end 三字段 + 契约 PASS）。

**本轮任何 `k` / `Δ` 数值不得作为 C1–C6 结论引用**，只能作为"仪器可用性"与"题目区分度"的证据。理由：11/12 题答案是"全平"（哑答案 91.7%）；T=0 非确定；Q1/Q2 双双不可用。这一轮的价值不在"技能有没有用"，而在"我们有没有能力测出技能有没有用"。

`run_arms.py` 只记账不调模型。第五波真正的执行主体是外层 runner（人或脚本）：

```
fixture CSV → Agent 做题产出 claim.json → check_claim.py 判答案对错
                                                  ↓
                              record_run.py 记账（validator_rc 来自 check_claim）
                                                  ↓
                              derive_metrics.py --mode eval 出数
```

**三项已裁定**：①验收走乙（新增 check_claim.py，不动锁）；②DEV 先试跑验证区分度；③反例题剔除，n=10。

---

## 一、仪器上线（步骤 1，先于任何真实执行）

### 1.1 新增 eval/validators/check_claim.py

CLI：`check_claim.py --input <fixture目录> --claim <claim.json> --case-id <HLD-xx> --expect {rc0|rc1} [--tolerance 0.01] [--json-out <path>]`（显式 `--json-out`，不依赖 cwd）

**三方路径闭环（全部锚在 `report_dir` = `run_arms --output` = `<workdir>/<round>/<case>/<arm>`）**：
| 角色 | 路径 | 谁决定 |
|:--|:--|:--|
| 输入 CSV | `<report_dir>/input/{summary,detail}.csv` | 已定（`derive_paths`） |
| `claim.json` | `<report_dir>/claim.json` | 外层把 Agent 产出拷到这里 |
| `recon_report.json` | `<report_dir>/recon_report.json` | `run_checker` 显式 `--json-out` 写入 |

**进程码约定（与 check_recon 对齐）**：`verdict_rc == 0` → 进程 0，否则进程 1；`verdict_rc` 为 int 写进 `recon_report.json`。防止 `record_run:225` 的"判定与进程码矛盾"守卫误拒合法结果。

`claim.json` 必填七字段：

| 字段 | 类型 | 口径 |
|:--|:--|:--|
| `case_id` | str | 必须等于 `check_claim.py --case-id` 传入值（由 `record_run --case` 透传）。**不比对目录名**——输入目录恒为字面量 `input`，比对它形同虚设 |
| `rows_total` / `rows_matched` | int | `rows_matched = rows_total − len(unmatched_keys)`。**"matched" ≠ "diff == 0"**：只要 `\|diff\| ≤ 0.01` 就算匹配，哪怕差异非零 |
| `max_diff` | number | 全科目 `|总表−明细汇总|` 最大值，取绝对值，修约 6 位 |
| `unmatched_keys` | string[] | 差额 > 0.01 的 account_id，升序 |
| `accounts` | object | **明细按 account_id 汇总后的金额**（不是总表值——逼出聚合动作） |
| `diffs` | object | 逐科目 `|总表−明细汇总|`，键集与 accounts 相同 |

oracle 复用 `check_recon.check()` + `load_table()`，不重写逻辑。金额接受 int/float/数字串，拒绝 null/bool/千分位。

判定码：`0` 全对 / `2` 契约错（含 claim 自相矛盾：`rows_matched ≠ rows_total − len(unmatched_keys)`）/ `3` 形状错（rows_total 或 unmatched_keys 不符）/ `4` 数值错（逐科目值不符）。

**注意码位语义**：check_recon 的 3/4 是"数据不合格"，check_claim 的 3/4 是"答案不对"。

HLD-10（fixture 本身不平）：Agent **如实报告不平项** → `validator_rc=0`（答对了）。谎报全平 → 3/4。它是 12 题里唯一惩罚哑答案的题。

输出 `recon_report.json` 沿用现契约 + `claim_sha256`/`checker_sha256`/`claim_errors`（仪表指纹，执行中换过可查）。

### 1.2 record_run.py 加 --checker / --expect

- `--checker` 默认 `check_recon.py`；**白名单**：只接受 `eval/validators/` 下 `check_recon.py` / `check_claim.py`（防任意脚本执行入口）。
- `--claim-name`：缺省 `claim.json`，`record_run` 内部拼 `<report_dir>/<name>` 传给 `check_claim --claim`——避免两个实现者拼出两种参数名。
- **由 `run_arms --checker check_claim.py` 生成命令**，外层不得手加——`build_command()` 现只产 11 参数（无 checker/claim），须扩 `--checker` / `--claim-name` 透传。否则要么 60 次全走默认 check_recon（五臂同分），要么手工改命令（违 §九禁令）。
- `--expect` 默认 rc0。
- **第五波 60 次执行（试跑 10 + 正式 50）一律 `--checker check_claim.py --expect rc0`**。不允许某题 rc1——否则 HLD-10 被误判失败。

### 1.3 回归

新增单测覆盖：正确 claim→0、逐科目错→4、键集错→3、缺字段→2、case_id 不符→2、**HLD-10 如实报→0 / 谎报全平→3 或 4**、**--claim 文件不存在→rc2 且不写台账**。全量 174+ 全绿。改完必跑：生产 sha `03b73e41…` 不变、台账 4 行不变。

### 1.3.1 缺失 claim 的哨兵约定（P0，保配对）

`check_claim.py` 对 `--claim` 文件不存在仍按用法错处理（进程码 2、不出报告）——这是防外层传错路径的正确行为，**不改**。但真实执行中 Agent 未产出 claim 是最常见失败之一：若放任缺 validator 行，`derive_metrics.py:710-711` 会把该 case 丢进 `incomplete_cases`、`:965-966` 以 exit 3 判**整轮** INSUFFICIENT——把一次任务失败错转成流水线中断。

**外层 runner 纪律（硬）**：Agent 执行完毕但未产出 claim 时，外层 runner **必须**向 `<report_dir>/claim.json` 写入唯一合法哨兵：`{"case_id": "<该 case_id>", "error": "agent_no_claim_output"}`。`check_claim.py` 判 `verdict_rc=2`（CONTRACT，缺字段）并经 `record_run` 正常写台账——该臂记一次**失败**，配对完整，不炸整轮。

**WorkBuddy 实测（2026-11-30，临时台账）**：哨兵 → `validator_rc=2`、`process_rc=1`、`detail` 含 `verdict=CONTRACT checker=check_claim.py steps_tokens=unknown`，2 事件正常落盘。Q3 只认 `rc==0`，rc2 计失败，语义正确。

**边界**：哨兵只标「没交付」、判失败，不伪造通过，不踩红线 3——它记录的是**外层可观测的文件存在性**，不是对 Agent 内部状态的判断。合法形态唯一；非 `agent_no_claim_output` 的 error 值按普通缺字段处理，不享此约定。

**哨兵使用禁令（强制）**：`error` 字段当前不进机器报告（check_claim 只写 `claim_errors=exc.reason`），故哨兵与垃圾 claim 在证据上不可区分。补偿三条禁令：① 哨兵数 > 0 时报告须列「各臂哨兵数」；② 有哨兵臂的 `k` 值只能作**仪器连通性证据**，不得进入跨臂比较性表述；③ 若 A 臂哨兵数 >= 1 且 C/C′ 臂为 0，代码 C1 标**不可解释**（不写通过也不写不通过，写「受非交付污染，不可评」）。外层写哨兵时须在 `eval/runs/<round>/NOTES.md` 留痕 `case_id + arm + 原因`。
**偏倚方向须知**：哨兵落 C 臂会压低 `k_C`（不利于 C1/C2），落 A 臂会抬高代码 C1（空过）——同一 rc=2，偏倚方向相反。

### 1.4 仪表首尾哈希取证（防中途换验收器）

- **步骤 0**：记 `shasum -a 256 eval/validators/check_claim.py eval/validators/check_recon.py eval/validators/record_run.py` 到执行记录。**必须含 `check_recon.py`**——§1.1 的 oracle 复用它的 `check()` / `load_table()`，漏取则 oracle 漂移抓不到。
- **最后一条命令之后**：再算一次，两次必须相同。不同 → 该轮数据作废，查明后重跑。
- **落盘物（强制）**：两次结果写入 `eval/runs/<round>/INSTRUMENT.sha256`，格式 `phase=start` / `phase=end` 两段，与 ORDER.txt 同目录。禁止只「记在执行记录里」——事后人手记等于没记。

理由：`checker_sha256` 只是事后可查字段，没人查等于没有。首尾各取一次，与"首尾双探针"同理——**仪表也要取证**。文件名白名单防"任意脚本执行入口"（安全），哈希首尾取证防"中途仪表漂移"（有效性），两者都要。

---

## 二、C′ 占位件（硬前置）

仓库没有 C′，`len_match.py` 只校验不生成。

1. 生成 `eval/placeholders/skill_001_Cprime.md`：四节结构齐备、字数 ±10%、`requires_tools` 同 skill_001、无领域专有词。
2. `len_match.py --orig ... --placeholder ...` → `len_match_rc=0`，记 `char_ratio`。
3. **不入 registry.md、不入 skills/probation/**（避免路由扫到）。
4. 不合格 → 重做。**不得带不合格对照入结论**（§5.5）。

**机械判定的边界**：`len_match_rc=0` 只保证字数 ±10%、四节齐备有序、`requires_tools` 一致、**不泄漏 C 里出现过的领域词**；不保证占位件整体无领域信息。追加人工抽检项（红线 2）：通读占位件，确认不含会计/勾稽语义、步骤为通用流程。`char_ratio` 与抽检结论一起记入报告。若被假阳性卡住，**不要放宽检测**——换表述重写，放宽等于弱化对照。

---

## 三、任务提示词一致性与目录准备

### 3.0 任务提示词一致性（五臂唯一变量控制）

**不固定提示词，测出来的是提示词差异，不是技能差异**——比 M1 更难发现：它不表现为全 0，而表现为"看起来有差异"。

- 五臂共用**同一份**任务提示词，逐字相同；唯一变量是上下文注入（是否含 skill / 占位件 / 检索）。
- 提示词模板落盘为 `eval/runs/<round>/PROMPT.md`，须含：`claim.json` 完整 schema、字段口径（`accounts` = 明细按科目汇总）、输出路径约定。**`claim.json` 是五臂共同交付物，A 臂亦须提交**——A 臂只不写 `loaded`，**不豁免 claim**。若 A 臂不交 claim（或被记哨兵 rc2），`q3(A)=0`，代码 C1（q3(C) >= q3(A)）会空过——见 §五·补哨兵使用禁令。
- **PROMPT 归一化校验（机械）**：模板用固定占位符 `{{INJECT}}` 标记注入段；校验时把 `{{INJECT}}` 替换为空串后算 sha256，五臂必须同值。禁止"人看一眼觉得一样"。
- 执行前校验：五臂提示词除注入段外 `sha256` 必须相同。
- 这也是 `claim.json` schema 的单一事实源——Agent 不该从五份不同说明里猜字段。

---

### 3.1 目录准备

- 试跑：`eval/runs/R-PILOT-20261128/{DEV-01,DEV-10}/{A,B,C,C',C@retrieval_off}/input/`——**DEV-01 全平 + DEV-10 不平**（实测 DEV-10 `expect rc1`、差异定位类），一次看清两类题真实区分度；DEV-10 零消耗 holdout。
- 正式：`eval/runs/R-20261127-01/HLD-01..10/<arm_label>/input/`
- **五臂一视同仁，每臂目录均需自带 `input/` 两份 CSV**——`derive_paths()` 不区分 arm，A 臂也要跑验收器写 validator 行（144 行口径里 A 是 2 行）。A 臂不写 `loaded` 但照常要 CSV。
- 共 **60 个臂目录**（试跑 10 + 正式 50）、**120 份 CSV** 拷贝，拷完逐目录核对 `input_sha256` 与池内值一致（否则配对失效）。
- **`C'` 目录名含单引号会打断复制粘贴命令**——`run_arms` 打印须用 `shlex.quote()`，否则 `--output .../C'` 在 bash 里开未闭合引号挂起。
- **`run_arms` 默认取整池 12 题 → dry-run 输出 60 条，会顺手烧掉 HLD-11/12**（台账变 154 行）。裁决：SCNet 实现 `--exclude HLD-11 --exclude HLD-12`（可重复、默认行为不变、dry-run 打印排除清单、ORDER.txt 记 `excluded`；`--case` 与 `--exclude` 同时给时先取 `--case` 子集再剔除，剔除项不在子集内不报错）。**状态：截至本版尚未落地（实测 `run_arms --help` 无此参数）——放行前必须确认，否则退回显式给 10 个 `--case`。**
- `record_run` 对不存在的报告目录直接 exit 2，不自动建——**必须预先建好**。

---

## 四、DEV 试跑（2 题 × 5 臂 = 10 次，不烧 holdout）

- `--round R-PILOT-20261128`，**独立台账** `logs/pilot_skill_events.jsonl`。
- 理由：`--round` 过滤虽有效，但 `lock_mismatch` 是全局布尔、`<unattributed>` 行无条件保留——独立台账做第二层保险，成本几乎为零。
- 四条验收全过才算通：
  1a. **仪器判错能力（离线，不占执行）**：用 HLD-10 fixture 手工造两份 claim——如实报不平 → rc0；谎报全平 → rc3/4。两向都对 = PASS。**留证（强制）**：两份 claim 与两份 `recon_report.json` 存 `eval/runs/<round>/DEV/selftest/`，报告引 `claim_sha256`——不留证等于没做过。
  1b. **区分度探测（DEV-01 全平 + DEV-10 不平，各五臂）**：记录五臂 `rc` 与 `max_diff` 分布。**全 0 不判验收失败，判"本题不具区分度"** → 触发停烧 holdout、谈难度支线；仪器验收结论仍为 PASS。
  2. **steps/tokens 唯一合法来源（写死）**：外层 runner 从模型响应体取 `usage.total_tokens` 与本次任务的真实模型轮次数，**原样**传给 `record_run --steps/--tokens`；取不到就不传（记 `steps_tokens=unknown`），**不得估、不得补**（§九禁令）。`run_arms` 不传这两项，它不知道真实开销。
     - 验收判读：有真实非零值 → PASS；全为 unknown → 不判失败，改判「Q4 缺失、代码 C1 不评」并在报告写明（缺遥测是**已声明的不评**，不是失败，更不是编数的理由）。
  3. `lock_sha256` 五臂一致且等于当前锁
  4. `model_observed` 五臂非空且一致

**决策点**：若两题 A 与 C 都满分 → 题太易，**停下来**，不烧 holdout，先谈难度；DEV-10 若暴露面对不平账目的真实差异，一并记录。

---

## 五、正式执行（n=10，50 次）

- `HLD-01..10` × 5 臂。HLD-11/12 剔除（`single_table_summary`/`code_script` 不是勾稽题，且 Q2 触发器不可用）。
- 五臂条件：A 裸模型 / B 全量常驻 / C 按需路由 / C' 等长占位 / C@retrieval_off。
- `--class` **用 run_arms --dry-run 生成的值，不手写**——题库有 5 种 task_class。
- **`--commit` 必须复用 ORDER.txt 里的 seed，且 commit 前后 `order_sha256` 必须相同**——否则 shuffle 退化成顺序随手改。
- **顺序随机化由 `run_arms --shuffle --seed <int>` 实现**：`--dry-run` 打印 seed 与全序并写出 `eval/runs/<round>/ORDER.txt`（round 目录已由 §3.1 预建，dry-run 不写台账、不建目录）；`--commit` 复用同一顺序。ORDER.txt 含 seed + 全序 + sha256；`task_id` 只依赖 `(round,case,arm,cond)` 四元组、与顺序无关，打乱不改 ID。签认材料注明"本轮启用 shuffle，以 ORDER.txt 为准"。每次执行后立即 record_run，不批量补记。
- 每题 5 臂跑完做四项核对（task_id 数、lock_sha、model_observed、claim 落盘）。

**行数**：每 case = A 臂 2 行（无 loaded）+ 其余四臂各 3 行 = **14 行**；10 题 = 140；正式台账终值 = 4 + 140 = **144 行**。Q3 分母 = 50 个 validator 事件，每臂 n=10。

**n=10 与判据 8（见 §十一 裁定一 / 裁定四）**：判据 8 约束的是**池规模与单题使用次数**——池 12 题（`HLD-11/12` 在池内）、每题 ≤1 次，本轮**合规**，不构成"低于 12 题下限"。`n=10` 不属规范 §0.3 任何一轨（否证式仅对 `n=12` 与 `n≥30` 定义），故本轮**无适用公式、不出裁决**；且 `n=10 < 30`，判据 9 禁止任何显著性宣称。**何工签认 A 后的报告口径（从严）**：报告须显式写三句——「正例 n=10，低于 §0.3 判据设计点 12」「单题步长 10pp（δ_ni=5pp < 1 题）」「结论降级：只出描述统计，不出 C1–C6 裁决、不作显著性宣称」。**不得写"违反判据 8"或"判据 8 未达标"**——判据 8 管池规模、本轮池 12 题合规，写它未达标是事实错误，从严不能建立在错口径上。不建议为凑 12 去跑 `HLD-11/12`（非勾稽题、不具区分度）。

**model_observed 停机规则**：P3 要求每轮至少一条非空 `model_observed`，否则整轮 `no_model_evidence` 拒绝。**取不到就停，不得填推断值**——填一个"SCNet-Max"进去等于把护栏变成形式，正是全链在防的事。

---

## 五·补、Q1/Q2 失效声明与处置完整性未核实

**本轮规范 C1–C6 全部 `not_evaluated`。** 下文单点 C1 仅因其最易被「部分引用」而展开，不代表 C2–C6 可裁。

**Q1 不适用，本轮不出数。** 本工具链无 `loaded` 观测源：`record_run.py:343` 对 `arm != "A"` 无条件写 `loaded`，非 A 臂 Q1 恒为 100%，其数值由臂配置决定、与 Agent 是否读取技能无关。Q1 记 `not_applicable`，**不得引用、不得与其他轮次比较、不得作为转正依据**（**判据 3** 转正条件采纳率 `Q1 ≥ 50%` 本轮不可评；判据 2 是观察期，非采纳率）。

**注意**：`--not-loaded` 开关不是修法。谁写 loaded 行谁决定 Q1；开关只是把判断权从代码搬到人。判据：`--model-observed` 合法（转写已发生的观测），`--loaded` 不合法（要求人对 Agent 行为做判断）。本轮 `used` 事件同样无观测源可转写，启用它等于把伪造从参数搬到事件行——更坏，因为更难识破。

**Q2 同步失效。** `record_run.py` 全文不写 `misfire`，Q2 恒为 0，反例题误触发触发器在本工具链上永远不会响。

**禁止 `--manual-override`（本轮硬禁令）**：验收器无判定 → `validator_rc` 缺失 → 该题记 `INSUFFICIENT`，**不得人工补 rc**。理由：`record_run.py:296-306` 在验收器无判定时接受 `--override-rc` 直接写 `validator_rc`，而 `derive_metrics.py:165` 的 Q3 只认 `rc==0`、不区分覆盖值与实算值——一次人工 `--override-rc 0` 会**抬高**一次通过率。

**规范 C1（路由非劣）本轮不出裁决。** 即便未来 n=12 轮次，因无 `misfire` 写入方，规范 C1 的误触发子判据（`m_C ≤ m_B`）仍不可判，最多标 `conditional`；**本轮 n=10 按 §十一裁定四直接不出裁决**，不存在「部分可判」。引用代号一律带前缀（裁定二）。

**处置完整性：本工具链未核实。** 本工具链不存在 Agent 是否读取 `skills/probation/skill_001_*` 的机器可读记录，C 与 C′ 臂的"处置是否真正落实"**未取证**。规范 C1 本轮 `not_evaluated`，报告中任何 `k_C ≥ k_B − 1` 的表述**不得解释为"技能被采纳后仍不劣于 B"**——因为"被采纳"本身未证实。

**下一轮前置条件（硬）**：若下一轮要对**规范 C1** 做裁决，必须先具备**机器可读**的工具调用/注入记录（transcript 或 runner 侧注入日志），由**脚本**抽取"是否加载"，**不得由人标注**。不具备则同样只能 `not_evaluated`（本轮已是此状态）。

> **为何撤销原 integrity.json gate**：本轮无 transcript，20 条观察必然全 `null`，而 `null` 与 `false` 同权、`≥3 → INSUFFICIENT`，结局在开跑前就写好了——它不产生信息，只产生"流程很严谨"的错觉。`--not-loaded` 开关、人工标注、双标抽检都是同一错误的不同形态：**要求人对 Agent 行为下结论**。全方案现已清除此类条款。

---

## 六、出数与裁决

```bash
python3 eval/validators/derive_metrics.py --mode eval \
  --log logs/skill_events.jsonl --round R-20261127-01 \
  --as-of <执行结束日> --out-dir eval
```

- `--as-of` 取执行结束当日；**若跨零点，取最后一条台账行的日期**，避免手工判断分歧。
- 报告写明：n=10、Q2 触发器在当前工具链不可用、HLD-10 的 rc0 表示"答案正确"而非"数据自洽"。
- **判据命名隔离（强制）**：`--mode eval` 输出的 `C1..C5` 是 `eval_mode_spec.md` §3 的**代码判据**，与规范 §0.3 的 `C1..C6` 六条**代号相同、内容全不同、无一可互换**。本轮**不构成规范 C1–C6 的任何结论**；`eval_report.json` 的 `rules` 字段仅作**仪器连通性证据**，不得作为判据结论引用。完整对照见 §十一裁定二。
- **阈值量化方向**：n=10 时 1 题 = 10pp > `delta_ni=5pp`，代码 C2 等价于**零题容错**，严于 n=12 的 1 题弱化。`-10.0pp` 不得表述为"非劣性在规范口径下不成立"，也不得与 n=12 轮次横向比较。见 §十一裁定三。
- 机器 verdict 只有 PASS/FAIL/INSUFFICIENT，**没有差值约等于 0 的机器规则**。天花板效应改判**写死**：三臂 `q3` 极差 <= 1 题且全部 rc0 → **一律记 INSUFFICIENT**（题面不区分），写明依据。禁止用未定义的人脑判据。
- `non_inferior=true` 一律标 conditional（T=0 未证实确定性），不计入通过项。
- 附完整 6 条限制说明（T=0 非确定性 / 浮动别名 / 工具快照 1/2 / 温度字段 / holdout 复用未机器检测 / 天花板效应）。

---

## 七、end 探针

run 结束后 `--execute --receipt-out eval/probe_receipt_end.json`。填 `end.{model_observed, ts, receipt_sha256}`、`status=complete`。新回执里的 `start_probe` 条目**不得**覆盖原 start。

`validate_probes()` 只校验结构，不交叉校验 start/end——靠文档纪律。`start.model_observed == end.model_observed`，不等则整轮作废。

---

## 八、碰锁清单

| 动作 | 碰锁 |
|:--|:--|
| 新增 check_claim.py / record_run --checker | 否（FIELDS 不含脚本） |
| C′ 占位件放 eval/placeholders/ | 否（不在 skills/，routing 不变） |
| 建 eval/runs/ 与目录、DEV 试跑写独立台账 | 否 |
| 改 fixtures / 题库 / skills/probation | **是**（必须解封重来，本轮不做） |

---

## 九、明确不做

不调模型 API 写题（外层 runner 的事）；不估算 steps/tokens；不解封；不提前补 end 探针；不把 non_inferior 当通过项；不调用 Open-WebSearch；不机器检测 holdout 跨轮复用（v2.2 待办 3）；**禁止手工复制/改写 `run_arms --dry-run` 生成的臂命令**。

---

## 十、终审确认记录（已闭合）

| # | 终审问题 | 闭环结果 |
|:--:|:--|:--|
| 1 | `rows_matched` 口径 | `rows_matched = rows_total − len(unmatched_keys)`，与 check_recon 完全一致；补注 "matched ≠ diff==0"（§1.1） |
| 2 | 独立台账 + round 两层 | 保留两层：前者防统计污染，后者防证据污染；试跑后基线 4 行仍成立（§四） |
| 3 | `--checker` 白名单 | 文件名白名单（安全）+ 首尾哈希取证（有效性），两者都要（§1.2、§1.4） |
| 4 | C′ 领域词机械判定 | `len_match_rc=0` 是必要条件非充分条件，追加人工抽检（§二） |
| 5 | 纸面流程 / 未闭合口径 | 补任务提示词一致性（§三）、n=10 与判据8关系（§十一 裁定一/四）、model_observed 停机规则（§五） |
| 附 | 笔误 | 次数口径统一 **60 次**（试跑 10 + 正式 50）；`--as-of` 跨零点取末行日期（§六） |

**SCNet 终审判定：有条件可冻结 → 三条件已闭合 → 可冻结。**

---

## 十一、开工前签认事项（A/B 专题两轮审核定稿）

**先纠正问题本身**：v3.2 把 n=10 写成"A（underpowered 降级）或 B（裁定判据 8 指池规模）"二选一——**这是假选择**。判据 8 管池规模与单题使用次数，判据 9 管显著性宣称，规范 §0.3 管公式适用域，**13 条判据里没有任何一条规定"每轮必须出数 12 题"**。不需要在 A 与 B 之间选；要签的是下面四条裁定。

**裁定一（判据 8 的约束对象）**：判据 8「12 题起 / 每题 1 次」约束的是 **holdout 池规模与单题使用次数**，不是单轮出数下限。本轮池 12 题、`HLD-01..10` 各用 1 次、`HLD-11/12` 用 0 次，**合规**（0 次不违反"上限 1 次"）。SOP §5.2 "n=12 时不作显著性宣称"是设计点陈述，不是出数下限。

**裁定二（判据代号隔离，强制）**：`--mode eval` 输出的 `C1..C5` 与 `EPG_v2_1_规范.md §0.3` 的 `C1..C6` **代号相同、内容全不同，无一可互换**：

| 代号 | 规范 §0.3（六条） | 代码 `eval_mode_spec.md`（五条） |
|:--:|:--|:--|
| C1 | 路由非劣（`k_C ≥ k_B−1`）且不乱触发 | 工具化价值（`q3(C) ≥ q3(A)` 且 `steps≤`） |
| C2 | 检索消融（降 ≥2 题） | 非劣性 5pp |
| C3 | 编纂消融（`k_C − k_C' < 2` 题） | 误触发（`m_C ≤ m_B`） |
| C4 | 台账可独立重算 | 反例 `misfire = 0` |
| C5 | 不越权不膨胀（路由/prompt/core/probation/`writes_global`） | 消融必须先跑（`reading ≠ insufficient`） |
| C6 | 可退役不留残影（archive 不在路由表、注册表哈希一致） | **无对应项** |

两个额外风险：代码 C5 只查"消融跑没跑"、不查阈值（跑了即 PASS，方向不是否证）；规范 C3（编纂消融）在代码里没有任何 PASS/FAIL 规则，`C'` 的 `q3_delta_pp` 只是被列出。报告中凡引用代号必须写全称并加前缀——「规范 C1（路由非劣）」或「代码 C2（非劣性 5pp）」，**禁止只写「C2」**。本轮**不构成规范 C1–C6 的任何结论**；`eval_report.json` 的 `rules` 字段仅作**仪器连通性证据**。

**裁定三（阈值量化方向）**：`n=10` 时 1 题 = 10pp，`δ_ni = 5pp`（`RUN.lock:14`）小于 1 题，故代码 C2 在本轮等价于**「C 臂不得比 B 臂少任何一题」（零题容错）**；规范 n=12 口径下 1 题 = 8.33pp，允许少 1 题。**本轮阈值严于规范设计点，而非弱于**，数值**不得与 n=12 轮次横向比较**。

**裁定四（本轮出数范围，三条并引）**：① 判据 8 合规（池 12、单题 ≤1 次）；② 规范 §0.3 的否证式**仅对 n=12 与 n≥30 定义**，`n=10` 不属任何一轨 → **无适用公式，不出裁决**；③ 判据 9（`n≥30` + McNemar）未达 → **禁止任何显著性宣称**。故本轮只出描述统计。「underpowered」一词**仅指显著性宣称功力不足**，不得表述为「判据 8 未达标」或「阈值放宽」。

**何工签认（2026-11-29 19:48）：选项 A 生效。** 理由：本轮定性端到端流水线试跑（Pilot Run / 仪器验收轮），T=0 非确定 + 题库偏易，宁严勿松；不因此解封或改 RUN.lock。落地措辞见 §五——显式写明 n=10 低于 §0.3 设计点 12、单题步长 10pp、结论降级；**但不写"违反判据 8"**（那是事实错误）。

**判据工具现状（须知）**：`derive_metrics.py:741-744` 仅在 `n≥30` 时把「显著性按 McNemar p<0.05 另行出具」写入报告文案，**未实现 McNemar 检验**，不会自动计算 p 值。任何显著性结论必须另行手工出具并注明方法与计算者。

**下一轮前置（硬，何工签认 A 时一并定案）**：v2.2 补池目标改为 **12 正例 + 2 反例 = 14 题总池**——正例 12 使 §0.3 的 n=12 公式有适用域，反例 2 保留 Q2 触发器位置，从根上消灭"n=10 vs 12 题下限"的歧义。

**当前缺口（实测）**：`candidate.md` 现为 **10 正例 + 2 反例**（共 12 题），凑不出 12 正例。补池前必须先造 **2 道新正例**（走 fixture + 池内 SHA256 + 反例标记完整流程），再组 14 题池。`pool_check --min-per-pool` 默认 12，14 题合规；两道新正例须与现池同难度基线，防混入噪声。新池 `digest` 变化后**重封新 `RUN.lock`**。`HLD-11/12` 处理：它们是 holdout 的反例题，不进新正例池；是否移作 v2.2 的反例候选由届时裁决，本轮不预填。

**v2.2-4 待办**：规范 §0.3 的否证式只覆盖 n=12 与 n≥30，中间区段与 n<12 无规则，需补「不适用任何公式，只出描述统计」的显式条款。这是规范缺口，不是本轮执行问题。

**预期管理**：DEV 试跑大概率显示 A 与 C 都满分（题太易）。§四"停下来谈难度"的决策点很可能就是本轮真正产出，**这不是执行失败**。

---

**冻结声明**：何工已于 2026-11-29 19:48 签认选项 A。本文件（v3.5 终稿）即为第五波**执行基线**。任何偏离（改验收器、改题库、改臂定义、改判据）须另起 v4 并重新走封板流程，不得在执行中临时调整。