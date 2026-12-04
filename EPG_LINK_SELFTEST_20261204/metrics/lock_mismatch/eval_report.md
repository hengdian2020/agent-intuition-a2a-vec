# 评估回执 2026-12-04T00:00:00Z

- spec: `2.1-eval.1`
- 判据键名（T2 改名，防与规范 C1–C6 混淆）：E1←C1，E2←C2，E3←C3，E4←C4，E5←C5
- lock_sha256: `889007324f17`（与事件行不一致）
- rounds: R-SEG2-20261204
- window: 28d（2026-11-06T00:00:00+00:00 ~ 2026-12-04T00:00:00+00:00）
- n: 1 个 case（case_id 去重，缺臂整组丢弃后）

## 三臂对照

| arm | condition | n | Q1 采纳率 | Q2 误触发 | Q3 一次通过 | 二次通过 | Q4 steps | Q4 tokens | Q7 退役 |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A | — | 1 | 0.0% | — | 100.0% | 0 | 7.00 | 700.0 | 0 |
| B | retrieval_on | 1 | 100.0% | 0 | 100.0% | 0 | 6.00 | 600.0 | 0 |
| C | retrieval_on | 1 | 100.0% | 0 | 100.0% | 0 | 5.00 | 500.0 | 0 |

## 分臂 verdict_rc 分布（哨兵单列）

| arm | rc0 | rc1 | rc2 | rc3 | rc4 | other | sentinel |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| B | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| C | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| C@off | 1 | 0 | 0 | 0 | 0 | 0 | 0 |

## 判分器分组（K3：同锁不同判分器不合并）

| lock_sha256 | checker_sha256 | legacy | rows | cases |
| :--- | :--- | :---: | :---: | :---: |
| 000000000000 | 60425c75a07f | 否 | 1 | 1 |
| 889007324f17 | 60425c75a07f | 否 | 10 | 1 |

- C vs A：ΔQ3 = 0.0 pp；Δsteps = -2.00；非劣性（δ_ni=5pp）：成立
- 裁决细则：counterexample_m_zero=✓，m_c_le_m_b=✓，p_c_ge_p_a=✓，p_c_ge_p_b_minus_ni=✓，s_c_le_s_a=✓
- C vs B：ΔQ3 = 0.0 pp；Δsteps = -1.00；非劣性（δ_ni=5pp）：成立
- 裁决细则：counterexample_m_zero=✓，m_c_le_m_b=✓，p_c_ge_p_a=✓，p_c_ge_p_b_minus_ni=✓，s_c_le_s_a=✓

## 消融

| 消融 | on | off | 差 | 判读 |
| :--- | :---: | :---: | :---: | :--- |
| 检索（arm=C） | 100.0% | 100.0% | 0.0 pp | internalized |
| 编纂（C′ vs C） | — | 100.0% | — pp | insufficient |

## Q1–Q7

| # | 名称 | num | den | value | unit | 空值原因 |
| :---: | :--- | :---: | :---: | :---: | :---: | :--- |
| Q1 | 条件采纳率 | 1 | 1 | 100.0% | ratio |  |
| Q2 | 误触发次数 | 0 | 1 | 0 | count |  |
| Q3 | 一次通过率 | 1 | 1 | 100.0% | ratio |  |
| Q4 | 平均轮次/Token | 1 | 1 | steps=5.00 / tokens=500.0 | pair |  |
| Q5 | 检索消融差 | — | — | 0.0 | pp |  |
| Q6 | 编纂消融差 | — | — | — | pp | arm_not_run |
| Q7 | 退役次数 | 0 | 1 | 0 | count |  |

## 未完成与拒绝

缺臂：无

拒绝轮次：无

口径注：生产行（exp_meta 为空）排除 0 条；出窗丢弃 0 组；跨轮同 case 按 (round, case) 各计一次，holdout 复用需人工核对。

## 结论

**数据不足**

- failed_checks：无
- 说明：数据不足：lock_mismatch, mixed_checker_versions；n=1 本轮不作统计显著性结论
