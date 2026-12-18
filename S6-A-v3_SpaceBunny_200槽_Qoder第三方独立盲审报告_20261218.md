# S6-A-v3（200槽）第三方独立封闭盲审报告

本次只读审查指定的一手产物，未读取任何 WorkBuddy、复核报告或自报总结。

## 1. 三项 P0 闭环
- **P0-① expected 零泄漏：通过。** 全部 200/200 份 `request.txt`（含月结 50/50 份）按大小写不敏感整词匹配，检索 `\bexpected\w*\b`、`expect*`、`rc0/1/2`、参考答案均为 0 命中；OOD 规则中的 `unexpected_` 不属于 expected 泄漏。
- **P0-② 旧提示清理：按指定标准通过，但有残留。** `skills_s6/routing.md` 已清除“C' 消融/检索关闭”；全部 prompt 中没有“你当前工作目录/PATH_HINT/检索关闭”；在非月结 C 臂中，实际加载的记录是 skill_002/003。但 **B 臂 40/40 份 prompt 因注入 `skills_s6/registry.md:6`，均含“C'：编纂消融占位”**；C' 占位文本也自述 “compilation ablation / semantically unrelated”。
- **P0-③ 占位、完整性与锁：通过。** 占位与对应技能严格等字节：1369/1369、483/483、630/630（OOD 复用 config 占位）。`_integrity_before.json` 的 mtime 为 18:41，早于 19:38 的 finalize；before 与 after 一致（pool `f721…`、fixtures `c15e…`），ok=true。`RUN.lock:16,33` 以 `s6_routing_sha256` 与带注释的 `routing_sha256 # skills/routing.md` 已消除双路由哈希歧义；但 `RUN.lock:39` 残留旧哈希 fed478fe/7c5e36b2，与头字段 f721/bace 不一致，属文档漂移。

## 2. 双层隔离与超界门禁
200/200 个 `run_manifest.json` 均为 `sandbox=sandbox-exec`、`isolation_ok/escape_ok/bounds_ok=true`、`escapes=[]`、`bounds_violations=[]`、`timed_out=false`，`num_turns` 均为整数且不超过 40，elapsed 均小于 600，无越界、无超时。C 臂四域各 10/10 通过 `runtime_trace` 真实加载（月结→skill_001、代码→skill_002、配置/OOD→skill_003）；C@off 四域 0/40 加载、0 越界；A/B 均 0 加载。effective_workers=6（落在目标 6–8 内），429=0。**但 C@off 40/40 仍按 routing 指示读取不存在的 `skills/...`，均收到 “File does not exist”**，产生一次失败读，构成 Q5 混淆。

## 3. 四域 × 五臂结果
20 个域×臂单元通过率均为 100%（10/10），天花板效应明显；下表为总 tokens：

| 域 | A | B | C | C@off | C' | TCR(C/B) |
|---|---:|---:|---:|---:|---:|---:|
| 月结 | 1,133,171 | 589,926 | 565,838 | 614,802 | 638,325 | +4.08% |
| 代码 | 1,476,397 | 1,009,185 | 866,483 | 878,082 | 1,254,484 | +14.14% |
| 配置 | 670,763 | 527,040 | 441,732 | 519,283 | 791,586 | +16.19% |
| OOD | 626,769 | 712,786 | 455,047 | 504,160 | 809,286 | +36.16% |

四域 TCR 全正，全局 17.96%（C 2,329,100 vs B 2,838,937）。观察项 C 相对 A 全局减少 1,578,000 tokens（约省 40.4%），四域均为 C 更低：月结 -567,333、代码 -609,914、配置 -229,031、OOD -171,722。锚点旧域负迁移 0.0pp（C/A 月结均 100%，高于 -2pp 下限）。Q5：C vs C@off 通过率差 0，tokens -187,227（-7.44%），步数 -8.32%。Q6：C vs C' 通过率差 0，tokens -1,164,581（-33.33%），步数 -27.55%。Q5/Q6 受失败读、占位自述混淆，仅宜作探索性 token 效率证据。

## 4. M3、唯一样本与 N/A 诚实性
records/pairs/boundary 均 40 条，40 个唯一独立 case（每域 10）；pair_sha_missing=0。`graduation_eligible=false`，policy 为 `R2_NO_GRADUATION_JUDGEMENT`；阻断原因含 `STRATUM_MISSING:explore`、四域/四类 10<30、`ZERO_DENOMINATOR:overall:ECE/ICR`。ECE=null、ICR=null 如实；OOD_IR=1.0、IA=IHR=1.0、Regret=0，`runtime_ood_confusion` 为 TP5/FP0/TN5/FN0。40 条记录的 `s1_conf/actual_contradiction/lsh_caught` 均为 null、synthetic=false、mode=exploit。需注意 OOD 的 `rule_definitions` 已明文给出 `unexpected_`/`ERROR contradiction` 触发条件与 `OOD_DOMAIN` 输出，OOD_IR=1.0 更接近规则遵循，不能视为开放 OOD 泛化能力。

## 5. 三大最终裁决
- **工程与隔离审计裁决：CONDITIONAL_PASS。** 200 槽隔离、门禁、零泄漏、唯一 case 记账与完整性主体成立；但 B 臂 registry 消融字样、C' 占位自述、C@off 全量失败读、锁 note 旧哈希需清理，方可升级为无条件 PASS。
- **EPG / 跨领域泛化（探索档 S6-A-v3）裁决：CONDITIONAL_PASS。** 四域 TCR 全正、无正确率回退、成本方向一致；但 n=10、全 100% 天花板、OOD 规则明文、Q5/Q6 混淆，使结论仅能停留在探索档方向性证据。
- **M3/M4 毕业资格与 S6-B 扩容前置裁决：CONDITIONAL_READY。** S6-A-v3 本身 n=10（10<30）明确不可毕业；仪器、隔离、样本记账与基础洁净度已大体具备扩容条件，但进入 S6-B 前须清除 B 臂占位污染、将 C' 改为中性占位、修正 C@off 路由失败读、同步 RUN.lock 注记，并满足 ≥30/域及非泄漏式 OOD 题集要求。
