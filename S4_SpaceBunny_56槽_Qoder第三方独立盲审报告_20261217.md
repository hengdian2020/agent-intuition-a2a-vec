# S4 golden_v22（Space-Bunny 56 槽）第三方独立封闭盲审报告

> **审计方**：Qoder（`qoderclicn -p --no-session-persistence --permission-mode dont_ask --allowed-tools Read,Glob,Grep`）  
> **调度方**：Antigravity（第三方封闭通道直调，未向 Qoder 提供 WorkBuddy 复核报告或任何 SCNet 自报日志）  
> **日期**：2026-12-17  

**审查边界声明**：仅直接读取指定的 7 份原始文件；未读取 WorkBuddy 复核报告、SCNet 自报日志、pairs/records/run_manifest 等清单外文件；未修改任何文件。执行环境未开放 shell，SHA-256 未做二进制重算，仅做跨文件声明值一致性核对；凡未在 7 份文件内可见的口径均标注"不可独立核验"。

---

## 1. 原始产物完整性与一致性

- **规模**：14 case × 4 臂（A / B / C@retrieval_on / C@retrieval_off，与脚本 `ARMS` 定义一致）= 56 槽；`delivery_manifest.json` 记 `slots_completed=56 / slots_total=56`，无缺槽。抽查全部 56 个 case×臂组合在 ledger 中恰好各出现一次 validator，无重复、无第二遍。
- **ledger.jsonl**：共 155 行 = 1 行 schema/events 头 + **154 条事件**（56 `task_start` + 42 `loaded` + 56 `validator`；`used/rework/misfire/retire` 均为 0 条）。154 条事件的 `exp_meta` 全部满足：round/case/arm/condition 四元组完整、`lock_sha256=946e7084…adf7`、`checker_sha256=60425c75…fa24`、`runner_sha256=8d68d28e…6232` 完全一致，与 `eval_report.json` 的 `lock_sha256`、`checker_groups`（rows=154, cases=14, checker_sha 同值）完全对齐。
- **各臂分布（validator 事件）**：A=14（task_start 28 行含 exp_meta，无 loaded）；B=14（42 行）；C@on=14、C@off=14（合计 84 行）。结构字段齐全（ts/event/skill_id/task_id/task_class/forced/steps/tokens/validator_rc/detail/exp_meta）。
- **boundary_ledger.jsonl**：56 数据行 + 1 尾部空行；字段恰为 `request_id / boundary_id / boundary_version / boundary_manifest_sha256 / source_sha256 / captured_at`；`boundary_id` 统一为 `S4-golden_v22-spacebunny-20261216`、version=v1、`captured_at` 全部为 `2026-12-17T06:43:00Z`；`request_id` 与 ledger 的 `task_id` 抽样/逐项对应一致，无重复。注意其为 finalize 时批量生成（56 行同一秒），属"收口时点冻结"，非逐槽实时边界封存。
- **RUN.lock 锁定字段**：`model: space-bunny`、`solver_channel: codebuddy v2.188.1`、`round_id: R-20261216-S4-spacebunny`、`golden_v22_sha256: 6da738d3…e222`，与 `delivery_manifest.json` 的 `round` / `solver_model_id="space-bunny"` / `solver_channel="codebuddy v2.188.1"` 一致。
- **完整性缺陷（本次独立发现）**：
  1. `delivery_manifest.verify.rc = 1`，tail 明示 `ledger.jsonl`、`nohup.log` 复算 ✘ 且"=== 复算结论：存在差异 ==="，该失败状态被原样封存且无说明；
  2. `artifacts` 仅封存 5 个文件（boundary_ledger/pairs/records/ledger/m3_s4），**未封存 `eval_report.json`（裁定载体）、RUN.lock、逐槽 run_manifest**；
  3. finalize 中 `slots_completed: 56` 为字面量硬编码，非从 ledger/records 派生。

## 2. 实验统计口径复核

- **verdict_rc_by_arm 与 ledger 逐槽重算 100% 吻合**：
  - A：rc0=5 / rc2=8 / rc3=1（V22-01,02,03,09,10 通过；V22-11 SHAPE；其余 CONTRACT）
  - B：rc0=4 / rc2=8 / rc3=2（V22-01,11 SHAPE）
  - C@on：rc0=6 / rc2=8 / rc3=0
  - C@off：rc0=4 / rc2=8 / rc3=2（V22-03,11 SHAPE）
- **Q3**：C=6/14=0.428571、A=5/14=0.357143、B=4/14=0.285714、C@off=4/14=0.285714，与 ledger rc0 计数精确一致。**Q5**：14.3pp = C@on 42.86% − C@off 28.57%，对应 2 个槽位翻转，算术正确。**Q6**：null + `arm_not_run`，与 C'（compile 臂）未运行一致。**Q2=0、Q7=0**：与 ledger 无 misfire/rework/used 事件一致，但属"无遥测即 0"，非独立观测证零。
- **Q4**：value 为 `{steps:null, tokens:null}` 符合 ledger 实际（全部 validator 行 `steps:0, tokens:0` 且 detail 标注 `steps_tokens=unknown`）；但 num/den=14/14 会被误读为 14 对有效测量，且 0 哨兵与 unknown 混用有误读风险。
- **Q1**：14/14=1.0，by_arm A=0/B=1/C=1，与 ledger 的 declared loaded 计数（A 0、B 14、C 14）一致；但 overall 实为 C 臂单独口径而非三臂合并，且 `loaded_source` 全为 `declared`（非行为观测）。更关键的是 **C@off 在 ledger 中同样有 14 条 loaded**，与"检索关闭臂无 skills/ 落盘"矛盾（见第 3 节）。
- **three_arm.deltas 自洽性问题**：C vs A（+7.1pp）、C vs B（+14.3pp）均标 `non_inferior: true`，五条 rules 中 `s_c_le_s_a` 为 `null`（Q4 不可得）却仍判非劣——把不可评估规则视同通过，口径不严谨。
- **verdict=FAIL/E1 复核**：`passed:false, failed_checks:["E1"], data_insufficient:[], e1_unassessable:false`，note 明示整体回滚。报告内**未输出 E1 判定表达式与失败明细**；三个可算规则均为 true（唯一 null 是 steps 规则），E1 却失败且 `e1_unassessable=false`，因此 E1 的精确真值**无法从这 7 份文件独立重算**（判据未落盘或依赖未披露字段）。但方向上，C−A 仅 1 例（7.1pp）、n=14、Q4 缺失、数据不支持任何显著性或毕业主张，**FAIL/回滚的保守结论与原始数据不冲突，未见可翻案证据**。
- **m3_s4.json 自洽性：完全自洽**。`graduation_eligible=false` 的 15 条 blocking_reasons 逐条对得上数据：explore 层 n=0（STRATUM_MISSING）；7 个 domain 全 <30（12/12/4/4/8/8/8，合计 56）；negative_counter 类 8<30（monthly_close 48 不拦）；overall 六个指标零分母（TCR/IA/Regret/ECE/OOD_IR/ICR）与 `zero_denominator.overall` 逐一对应；IHR=1.0 有分母故不拦；policy=`R2_NO_GRADUATION_JUDGEMENT`、`acceptance_thresholds_applied=false`、explore_guard 污染 0、synthetic_records 空、pair_sha_missing=0、n_records=56。小瑕疵：`P95_LATENCY_REDUCTION:null` 未出现在 zero_denominator 或 blockers 中，枚举不完备（不影响结论）。

## 3. 工程与方法学瑕疵清单

1. **超时仍记账 PASS（最严重，脚本+证据双证实）**：`run_slot` 捕获 `TimeoutExpired` 置 `rc=-9, timed_out=True` 后**不早退**，仍解析 stdout 并调用 `record_command`（脚本 L369-406）。证据：V22-02 C@on 于 13:55:04Z 记账，V22-02 C@off 的 task_start 与 validator 同为 **14:05:06Z**（间隔 602s≈默认 timeout 600s），`model_observed=null`、"未观测"，但最终 `validator_rc=0, verdict=PASS`。该槽计入 C@off 的 4/14，直接影响 14.3pp 消融结论（单槽翻转即 ±7.1pp）。ledger 无 timeout 字段，超时不可检索。
2. **检索关闭臂（C@off）存在 14 条虚载 loaded 事件**：脚本 `prepare_cwd` 仅在 `arm=="C" && retrieval_on` 时复制 skills/（自测也断言 C@off 无 skills/），但 `record_command` 对 C@off 仍传 `--arm C`，ledger 中 C@off 14 槽全部产生与 C@on 同形的 `loaded`（`loaded_source=declared`）。会话中 42 条 loaded 全为 declared，**used 事件为 0**；Q1 无法区分"声明注入"与"模型实际采用"，且消融臂 ledger 语义被污染。
3. **Q4 steps/tokens 结构性缺失（代码根因）**：`parse_result` 提取了 `usage`，但 `record_command` 根本没有 `--steps/--tokens` 参数，usage 从未传入 ledger；ledger 写 `steps:0,tokens:0` 而 detail 写 unknown；派生层输出 null。后果：steps 非劣规则恒为 null，效率维度永久不可评。
4. **max_turns/timeout 未封存、可变不可审计**：脚本默认 24、timeout 600，但暴露 `--max-turns` CLI 覆盖（自测甚至验证 40 可覆盖），`calibration` 标记仅写入未封存的 run_manifest；RUN.lock、ledger `exp_meta`、delivery_manifest 均无实际 max_turns/timeout 字段。因此"24→40→60"的变更**无法从封存证据证实或证伪**——这本身即不可审计缺口。
5. **model_observed 缺失与弱身份**：3/154 行（唯一 1/56 槽 = V22-02 C@off）`model_observed=null`（"未观测"）却已计 PASS；其余 151 行虽有 `model_observed="space-bunny"`，但仅为 CLI JSON 自报别名，无 model_version/权重指纹，RUN.lock 自身也警告"静默换权重不可检出"；18.3 小时批次（首事件 12-16 12:23:58Z，末事件 12-17 06:42:59Z）存在 4h29m 级空档（V22-13 B 01:22:42Z → C@on 05:52:08Z），中途漂移无逐槽 `--version` 留痕。
6. **封存完整性缺口**：`delivery_manifest` `verify.rc=1` 且两文件 ✘ 仍封存；`eval_report` / `RUN.lock` / `run_manifest` 未纳入 artifacts；`slots_completed` 硬编码。
7. **配置 live-read 无逐槽复核**：B/C 注入每次实时读取 `AGENT_SOP/skills` 与 `routing.md`，未对照 `RUN.lock` 的 `routing_sha256` 等做逐槽校验；`prompt_sha256` 实为对 `request.sha256` 文件的哈希而非 prompt 正文；跨 18h 批次存在中途改文件导致臂间 prompt 不一致而不可见的风险。
8. **报告 schema/标注瑕疵**：`arms.A` `condition:null` 与 `conditions:["retrieval_on"]` 矛盾；`arms.C` 列两个 condition 却 `n_cases=14`（仅 on）；C' 未跑却写 `n_cases=14`；Q3 `by_arm` 缺 C@off；"overall" 实为 C 臂；E1 失败但规则明细无 false；P95 null 未入 blockers。
9. **时间语义失真**：`record_run` 在 codebuddy 结束后调用，`task_start` 与 `validator` 同秒写入（多组抽查皆如此），ledger 无法度量单槽耗时/P95（与 P95 null 呼应），也无法直接识别超时。
10. **隔离残余风险**：`--tools Bash,Read,Write,Edit` 含 Bash（仅 WebFetch/WebSearch 被 disallow；网络阻断靠 PYTHONPATH 注入 sitecustomize，属 Python 级）；快照审计只覆盖 `~/.workbuddy/skills` 与 `memory`，不含项目目录/其他 case 目录；`--permission-mode dontAsk` 下 Bash 实际是否可执行无法从文件核实。

## 4. 跨批不可比性与红线核查

- RUN.lock note 明确：模型由 SCNet-Max 变更为 space-bunny（CLI codebuddy v2.188.1），**与 T3-7/dev 40 格（SCNet-Max）跨批不可比**，只允许 S4 内部四臂同模型对照；交付须注明 solver_model_id/channel。
- 在这 7 份文件内**未发现混批迹象**：`eval_report` `rounds` 仅单轮 `R-20261216-S4-spacebunny`；`m3_s4` `n_records=56` 全属本轮；`delivery_manifest` 仅本轮且已正确注明 `solver_model_id=space-bunny` / `solver_channel=codebuddy v2.188.1`。
- 缺口：`eval_report.json` 自身不带 `solver_model_id/channel` 字段（仅靠 `lock_sha256` 间接绑定）；RUN.lock 声称 `golden_v22` 题池哈希逐字未变，但旧锁归档与题池文件不在本次允许读取范围，未复核。红线遵守提醒：本轮任何 40/60 轮或跨模型汇总对比、以及 n=14 的显著性表述，均不成立。

## 5. 第三方独立最终裁定

- **① 工程与证据链可审计性裁定：`CONDITIONAL_PASS`（条件性通过）**。可计数性与核心算术全部对得上：56/56 槽、154 事件、checker rows=154、四臂 validator_rc 分布与 Q3/Q5 逐项复算 100% 一致，FAIL/不毕业方向被原始数据支持。但附带硬条件：存在 `verify.rc=1` 未清、eval_report/RUN.lock 未封存、超时槽计入 PASS 且 model 未观测、C@off 虚载 loaded、Q4 结构性缺失、max_turns/timeout 与实际 prompt 哈希未封存、E1 判据未落盘、SHA 未在本次沙箱重算等缺陷——**该层通过仅限"本轮记录可审计并支持无效结论"，不构成"可复现/可毕业"背书**。
- **② M4/T3-10 毕业/放行裁定：`REJECTED`（不予毕业/放行）**。`eval_report verdict.passed=false（E1 失败）` 与 `m3_s4 graduation_eligible=false`（15 条 blocking_reasons 全部成立）+ note 的"整体回滚、不得靠调路由描述复活"三者互相印证；样本量（14 槽/臂、各域与负例类均 <30、explore 层缺失）在任何口径下都不满足毕业门槛。此裁定与自报结论一致。
- **综合裁定：`CONDITIONAL_PASS`（仅限证据链窄口径） / `REJECTED`（毕业放行）**；不给出无条件 PASS。

## 6. 面向下一阶段的三条最关键独立改进建议

1. **封死执行条件与完整性，先让"条件冻结"可验证**：将实际 `max_turns`、`timeout`、CLI `--version` 输出、skills/routing/prompt 正文哈希、模型 immutable 指纹（`requestModelId` + 版本/权重哈希）逐槽写入 ledger `exp_meta` 与 RUN.lock；移除或强审计 `--max-turns` 覆盖（偏离签批值即判该轮无效）；finalize 中 `verify.rc!=0` 必须阻断交付，并把 `eval_report.json`、`RUN.lock`、`run_manifest`、verify 全量输出纳入 delivery artifacts 与独立 SHA 复算。
2. **修掉三处计量与记录根因，再做任何统计主张**：`run_slot` 超时/异常必须早退并记 `TIMEOUT` 失败槽（严禁进入 `record_run` 判 PASS）；C@off 禁止产生 `loaded` 事件，`loaded`/`used` 改为基于实际文件存在/读取证据而非 `declared`；把 `parsed.usage` 的 steps/tokens 真正传入 `record_run`（未知写 null 而非 0）；`non_inferior` 须全部规则可评估才可判 true，`eval_report` 必须落盘 E1 判据与失败明细、统一 arm 命名/conditions/n_cases 与整体口径，并对 `model_observed=null` 的槽单列复跑（V22-02 C@off 应重跑而非沿用）。
3. **按毕业门槛反向设计下一轮实验规模与封版流程**：当前 14 题/56 槽在任何分层都达不到 `min_samples=30`，需预注册扩容（每 domain/class ≥30、补齐 explore 层、真正运行 C' compile 臂、负例类补足），在单一不可中断会话内完成并逐槽记录墙钟/超时/尝试次数（`attempt_id` 而非覆盖），收口后先刷新并验证 SHA 基线再封版；在此之前只报告"本轮失败并回滚"，不对 Space-Bunny 或技能库作任何效果性/可复现性宣传。
