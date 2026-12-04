# 评估回执 2026-12-04T00:00:00Z

- spec: `2.1-eval.1`
- 判据键名（T2 改名，防与规范 C1–C6 混淆）：E1←C1，E2←C2，E3←C3，E4←C4，E5←C5
- lock_sha256: `889007324f17`
- rounds: R-PILOT-20261128-K3
- window: 28d（2026-11-06T00:00:00+00:00 ~ 2026-12-04T00:00:00+00:00）
- n: 0 个 case（case_id 去重，缺臂整组丢弃后）

## 三臂对照

| arm | condition | n | Q1 采纳率 | Q2 误触发 | Q3 一次通过 | 二次通过 | Q4 steps | Q4 tokens | Q7 退役 |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| A | — | 0 | — | — | — | 0 | — | — | 0 |
| B | retrieval_on | 0 | — | 0 | — | 0 | — | — | 0 |
| C | retrieval_on | 0 | — | 0 | — | 0 | — | — | 0 |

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
| 889007324f17 | 60425c75a07f | 否 | 10 | 2 |

- C vs A：ΔQ3 = — pp；Δsteps = —；非劣性（δ_ni=5pp）：不成立
- 裁决细则：counterexample_m_zero=✓，m_c_le_m_b=✓，p_c_ge_p_a=?，p_c_ge_p_b_minus_ni=?，s_c_le_s_a=?
- C vs B：ΔQ3 = — pp；Δsteps = —；非劣性（δ_ni=5pp）：不成立
- 裁决细则：counterexample_m_zero=✓，m_c_le_m_b=✓，p_c_ge_p_a=?，p_c_ge_p_b_minus_ni=?，s_c_le_s_a=?

## 消融

| 消融 | on | off | 差 | 判读 |
| :--- | :---: | :---: | :---: | :--- |
| 检索（arm=C） | — | — | — pp | insufficient |
| 编纂（C′ vs C） | — | — | — pp | insufficient |

## Q1–Q7

| # | 名称 | num | den | value | unit | 空值原因 |
| :---: | :--- | :---: | :---: | :---: | :---: | :--- |
| Q1 | 条件采纳率 | 0 | 0 | — | ratio | den=0 |
| Q2 | 误触发次数 | 0 | 0 | 0 | count | den=0 |
| Q3 | 一次通过率 | 0 | 0 | — | ratio | no_validator_event |
| Q4 | 平均轮次/Token | 0 | 0 | steps=— / tokens=— | pair | no_validator_event |
| Q5 | 检索消融差 | — | — | — | pp | arm_not_run |
| Q6 | 编纂消融差 | — | — | — | pp | arm_not_run |
| Q7 | 退役次数 | 0 | 0 | 0 | count | den=0 |

## 未完成与拒绝

缺臂整组丢弃（该 case 从所有臂移除，不报未定）：

- `DEV-01`（round=R-PILOT-20261128-K3）缺 B、C；精确桶：B、C@off、C@on
- `DEV-10`（round=R-PILOT-20261128-K3）缺 A；精确桶：A

拒绝轮次：无

口径注：生产行（exp_meta 为空）排除 0 条；出窗丢弃 0 组；跨轮同 case 按 (round, case) 各计一次，holdout 复用需人工核对。

## 结论

**数据不足**

- failed_checks：无
- 说明：数据不足：incomplete_cases, arm_not_run:A, arm_not_run:B, arm_not_run:C@off, arm_not_run:C@on, n=0；n=0 本轮不作统计显著性结论
