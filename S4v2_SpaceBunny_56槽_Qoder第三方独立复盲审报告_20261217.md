# S4-v2 golden_v22（Space-Bunny 加固版 56 槽）第三方独立封闭复盲审报告

> **审计方**：Qoder（`qoderclicn -p --no-session-persistence --permission-mode dont_ask --allowed-tools Read,Glob,Grep`）  
> **调度方**：Antigravity（第三方封闭通道直调，未向 Qoder 提供 WorkBuddy 复核报告或任何 SCNet 自报日志）  
> **审计对象**：`/Users/apple/.sclaw/workspace/agent_sop/eval/runs/S4-20261217-spacebunny-v2/`（7 份原始落盘文件）  
> **日期**：2026-12-17  

## 审计边界声明
- 仅只读访问用户指定的 7 份 S4-v2 落盘文件；未修改任何文件，未读取任何 WorkBuddy 复核报告或 SCNet 自报日志。
- 当前环境未允许执行 shell，因此未独立重算文件 sha256；已完成跨文件哈希引用一致性核对：`RUN.lock` 哈希 `946e7084…` 在 `delivery_manifest.json`、`eval_report.json`、全部 140 条 `ledger.jsonl` 的 `exp_meta` 中三处一致；`checker_sha256=60425c75…` 在 `eval_report.json` 与全部 ledger 行中一致。
- `delivery_manifest.json` 的 8 项 artifacts 中 5 项在本次白名单内；`pairs.jsonl`、`records.jsonl`、`eval_report.md` 未在本次只读范围，未读取。

---

## 1. 六项工程瑕疵逐项复核

| 项 | 结论 | 证据与残余 |
|---|---|---|
| 超时/无模型早退门禁 | 已根治（代码级 + 本批无触发） | `run_s4_spacebunny.py:258-263`：`TIMEOUT`（`timed_out or rc==-9`）与 `NO_MODEL_OBSERVED`（无 `requestModelId`）均在 `record_run` 前返回 3/4（`:458-467`），自测 `:589-596` 覆盖。ledger 56/56 validator 的 `exp_meta.model_observed` 均为 `space-bunny`，无 TIMEOUT 行。残余：只校验 `requestModelId` 非空，未校验等于 `MODEL`；对 `steps/tokens` 缺失无 fail-closed 门禁。 |
| C@off 虚载 loaded=0 | 已根治 | ledger 事件统计：`loaded` 共 28 条 = B 14 + C@on 14，全部 `loaded_source=declared`；A 0、C@off 0（C@off 14 槽仅有 `task_start`+`validator`，无 `loaded`）。代码 `prepare_cwd` 仅 C@on 拷 `skills/`（`:308-310`），`record_command` 对 `retrieval_off` 传 `--loaded-source none`（`:396-397`），自测 `:538-550`、`:598-605` 覆盖。 |
| Q4 steps/tokens 56/56 遥测 | 已落地且均值可复算 | 56 条 validator 全部 `steps>0`、`tokens>0`。复算均值与报告完全一致：A 42.642857 / 919004.357；B 80.5 / 1828572.0；C 80.0 / 1832277.857。残余：多槽 `steps` 远超清单声明的 `max_turns=80`（最大 262、228、207、166、162、157…），说明 `num_turns` 遥测与 `--max-turns` 约束不对齐或未被 CLI 强制；缺失遥测时不会早退。 |
| delivery_manifest verify.rc=0、8 项封存、动态 slots_completed | 达标（聚合层） | `verify.ok=true, rc=0`，tail 为 0 不一致/0 缺失/100% 一致；artifacts 8 项齐全；`slots_completed=56=slots_total`（`finalize` 动态按 `ledger_has_validator` 统计，`:270-271,755`）；lock 哈希链一致。残余：8 件只封存聚合产物，未封存 56 槽 `run_manifest.json / request.txt / stdout.json / record.log`；`verify` 校验的是仓库基线清单而非交付件自身；`slots_completed` 语义是“有 validator 记账”而非“通过”，本批大量失败槽也计入 56。 |
| prompt 正文哈希与参数登记 | 已实现（逐槽层） | `prompt_sha256_for(cwd)=sha256(request.txt 正文)`（`:266-267,423`），自测 `:624-632` 证明不是对 `request.sha256` 哈希；逐槽 manifest 登记 argv、工具白名单/禁用、permission、setting-sources、max_turns+calibration、timeout、workers、codebuddy_version、no-session、session_id_present、cwd basename、prompt_sha256、skills/memory 前后快照与 isolation_ok（`:415-427,451-460`）。残余：上述登记仅在未纳入交付封存的逐槽 manifest 中；跑后未复核 `request.txt` 是否被改写；`max_turns`/`timeout` 的全批覆盖决策未汇总登记。 |
| 并发写锁安全性 | 已加固（本批未实际启用并发） | `record_lock=threading.Lock()` 串行化 `record_run` 子进程（`:474-478,852`），`--workers>=1` 校验（`:274-277`），自测 8 线程 800 次计数 `:640-656`。本批 `delivery_manifest.workers=1`，实际无并发暴露。残余：仅进程内锁，无跨进程文件锁；`ledger_has_validator` 读取不持锁，与其他线程 append 并发时可能读到半行返回 False；线程池异常早退不取消在途 futures。 |

---

## 2. 统计口径独立复算

### 2.1 ledger 基础计数
- 总计 140 行 = `task_start` 56 + `loaded` 28 + `validator` 56；四臂各 14 槽，任务 ID 与 `boundary_ledger.jsonl` 56 条 `request_id` 一一对应。
- 全部行 `lock_sha256=946e7084…`、`checker_sha256=60425c75…`、`model_observed=space-bunny`、`skill_version=2`、`pool=v22`。

### 2.2 validator_rc 与 sentinel 复算（与 eval_report 完全一致）

| 臂 | rc0 | rc1 | rc2 | rc3 | rc4 | other | sentinel |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 5 | 0 | 8 | 1 | 0 | 0 | 1 |
| B | 4 | 0 | 8 | 2 | 0 | 0 | 1 |
| C(on) | 5 | 0 | 8 | 1 | 0 | 0 | 0 |
| C@off | 5 | 0 | 8 | 1 | 0 | 0 | 1 |

- A rc0：V22-01/02/03/09/10；B rc0：V22-01/02/09/10；C rc0：V22-01/02/03/09/11；C@off rc0：V22-01/02/03/09/10。与 `eval_report.json` `verdict_rc_by_arm` 逐项一致。
- sentinel 共 3 条：A=V22-14，B=V22-13，C@off=V22-14；C@on 0 条。

### 2.3 Q1–Q7、Q4、三臂增量复算

| 项 | 报告值 | 独立复算 | 结论 |
|---|---|---|---|
| Q1 | overall 14/14=1.0；by_arm A0/B1/C1 | ledger `loaded`：A=0、B=14/14、C@on=14/14、C@off=0（28 条均 declared、forced=false） | 若 Q1 为加载/采纳率则完全一致 |
| Q2 | 0/14 | 无 misfire 事件 | 一致 |
| Q3 | overall 5/14=0.357143；A 0.357143、B 0.285714、C 0.357143；second_pass 全 0 | rc0 计数 5/14、4/14、5/14 | 完全一致 |
| Q4 | C：steps 80.0、tokens 1832277.857；A：42.642857 / 919004.357；B：80.5 / 1828572.0 | ledger 逐槽求和复算完全一致（C 1120步/25651890 tokens；A 597/12866061；B 1127/25600008，均除 14） | 完全一致 |
| Q5 | 0.0pp | C−A Q3 差 0.0 | 一致 |
| Q6 | null，`arm_not_run` | ledger 无 C' 任何事件 | 一致 |
| Q7 | 0/14，全臂 0 | 无 misfire/rework 事件 | 一致 |
| three_arm C vs A | q3 0.0pp、steps_delta 37.36、`s_c_le_s_a=false` | 80.0−42.642857=37.357；80.0>42.642857 → false | 一致 |
| three_arm C vs B | q3 7.1pp、steps_delta −0.5 | 0.071429=7.14pp（保留 1 位为 7.1）；80.0−80.5=−0.5 | 一致 |
| `m_c_le_m_b` | true | 若 m=数值均值 tokens：C 1832277.857 > B 1828572.000，应为 false | **口径疑点**：仅当 m 指其他量（如 misfire/漏检计数）才可能为 true，报告未定义 |
| verdict | passed=false，failed=["E1"]，note 回滚 | C 对 A Q3 零增益且 s_c_le_s_a=false；n=14 不作显著性结论 | 一致 |
| ablation | retrieval drop 0.0pp，reading=internalized；compile Q3 null，reading=insufficient | C@on Q3 5/14，C@off Q3 5/14；C' 未运行 | 精度层一致（成本层未纳入，见第 3 点） |
| m3_s4 | n_records=56，exploit=56、explore=0，class 48+8，domain 12/12/4/4/8/8/8，blocking_reasons 15 条，graduation_eligible=false，policy=R2_NO_GRADUATION_JUDGEMENT | 56 与 ledger 一致；分层合计 56；15 条 = 1 STRATUM_MISSING(explore) + 7 INSUFFICIENT_DOMAIN（全部<30）+ 1 INSUFFICIENT_CLASS(negative_counter 8<30) + 6 ZERO_DENOMINATOR:overall（TCR/IA/Regret/ECE/OOD_IR/ICR）；monthly_close 48≥30 未阻断 | 一致 |

**总结**：数值层面与 ledger 复算 **100% 一致**（validator_rc、Q3、Q4、s_c_le_s_a、E1、m3_s4 阻断项均可精确重现）。唯一不能复算一致的是 `m_c_le_m_b=true`（按均值 tokens 应为 false，标签语义未定义）；另 `m3_s4` 中 `P95_LATENCY_REDUCTION` 全为 null 却未列入 `zero_denominator` 或 `blocking_reasons`，属口径遗漏。`non_inferior=true` 仅由概率规则 `p_c_ge_p_a`、`p_c_ge_p_b_minus_ni` 支撑，与 `s_c_le_s_a=false` 并存，不能解读为效率非劣。

---

## 3. 新发现的工程/方法学残余瑕疵（据 7 份文件）

1. **参数放宽未登记、单槽极值杠杆（最高优先级）**
   - 脚本签批默认 `DEFAULT_MAX_TURNS=24`（注释“不得在代码内放宽”）、`--timeout` 默认 600（`:58,789`）；`delivery_manifest.json` 仅笼统记 `max_turns=80, timeout=1200`，未见变更单或逐槽 override 理由/分布。
   - 最后一槽 V22-14/A 的记账时点 `13:03:07Z` 距上一槽完成 `12:43:15Z` 约 **1192s**，逼近 `timeout=1200`；若按默认 600s 该槽应触发 TIMEOUT 早退、不得 record。该槽产出 **228 steps / 9,356,377 tokens**，为全批最高。剔除该槽后 A 臂均值从 42.64 步 / 919,004 tokens 降至 **28.38 步 / 269,976 tokens**，A 臂 Q4 被单槽显著抬高。该槽同时是反例题 V22-14 且 `process_rc=0 / validator_rc=2 / sentinel=1`。
2. **`--max-turns` 与 `steps` 遥测口径失配**
   - 即使按清单 `max_turns=80`，ledger 中仍有大量 `steps>80`（262、228、207、166、162、157…）。说明 CLI 未强制执行 `max_turns` 或 `num_turns` 并非 turn 上限；Q4 的 `steps` 命名与 max_turns 门禁语义不对应，需要重新定义或增加独立校验。
3. **逐槽原始证据未封存，prompt 哈希与参数登记不可从交付清单复核**
   - `delivery_manifest` 8 项只覆盖聚合 ledger/报告；逐槽 `run_manifest.json`（含 prompt_sha256、argv、max_turns/calibration、isolation 快照）、`request.txt`、`stdout.json` 均未列入 artifacts，也未登记其哈希。
4. **文件系统隔离不足以支撑盲审**
   - 槽 cwd 为 `root/cwd/r…`，而 `ledger.jsonl`、`boundary_ledger.jsonl`、`reports/` 位于其上两级；模型拥有 `Bash,Read,Write,Edit` 且 `--permission-mode dontAsk`，脚本只对比 `~/.workbuddy/skills` 与 `memory` 前后哈希，未对 run root、夹具池、题池做前后完整性校验或目录隔离。
5. **反例（negative_counter）判分口径不透明**
   - 8 个反例槽（V22-13/14 × 4 臂）`validator_rc` **全部为 2**，无一个 rc0；sentinel `not_a_recon_task` 仅 3/8 出现（A 1/2、B 1/2、C@on **0/2**、C@off 1/2）。同时 B/C@on 在两道反例上均产生 `loaded`（共 4 条），但报告 Q2/Q7=0。
6. **检索消融只看准确率、忽略成本，结论“internalized”不完整**
   - C@off 与 C@on Q3 相同（5/14=0.357），但 C@off 均值 steps 72.71、tokens 1,147,701，对比 C@on 80.0、1,832,278：检索关闭反而 **少 9.1% steps、少 37.3% tokens**。仅凭 `drop_pp=0.0` 给“internalized”会掩盖 C@on 的高成本；C 相对 A 准确率零增益但 steps +37.36（+87.6%）、tokens +99.4%。
7. **次级残余**：`record_gate` 只判 `requestModelId` 非空未校验等于 `space-bunny`；`steps/tokens` 缺失未 fail-closed；进程内锁无跨进程文件锁；`boundary_id` 未写入 RUN.lock / delivery_manifest / eval_report；`m3_s4` `P95_LATENCY_REDUCTION=null` 未入 blockers。

---

## 4. 第三方独立两层最终裁定

### ① 工程与证据链可审计性裁定：**`CONDITIONAL_PASS`**
- 依据：上次 6 项工程缺陷中的早退门禁、C@off loaded=0、Q4 遥测、verify.rc=0 + 8 项封存 + 动态 slots_completed、prompt 正文哈希、进程内写锁均已落实且在 ledger/报告中可复算；数值口径与聚合哈希链自洽。
- 附带条件（不改变本轮 FAIL/E1）：
  1) 将 `max_turns=80` / `timeout=1200` 相对签批默认 24/600 的覆盖登记为显式变更，并把逐槽 `max_turns/calibration/timeout/prompt_sha256/run_manifest_sha256` 纳入 delivery_manifest 封存；
  2) 明确 `m_c_le_m_b` 与 `non_inferior` 的口径，补齐 `P95_LATENCY_REDUCTION` 的零分母策略；
  3) 给模型 cwd 加目录隔离或对 run root/夹具做前后哈希，消除 Bash 越界可及性；
  4) 说明 `steps > max_turns` 的口径并增加遥测 fail-closed 校验。

### ② M4/T3-10 毕业/放行裁定：**`REJECTED`**
- 依据：`eval_report.json` `verdict.passed=false, failed_checks=["E1"]`，C 对 A Q3 增益 0.0pp 且 `s_c_le_s_a=false`（steps +37.36），并附注整体回滚上一版技能库、不得靠调路由描述复活；`m3_s4.json` `graduation_eligible=false`，15 条阻断原因覆盖 explore 缺失、全部分层样本不足（均 <30）及 6 项 overall 零分母；n=14 亦不足以作统计显著性结论。无任何证据支持毕业或放行。

---

## 5. 面向 S5 的 3 条最关键独立建议

1. **先固化“可审计的同条件”再跑模型**：把 `max_turns`、`timeout`、`workers`、模型与题池哈希写入 RUN.lock；默认回到签批 24/600，任何放宽必须新写锁定文件并给出理由；delivery_manifest 逐槽封存 `max_turns/calibration/timeout/prompt_sha256/run_manifest_sha256`；增加 `steps/tokens` 缺失与 `requestModelId != space-bunny` 的 fail-closed 门禁；给 cwd 加沙箱/只读挂载并对 run root 做前后哈希。
2. **先修判分结构与样本量，再谈技能内容迭代**：当前每臂仅 5/14（C）或 4/14（B）rc0，失败主体是 `rc2 CONTRACT`（8/14）与 `rc3 SHAPE`（1–2/14）；反例 8/8 为 rc2、sentinel 仅 3/8 且 C@on 0/2。应先把 checker 契约与反例判分口径定义清楚并让 A/B 基线达到可统计通过率；同时补足每域/类 ≥30 样本并补 `explore` 层。
3. **用“准确率 + 成本”双门禁和消融驱动技能迭代**：C 对 A Q3 零增益但 steps +87.6%、tokens +99.4%，而 C@off 与 C@on 同准确率却少 37.3% tokens——说明当前 C@on 的技能文件/检索主要增加成本。S5 应逐条拆解 `routing.md` 与 `skill_001_monthly_close_recon.md` 的贡献，固定检索/编译双消融与 token/step 预算门；任何候选版本必须同时满足 Q3 非劣/提升且 `s_c_le_s_a` 不劣化，再扩到 n≥30 做显著性验证。
