# HG-2 · C1 补件归集核验（13 ↔ 24 双向映射 / N1–N17 对齐 / 80 唯一封板运行）

| 字段 | 值 |
|---|---|
| 性质 | **归集核验**，不是重做；不修改 `a2a_vec/m3/M3_TASK_CARD.md` 或历史封板回执 |
| C1 原状态 | `CLOSED_BY_SUPPLEMENT`（保持） |
| 13 条条文 | 13/13 有条文行 |
| 24 条测试 | 24/24 有唯一主映射；无重名、无遗漏 |
| N 编号 | **最终统一区间 `N1–N17`**（历史回执的 `N1–N14` 不是最终区间） |
| 80 基线 | v4.1 `80/80` 唯一证据运行见 §3；M3 的 `71/71` 历史证据保留不改 |

## 1. 13 ↔ 24 双向映射

来源：`c1/TEST_MAP.md`。逐条对应关系如下（条文号 → 测试名；同一测试可覆盖多条时仍给唯一主映射）。

| 条文 | 条文主题 | 主映射测试（唯一主映射） |
|---:|---|---|
| 1 | §2.2 效能增益 | `test_seven_metrics_layered` |
| 1 | §2.2 效能增益（零分母） | `test_zero_denominator_returns_none` |
| 2 | §2.2 决策保真 | `test_regret_definition` |
| 3 | §2.2 边界校准 | `test_ece_bins_configurable` |
| 4 | §2.2 冲突防御 | `test_seven_metrics_layered`（多重覆盖） |
| 5 | E12 分层计算 | `test_seven_metrics_layered`（多重覆盖） |
| 6 | E12 禁探索脏包 | `test_refuses_explore_from_ineligible_packet` |
| 6 | E12 禁探索脏包 | `test_non_strict_marks_contamination` |
| 6 | E12 禁探索脏包 | `test_explore_record_cannot_claim_bypass`（历史缺口补入） |
| 7 | E12 可复现 | `test_shadow_rate_reproducible_evidence` |
| 7 | E12 可复现（p 可配） | `test_p_shadow_configurable` |
| 8 | §2.2 影抽样边界 | `test_frozen_unverified_expired_never_sampled` |
| 8 | §2.2 影抽样边界 | `test_review_requires_sampled_request` |
| 9 | §2.2 双盲一致 | `test_agreement_does_not_raise_conf_or_refresh_time` |
| 10 | E6 / E6-a 冲突闭环 | `test_conflict_penalty_and_radius_tightening` |
| 11 | E6-a 幂等 | `test_conflict_replay_is_idempotent` |
| 12 | Qoder R2 防毕业门 | `test_r2_synthetic_forces_ineligible` |
| 12 | Qoder R2 防毕业门 | `test_r2_insufficient_samples` |
| 12 | Qoder R2 防毕业门 | `test_r2_no_quality_threshold_hardcoded` |
| 13 | Qoder R1 sha 实算 | `test_real_dependencies_verify` |
| 13 | Qoder R1 sha 实算 | `test_tampered_calibration_copy_rejected` |
| 13 | Qoder R1 sha 实算 | `test_missing_dependency_fail_closed` |
| 13 | Qoder R1 sha 实算 | `test_empty_manifest_refused` |
| 13 | Qoder R1 sha 实算 | `test_baseline_registered_spec_tamper_rejected` |
| 13 | Qoder R1 sha 实算 | `test_baseline_incomplete_refused`（历史缺口补入） |
| 13 | Qoder R1 sha 实算 | `test_manifest_must_declare_baseline` |

计数核对：条文行 **13**；测试名 **24**；`24/24` 唯一；测试名无重复；两条历史缺口为
`test_explore_record_cannot_claim_bypass`（→条文 6）与
`test_baseline_incomplete_refused`（→条文 13），不是别名替代。任务卡原件仍只引用 22/24；本件只做归集，不改封板件。

## 2. N 编号区间勘误对齐

- 任务卡实有：**N1–N17**。
- 历史封板回执只写到 **N1–N14**（缺口 N15–N17）。
- **最终一致区间：`N1–N17`**，不是 `N1–N14`；不回改历史回执，只在本件补齐。

| 编号 | 负例 | 测试 | 落位/备注 |
|---|---|---|---|
| N1 | explore 来自 FROZEN 包 | `test_refuses_explore_from_ineligible_packet` | 条文 6 |
| N2 | explore 来自 SUSPENDED 包 | `test_refuses_explore_from_ineligible_packet` | 条文 6 |
| N3 | explore 来自过期包 | `test_refuses_explore_from_ineligible_packet` | 条文 6 |
| N4 | explore 来自 state_eff=1 包 | `test_refuses_explore_from_ineligible_packet` | 条文 6 |
| N5 | explore conf_eff=0.10 | `test_refuses_explore_from_ineligible_packet` | 条文 6 |
| N6 | explore 缺包溯源 | `test_refuses_explore_from_ineligible_packet` | 条文 6 |
| N7 | 合成数据 | `test_r2_synthetic_forces_ineligible` | 条文 12 |
| N8 | 每层仅 5 条 | `test_r2_insufficient_samples` | 条文 12 |
| N9 | 非严格模式混入脏 explore | `test_non_strict_marks_contamination` | 条文 6 |
| N10 | 冻结/挂起/未验证/过期包抽样 | `test_frozen_unverified_expired_never_sampled` | 条文 8 |
| N11 | 未抽中却提交复核 | `test_review_requires_sampled_request` | 条文 8 |
| N12 | 冲突重放 | `test_conflict_replay_is_idempotent` | 条文 11 |
| N13 | 篡改 calibration.json 副本 | `test_tampered_calibration_copy_rejected` | 条文 13 |
| N14 | 缺失依赖文件 | `test_missing_dependency_fail_closed` | 条文 13 |
| **N15** | **空完整性清单** | `test_empty_manifest_refused` | **历史回执缺；任务卡实有；本条补入条文 13** |
| **N16** | **BASELINE.lock 内 spec 哈希不符** | `test_baseline_registered_spec_tamper_rejected` | **历史回执缺；任务卡实有；本条补入条文 13** |
| **N17** | **清单未登记 BASELINE.lock** | `test_manifest_must_declare_baseline` | **历史回执缺；任务卡实有；本条补入条文 13** |

N1–N17 均有测试指向：**17/17**。N15–N17 的测试在 v4.1 基线中实际存在并随 canonical 80 运行通过；本件不新增测试，也不改 `test_m3.py`。

## 3. 唯一一次 80/80 封板证据运行

| 字段 | 值 |
|---|---|
| command | `cd <v4.1>/snapshot && python3 a2a_vec/tests/run_tests.py` |
| timestamp (UTC) | `2026-12-04T01:41:11Z` |
| result | `Ran 80 tests in 0.117s` / `OK` |
| exit_code | `0` |
| stdout 原文 | `evidence/M4_BASELINE_80_ONCE.log` |
| log sha256 | `4b0b9220af43e2bc8041fc70d79e1cc662da694d7c90892fb8aea981ba7ee365` |
| exit code file shas | `M4_BASELINE_80_ONCE.exit_code` = `9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa`；`M4_BASELINE_80_ONCE.log.sha256` = `70567cc3ee5a5333a98c3cda93d0de62626f64307c0c9bdd5ff250e55c35c6fe` |

该运行在 **v4.1 快照源码**上执行，确保“80 条基线”不被 v5 新增的 HG-4 测试混入；v5 的 `84/84` 是 80 + 4，单独留证。M3 的 `71/71` 历史证据保留在 `c1/M3_RESULT.log`，不改。

## 4. 状态

`C1_MAPPING = COMPLETE_BY_SUPPLEMENT`（13/13、24/24、N1–N17 17/17）。
不声明任务卡原件已改；不改写历史封板回执；不把 `71/71` 的 M3 证据替换成 80。
