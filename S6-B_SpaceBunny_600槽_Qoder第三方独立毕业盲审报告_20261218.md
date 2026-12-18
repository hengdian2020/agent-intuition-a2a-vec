# S6-B（600 槽）第三方独立封闭毕业盲审报告

**审查边界**：仅只读审查指定一手产物；未读取任何 WorkBuddy、复核报告或自报总结文件。

## 1. 四项卫生与零泄漏

- `registry.md` 仅列 skill_001–003，已无 C' 消融字样；B 臂 120 份 prompt 零 `消融/ablation/检索关闭/C'` 污染。
- 三份 `cprime_placeholder*.md` 为中性截断工程笔记，无答案/消融信息；等长约束由 harness 硬编码强制（1369/483/630B）并由 RUN.lock 哈希封存（受只读工具限制未复算 stat，未见反证）。
- C@retrieval_off 120 份 prompt 及 stdout 零 `skills/` 路由指引与失败读；C' 亦无 skills 引用。
- 600 份 request.txt 全量扫描零 `expected*`、`检索关闭`、`消融/ablation` 泄漏。
- `_integrity_before.json`、`integrity.json`、交付清单与 RUN.lock 自洽：pool=`40739cbc…c513`，before==after；ledger 1321 行 lock_sha 全为 `6d6ba369…`，无旧哈希漂移。
- 小瑕疵：`boundary_ledger.jsonl` 120 行 boundary_id 仍为旧标签 `S6-golden_s6-20261218`；脚本默认仍指向 `golden_s6.md`；121 条 loaded 事件 vs 120 个唯一加载槽（S6BC-13/C 额外读了 skill_003）；`m3_s6.json` 的 `acceptance_thresholds_applied=false` 与 RUN.lock `true` 不一致。

## 2. 600 槽隔离与边界门禁

600 份 manifest 全部 `sandbox=sandbox-exec`、`isolation_ok=true`、`escape_ok=true`、`bounds_ok=true`；零 `timed_out`、零 `num_turns>40`、零 `elapsed>600`；`effective_workers=6`，429 计数=0。C 臂四域 30+30+30+30 唯一槽真实加载（120/120）；C@off 0/120，零越界。

**但发现系统性基线失败读**：C 臂 0 次 `tool_use_error`；B 臂 92/120 槽尝试 Read 未落盘的 `skills/probation/*`（其 cwd 无 skills 目录，routing 表却要求读，92 次失败读）；A/C@off/C' 分别约 230/244/190 次失败读（80/77/62 个槽），主要因题面标注“meta.json”却未落盘而尝试读取缺失的 `meta.json/input/meta.json`。这污染了轮次/token 基线对称性。

## 3. 四域×五臂科学结果

| 域 | 通过数 A/B/C/C@off/C' | C/B TCR | C−A tokens | 关键观察 |
|---|---|---|---|---|
| monthly_close | 30/30 全 | +5.29% | −1,197,629 | 全臂 100%，C 较 C@off 省 40.7% token |
| code_repair | 30/30×4，C' 29/30 | −0.03% | +739,116 | C 较 C@off token **+44.0%**、较 C' +8.5%；skill_002 要求“跑隐藏单测”但无 Bash 工具 |
| config_audit | 14/16/17/13/15 | −3.33% | −1,521,418 | 全 75 失败均 rc2，70 个为 violations 写成对象而非 string[]；rc1=0；C 的 13 个失败语义/rule_id 均正确 → C 语义实际 30/30 |
| cross_domain_ood | 30/30 全 | +13.82% | −2,376,135 | TP15/FP0/TN15/FN0；S6BO-01 与 16 提示仅 case_id 不同，无脚手架 |

全局：A 104/120=86.67%（11.369M token）；B 106=88.33%（7.286M）；C 107=89.17%（7.013M）；C@off 103=85.83%（10.467M）；C' 104=86.67%（11.821M）。名义门禁全过：global TCR=+3.7537%；旧域负迁移 0.0pp≥−2pp；Q5（C vs C@off）pass +3.33pp、token −33.0%；Q6（C vs C'）pass +2.5pp、token −40.68%；steps 12.42 vs 18.07/18.73。

**科学有效性判断**：四域中三域饱和 100%，唯一非饱和域 config_audit 的通过率梯度本质是输出 schema 歧义而非能力差异；C 对 B 仅多通过 1 例（107 vs 106）。C 相对 B 的 273.5k token 优势（3.75%）与 Q5/Q6 节省，均受 B/A/Coff/C' 失败读及悬空文件指引污染；code_repair 还出现 C 相对 C@off 的成本倒挂与 skill_002 不可执行指令冲突。m3 的 P95_LATENCY_REDUCTION=−0.461，亦无时延收益。

## 4. M3、120 唯一独立样本与 N/A 诚实性

records/pairs/boundary 均 120 行、每域 30、`pair_sha_missing=0`；满足 min_samples_per_domain=30，不存在样本量阻塞。`n_records=120`；`graduation_eligible=false` 的 blocking_reasons 为 `STRATUM_MISSING:explore`、`ZERO_DENOMINATOR:overall:ECE`、`ZERO_DENOMINATOR:overall:ICR`——属单轮 CLI 无 explore 分层、无校准置信度/矛盾/LSH 仪器的结构性缺失，而非样本不足。explore n=0、exploit n=120；zero_denominator 标注及 NA 原因（s1_conf、actual_contradiction、lsh_caught）均如实，`synthetic_records=[]`，explore_guard 污染 0。IA=0.8917、IHR=1.0、OOD_IR=1.0、TCR=0.03754、Regret=0；ECE/ICR 为 null 而非伪造。

## 5. 最终裁决与建议

- **工程与隔离审计裁决：CONDITIONAL_PASS**。沙箱隔离、哈希、零泄漏、bounds/600 槽均达标；但存在基线悬空引用、config schema 歧义、stale boundary_id、loaded 事件口径与 m3/lock 标志不一致。
- **EPG / 跨领域泛化（S6-B 600 槽确认档）裁决：CONDITIONAL_PASS**。名义指标全过且 OOD 混淆完美；但三域天花板+config 假性失败使去天花板未成立，C 对 B 仅多 1 例，效率基线受失败读污染，code_repair 成本倒挂，尚不足以作为干净确认证据。
- **S6 跨领域泛化里程碑最终毕业裁决：CONDITIONAL_GRADUATED**。120 唯一独立样本、隔离零泄漏、真实异质 OOD 与名义门禁支持有条件毕业；但需完成以下修复并复核/复跑后才可升格 GRADUATED_PASS；m3 结构性 null 应走正式豁免或仪器化，不能以补样本掩盖。

**建议**：① config_audit 题面明确 `violations: string[]`（或预注册放宽 checker），对称修复后重判/重跑盲测；② B 臂落盘 skills 或移除路由读指令；A/C@off/C' 移除未落盘的 `meta.json` 提示；重算 TCR/Q5/Q6；③ 提升 monthly/code/OOD 难度打破 100% 天花板，修正 skill_002 与工具集冲突并排查 code_repair +44% 成本；④ 修正 boundary_id/脚本默认/loaded 口径与 m3 标志，补做 TCR 置信区间与成本敏感性分析；⑤ 对 explore/ECE/ICR 给出结构性缺失豁免或引入相应观测仪器。
