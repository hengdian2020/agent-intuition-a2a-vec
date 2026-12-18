# S6-A 第三方独立封闭盲审报告

**审计边界**：只读核查 RUN.lock、delivery_manifest、reports/s6_eval_report.json、reports/m3_s6.json、ledger.jsonl、eval_records、S6A-01/A 与 S6A-02/S6O-01/S6O-06/S6O-10 原始产物及关键代码；**未读取任何名为 \*WorkBuddy\*、\*复核报告\* 或自报总结的 markdown 文件**。用户所称顶层 `s6_eval_report.json` 不存在，实读清单登记的 `reports/s6_eval_report.json`。

## 1. 锁、完整性与 C@off 独立核查

- **哈希链自洽**：RUN.lock 声明 `golden_s6=fed478fe…` 与 pool 哈希、delivery_manifest 的 before/after 一致；200 个 slot manifest 齐全，`slots_completed=200/200`；ledger 共 520 条事件，全部 `lock_sha256=8e7804b5…` 与 delivery 中 RUN.lock 工件哈希一致；`integrity_ok=true`、`delivery_verify_rc=0`、`rate_limit_429_count=2`、`effective_workers=3`。
- **ledger 独立计数**：`task_start=200`、`validator=200`、`loaded=120`；`condition=retrieval_off` 的 `loaded=0`；validator_rc 为 **rc0=175、rc1=25、rc2=0**。但 `loaded` 由 `_append_ledger`（run_s6_crossdomain.py:266-282）按臂标签自动写为 `loaded_source="declared"`，不检查实际读取证据；C' 亦被记 `skill_001_s5`，而其 cwd 仅有 placeholder。C@off 的 0 loaded 是代码抑制写入的结果，不足以证明运行时零加载。
- **四重扫描空转**：manifest 报 constant/always_true/synthetic/skipped/failed 全 0，但 `scan_records`（125-137 行）只查少量全局字段；`always_true` 要求四条 OOD 字段全真，而 150/200 行为 None，结构上不可能触发；`synthetic` 依赖 source 硬编码 `false`；skipped/failed 从未写入记录。该绿色状态不构成方法学保证。

## 2. config_audit 盲留出防泄露

S6A-01/A 的 cwd 仅有 `input/config.json`（`service.enabled=true`）、`input/app.log`（`INFO start`）、`request.txt`、`request.sha256`、模型输出与 recon 报告，**无 meta/golden 文件**。`request.txt` 只含任务说明、case_id、allowed_rule_ids、rule_definitions 与输出 schema，**不含** `expected_compliant`/`expected_violations`；prompt_sha256 与 delivery 记录一致。`skill_003_config_audit.md` 仅有 6 条通用审计原则，无 S6A 题号或答案。**抽样未见题面/答案直接泄露**；但“zero_exposure_verified”仅为锁声明，10 题（5 合规/5 违规）盲留出规模小，且下述计分反转使盲留出成绩本身失效。

## 3. 四域×五臂、TCR、观察项与锚点

| 域 | A | B | C | C@retrieval_off | C' | TCR(C vs B) |
|---|---:|---:|---:|---:|---:|---:|
| monthly_close_recon | 779,865 | 638,990 | 775,895 | 1,234,844 | 840,550 | **-21.43%** |
| code_repair | 1,419,775 | 3,934,932 | 1,902,491 | 4,096,181 | 5,741,142 | **+51.65%** |
| config_audit | 1,250,267 | 1,270,553 | 1,562,270 | 2,437,027 | 815,656 | **-22.96%** |
| cross_domain_ood | 841,634 | 884,073 | 1,485,186 | 3,483,429 | 968,774 | **-67.99%** |
| **合计** | **4,291,541** | **6,728,548** | **5,725,842** | **11,251,481** | **8,366,122** | **+14.90%** |

- 整体 TCR +14.90% 完全由 code_repair 单域拉动；**3/4 域 token 负迁移**，不构成跨领域成本泛化证据。
- 观察项 C vs A：C 多耗 **+1,434,301 tokens（+33.4%）**，方向对 C 不利，且无 TOST 置信区间支持非劣。
- Q5（C vs C@off）、Q6（C vs C'）在报告层均为 `null`，`finalize` 硬编码；原始臂合计显示 C@off 比 C 高约 **96.5%**、C' 比 C 高约 **46.1%**，但消融分析未落报告。
- 锚点 monthly：50 槽表观正确、accuracy 负迁移 0.0pp；但 `negative_migration_monthly_pp` 在 finalize 中硬编码为 `0.0`，非计算值，且 C 成本比 B 高 21.43%。

## 4. M3 七指标与仪器真实性

`n_records=200`，七项为：**IHR=0.600、TCR=0.1490、IA=0.750、Regret=0.000、ECE=0.42425、OOD_IR=0.400、ICR=0.200**；辅助 P95_LATENCY_REDUCTION=0.3228。`graduation_eligible=true`、`blocking_reasons=[]`、`policy=R2_NO_GRADUATION_JUDGEMENT`、`acceptance_thresholds_applied=false`。

- **伪样本量**：200 行实为 **40 个唯一 case × 5 臂复制**。`source_pairs`（run_s6_crossdomain.py:334-390）把同 case 的 C/B tokens、latency、s1_conf 复制给 5 臂；每域仅 10 个独立 case，却以 50 行通过 `min_samples_per_domain=30`。
- **s1_conf 不真实**：`dynamic_conf`（90-99 行）仅对任务短标签做 SimHash 距离并叠加索引衰减，与模型输出、臂、执行无关；ECE 建立在伪置信度与错误标签上，0.42425 亦无校准意义。
- **计分反转**：`golden_s6` 的 `expect` 被当成 check_config 期望退出码；正确匹配 meta 的 rc0 被 `expect=rc1` 判错，S6A 偶数 config 题与 S6O 正控共 **50 槽被反判**；S6O-06..10 夹具为 `domain=known`、`INFO ok`（按 R1 应 compliant=true），meta 却设 `false/R1`，模型答 true 得 rc1 反被判对。IA/Regret/ECE 等全部失效。
- **Regret 恒零**：`s1_correct` 与 `s2_correct` 同取一个 `ok` 变量，P(S1错且S2对)在结构上恒为 0。
- **OOD/ICR 非运行时混淆矩阵**：`confusion()`（102-116 行）及 `source_pairs` 只比较 `"true OOD 1"` 等短标签 SimHash 距离，`actual_contradiction` 对 S6O-01..05 硬编码 True，S6O-06..10 为 None；OOD_IR=0.4、ICR=0.2 只是标签距离计数，且 `finalize` 未调用真实运行检测。
- **IHR/IA/packet 伪元数据**：IHR=0.6 恰好等于 3/5 臂标记 bypass；IA 只在 exploit 行计算；`explore_guard.contaminated_records=0` 来自对所有 explore 行硬填 `skill_001_s5/ACTIVE/state_eff=2`，并非真实来源。
- **pairs 退化**：`question` 仅为 `config 6`、`true OOD 1` 等短标签；config/OOD 的 `reference_answer` 因误读 `meta.get("expected")` 全为 `"{}"`，`pair_sha256` 却填满导致 `pair_sha_missing=0` 表面通过。

## 5. 主要缺陷清单（P0/P1）

**P0**
1. 修复计分契约：分离 golden 合规标签与 checker 退出码；统一 S6O-06..10 夹具/meta；重算全部正确率、IA、ECE、Regret。
2. 按槽位/臂生成独立记录，禁止复制 C/B tokens、latency、s1_conf；以唯一 case 数计算样本量；解除 s1_correct=s2_correct 绑定。
3. 用真实模型输出/路由/拦截信号替换 SimHash 伪 `dynamic_conf`、伪 OOD_IR/ICR；无法取得则标 N/A 并从 M3 移除。
4. 计算而非硬编码 Q5/Q6、锚点负迁移；修复 pairs 的问题文本与 `expected_compliant/expected_violations` 映射。
5. 修复 ledger 的 declared loaded 事件、C' skill_id 与 explore_guard 来源元数据，改为可验证轨迹。
6. 重设毕业门槛：S6-A 每域仅 10 个独立 case，不得以 5×复制满足样本量。

**P1**
1. 强化 scans 与 `slots_completed` 唯一 validator 校验；修复 `S6_ROOT` 缺少 `-A`、顶层报告路径不一致。
2. 修正 `_tool_args` 中 Bash 出现在 tools、却被 allowedTools 拒绝的配置噪声。
3. 扩充盲留出独立 case 数并留存零暴露流程证据；`check_config.py` 增加 case_id/checked_rules 一致性校验。
4. 明确 R2 “不自动应用阈值”与毕业裁决的关系，避免以无 blocker 冒充合格。

## 6. 三大最终盲审裁决

1. **工程审计：FAIL**  
   哈希链与槽位运行完整，但计分反转、5×重复记录、伪仪器、硬编码报告项及空转扫描使产物不可作为可信评测证据。

2. **EPG / 跨领域泛化（探索档 S6-A）：FAIL**  
   整体 TCR +14.90% 仅由 code_repair +51.65% 支撑，其余 3/4 域负迁移；C 比 A 多耗 33.4% tokens；Q5/Q6 缺失；IA/ECE/OOD/ICR 全部失真；盲留出无可核验的有效成绩。不能支持“跨领域泛化”结论。

3. **M3/M4 毕业资格与 S6-B 扩容前置：REJECTED**  
   `graduation_eligible=true` 仅是 40 个 case 经 5 倍复制后通过结构门槛的假阳性，且核心指标已被证伪。须先关闭全部 P0 并重跑独立评分、真实仪器与每域 ≥30 个独立样本后，方可重新申请 M3/M4 审查与 S6-B 扩容。
