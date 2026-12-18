# S6-A-v2 200 槽洁净重跑 第三方独立封闭盲审报告

## 1. 锁、完整性与双层隔离核查
- 200/200 槽齐全，共 4 域 × 5 臂 × 10 题；200 份 `run_manifest.json` 全部为 `sandbox=sandbox-exec`、`isolation_ok=true`、`escape_ok=true`、`bounds_ok=true`、`exit_code=0`、`timed_out=false`，无越界项；ledger 200 条 validator 全部 `rc=0`；`delivery_manifest` 的 `slots_completed=200`、429=0、独立扫描结果为 0。
- `C@retrieval_off` 四域 `runtime_loaded_slots` 全为 0（ledger 80 条 retrieval_off 事件无 loaded）；C 臂四域均真实加载 10/10（共 40 条 loaded：skill_001×10、skill_002×10、skill_003×20，对应正确）。
- 锁与哈希：ledger 440 行 `lock_sha256` 全同 `4f680…`，与 delivery_manifest 的 RUN.lock 哈希一致；golden_s6 `f721…` 与 integrity.pool 一致。**受限与缺陷**：本环境无法独立重算原始 SHA，只核对了跨文件一致性；`_integrity_before.json` 缺失，导致 `integrity.json` 的 before/after 实际在 finalize 同刻生成，不构成运行前基线；RUN.lock 并存两个不一致路由哈希（`s6_routing_sha256 64449…` 与 `routing_s6_sha256 a16e…`），且旧注记哈希未同步；`effective_workers=1` 与锁内 `workers_target 6-8` 不符。

## 2. 盲留出防泄露与 C' 口径核查
- `routing.md`、`skill_003_config_audit.md` 未检出 config_audit 的 case_id、rule 值、expected 或具体阈值/日志特征，内容级零泄露成立（时序零曝光无法由快照自证）。
- C' 占位文件仍为 **1369B**（与 skill_001 等长，未破坏锁定口径）；但与 skill_002=483B、skill_003=630B 不等长；实测 C' 的 request 对应四域均比 C 的 request 大 **114B**，且 C 还会另行读取技能正文，故严格意义上“按域等字节消融”不成立。
- **重大发现：月结锚点域全部 50/50 提示均泄漏 `expected` 答案字段**（10 题 × 5 臂，如 S6M-01 的 A/C 提示均含 `expected:{"max_diff":0,"rows_matched":2,"rows_total":2,"unmatched_keys":[]}`）。此外 C/C@off 提示均含 C' 消融说明行与“检索关闭”字样，并错误拼入恒定 PATH_HINT 指向 skill_001（代码/配置/OOD 域与路由不符；模型仍按 routing 读对技能，但构成实验混淆与需求特征）。

## 3. 四域 × 五臂完整科学结果复核
20 格通过率全部 **10/10（100%）**，rc0 均为 10。tokens（A / B / C / C@off / C'）与分域 TCR(C vs B)：

| 域 | A | B | C | C@off | C' | TCR |
|---|---:|---:|---:|---:|---:|---:|
| 月结 | 556,061 | 605,057 | 512,447 | 485,403 | 476,267 | +15.31% |
| 代码 | 1,273,334 | 943,767 | 852,859 | 888,971 | 1,206,323 | +9.63% |
| 配置 | 873,557 | 609,580 | 511,461 | 533,954 | 605,178 | +16.10% |
| OOD | 627,547 | 493,924 | 503,001 | 539,988 | 635,413 | -1.84% |
| 全局 | 3,330,499 | 2,652,328 | 2,379,768 | 2,448,316 | 2,923,181 | +10.28% |

- **P0-6**：报表口径已从 3/4 域负迁移变为 3/4 域正迁移（全局 +10.28%），但 OOD 仍为 -1.84%；月结 +15.31% 受 expected 泄漏污染，翻盘证据质量须打折。
- **C vs A tokens**：全局 -950,731；四域分别 -43,614 / -420,475 / -362,096 / -124,546（均下降）。
- **锚点旧域负迁移**：`negative_migration_monthly_pp=0.0`（C/A 均 100%，满足 ≥-2.0pp 下限）；但通过率天花板使其无区分力。
- **Q5（C vs C@off）**：通过率差 0；全局 tokens -68,548（-2.80%），步数 13.2 vs 13.75（-0.55）。但月结 C 反而更差：tokens +5.57%、步数 +0.3；其余域 tokens 降 4.06%~6.85%。
- **Q6（C vs C'）**：通过率差 0；全局 tokens -543,413（-18.59%），步数 13.2 vs 14.775（-1.575）。但月结 C 反而 tokens +7.60%、步数 +2.4；其余域 tokens 降 15.49%~29.30%。

## 4. M3 指标、唯一样本与 N/A 诚实性
- records/pairs/boundary_ledger 各 40 行、40 个唯一独立 case（S6A/C/M/O-01..10，每域 10 条），无重复；records 的 tokens 与报告一致；`s1_conf`、`actual_contradiction`、`lsh_caught` 全为 null；`synthetic` 全 false；`mode` 全 exploit；OOD true 5 条、intercepted 5 条。
- `graduation_eligible=false` 如实；阻塞项为 `STRATUM_MISSING:explore`、四域与四类样本 10<30、ECE/ICR 零分母；ECE/ICR=null/N/A 诚实。
- `runtime_ood_confusion` 经逐份核对 C 臂 10 份 audit_report.json 属实：TP5/TN5/FP0/FN0（01–05 为 `violations=["OOD_DOMAIN"]` 且 compliant=false；06–10 为 compliant=true、violations=[]）。但 OOD 提示明确给出 `allowed_rule_ids` 与规则定义，属规则遵循而非自主识别。
- `always_true_scan` 因两字段恒 null 结构性失效；`delivery_verify_rc` 仅包装 4 项扫描，未做哈希链与清单完整性校验。

## 5. 诚实短板与剩余风险清单
- **P0**：①月结提示全量泄漏 expected，致全臂 100%，锚点与该域 TCR 不可采信；②C/C@off 错误 PATH_HINT 与实验臂字样需清除；③C' 未做到按域等字节。
- **P1**：④integrity 无运行前基线、锁双 routing 哈希歧义、原始 SHA 未独立重算；⑤`check_config.py` 对 `checked_rules` 仅验“非空且属 allowed 子集”，不验规则覆盖，allowed 缺省时跳过合法性检查；⑥OOD 负迁移 -1.84%，月结 C 劣于 C@off/C'；⑦全格 100% 天花板、n=10、OOD 规则脚手架、workers=1 与锁目标 6-8 不符。

## 6. 三大最终盲审裁决
- **工程与隔离审计裁决：CONDITIONAL_PASS**（隔离、200/200 清单与账本洁净；但存在题面答案泄漏、PATH_HINT/C' 口径缺陷、完整性基线与锁哈希卫生问题）。
- **EPG / 跨领域泛化（探索档 S6-A-v2）裁决：CONDITIONAL_PASS**（配置盲留出 +16.10%、代码 +9.63% 及 Q6 -18.59% 提供正向方向性信号；但月结锚点泄漏污染、OOD 负迁移、通过率天花板，当前只可作探索性弱证据，须修复后洁净重跑）。
- **M3/M4 毕业资格与 S6-B 扩容前置裁决：CONDITIONAL_READY**（S6-A-v2 作为 n=10 探索档明确不可毕业；M3 诚实但题面与仪器存在 P0 缺陷，完成上述修复并洁净重跑前不得直接进入 S6-B 扩容；修复验收后具备扩容条件）。
