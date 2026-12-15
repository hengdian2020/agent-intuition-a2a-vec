# 评估回执 2026-12-14T23:59:59Z

- spec: `2.1-eval.1`
- 判据键名（T2 改名，防与规范 C1–C6 混淆）：E1←C1，E2←C2，E3←C3，E4←C4，E5←C5
- lock_sha256: `889007324f17`
- rounds: R-DEV-PILOT-K4, R-DEV-PILOT-K5, R-DEV-PILOT-K6, R-DEV-PILOT-K7, R-DEV-PILOT-K8
- window: 28d（2026-11-16T23:59:59+00:00 ~ 2026-12-14T23:59:59+00:00）
- n: 10 个 case（case_id 去重，缺臂整组丢弃后）

## 三臂对照

| arm | condition | n | Q1 采纳率 | Q2 误触发 | Q3 一次通过 | 二次通过 | Q4 steps | Q4 tokens | Q7 退役 |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A | — | 10 | 0.0% | — | 100.0% | 0 | 5.10 | 9696.2 | 0 |
| B | retrieval_on | 10 | 100.0% | 0 | 100.0% | 0 | 4.70 | 13251.1 | 0 |
| C | retrieval_on | 10 | 100.0% | 0 | 100.0% | 0 | 5.00 | 12808.3 | 0 |

## 分臂 verdict_rc 分布（哨兵单列）

| arm | rc0 | rc1 | rc2 | rc3 | rc4 | other | sentinel |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A | 10 | 0 | 0 | 0 | 0 | 0 | 0 |
| B | 10 | 0 | 0 | 0 | 0 | 0 | 0 |
| C | 10 | 0 | 0 | 0 | 0 | 0 | 0 |
| C@off | 10 | 0 | 0 | 0 | 0 | 0 | 0 |

## 判分器分组（K3：同锁不同判分器不合并）

| lock_sha256 | checker_sha256 | legacy | rows | cases |
| :--- | :--- | :---: | :---: | :---: |
| 889007324f17 | 60425c75a07f | 否 | 100 | 2 |

- C vs A：ΔQ3 = 0.0 pp；Δsteps = -0.10；非劣性（δ_ni=5pp）：成立
- 裁决细则：counterexample_m_zero=✓，m_c_le_m_b=✓，p_c_ge_p_a=✓，p_c_ge_p_b_minus_ni=✓，s_c_le_s_a=✓
- C vs B：ΔQ3 = 0.0 pp；Δsteps = 0.30；非劣性（δ_ni=5pp）：成立
- 裁决细则：counterexample_m_zero=✓，m_c_le_m_b=✓，p_c_ge_p_a=✓，p_c_ge_p_b_minus_ni=✓，s_c_le_s_a=✓

## 消融

| 消融 | on | off | 差 | 判读 |
| :--- | :---: | :---: | :---: | :--- |
| 检索（arm=C） | 100.0% | 100.0% | 0.0 pp | internalized |
| 编纂（C′ vs C） | — | 100.0% | — pp | insufficient |

## Q1–Q7

| # | 名称 | num | den | value | unit | 空值原因 |
| :---: | :--- | :---: | :---: | :---: | :---: | :--- |
| Q1 | 条件采纳率 | 10 | 10 | 100.0% | ratio |  |
| Q2 | 误触发次数 | 0 | 10 | 0 | count |  |
| Q3 | 一次通过率 | 10 | 10 | 100.0% | ratio |  |
| Q4 | 平均轮次/Token | 10 | 10 | steps=5.00 / tokens=12808.3 | pair |  |
| Q5 | 检索消融差 | — | — | 0.0 | pp |  |
| Q6 | 编纂消融差 | — | — | — | pp | arm_not_run |
| Q7 | 退役次数 | 0 | 10 | 0 | count |  |

## 未完成与拒绝

缺臂：无

拒绝轮次：无

口径注：生产行（exp_meta 为空）排除 0 条；出窗丢弃 0 组；跨轮同 case 按 (round, case) 各计一次，holdout 复用需人工核对。

## 结论

**通过**

- failed_checks：无
- 说明：n=10 本轮不作统计显著性结论
