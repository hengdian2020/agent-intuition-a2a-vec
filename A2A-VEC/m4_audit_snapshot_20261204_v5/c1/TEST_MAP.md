# M3 C1 13↔24 映射（快照补充件）

> 性质：只读快照补充映射，不修改 `a2a_vec/m3/M3_TASK_CARD.md` 原封板件。
> 事实：任务卡原件只引用 22/24 测试；本件补入 `test_explore_record_cannot_claim_bypass`（→第 6 条）与 `test_baseline_incomplete_refused`（→第 13 条）。
> 状态：映射完成；v2 快照已按 `RUN_RECORD.md` 的 canonical 命令重跑 71 测试（rc=0）。

## 13 条条文

| # | 条文 | 实现 | 测试（可多重覆盖） |
|---:|---|---|---|
| 1 | §2.2 效能增益 | `metrics.py::_metrics_for` | `test_seven_metrics_layered`、`test_zero_denominator_returns_none` |
| 2 | §2.2 决策保真 | `metrics.py::_metrics_for` | `test_regret_definition`、`test_seven_metrics_layered` |
| 3 | §2.2 边界校准 | `metrics.py::_metrics_for` | `test_ece_bins_configurable`、`test_seven_metrics_layered` |
| 4 | §2.2 冲突防御 | `metrics.py::_metrics_for` | `test_seven_metrics_layered` |
| 5 | E12 分层计算 | `metrics.py::_metrics_for` | `test_seven_metrics_layered` |
| 6 | E12 禁探索脏包 | `metrics.py::_explore_violation` | `test_refuses_explore_from_ineligible_packet`、`test_non_strict_marks_contamination`、`test_explore_record_cannot_claim_bypass` |
| 7 | E12 可复现 | `shadow_audit.py::ShadowAuditor` | `test_shadow_rate_reproducible_evidence`、`test_p_shadow_configurable` |
| 8 | §2.2 影抽样边界 | `shadow_audit.py::ShadowAuditor` | `test_frozen_unverified_expired_never_sampled`、`test_review_requires_sampled_request` |
| 9 | §2.2 双盲一致 | `shadow_audit.py::record_review` | `test_agreement_does_not_raise_conf_or_refresh_time` |
| 10 | E6 / E6-a 冲突闭环 | `shadow_audit.py + router.py` | `test_conflict_penalty_and_radius_tightening` |
| 11 | E6-a 幂等 | `contradict.py + shadow_audit.py` | `test_conflict_replay_is_idempotent` |
| 12 | Qoder R2 防毕业门 | `metrics.py::compute_metrics` | `test_r2_synthetic_forces_ineligible`、`test_r2_insufficient_samples`、`test_r2_no_quality_threshold_hardcoded` |
| 13 | Qoder R1 sha 实算 | `integrity.py` | `test_real_dependencies_verify`、`test_tampered_calibration_copy_rejected`、`test_missing_dependency_fail_closed`、`test_empty_manifest_refused`、`test_baseline_registered_spec_tamper_rejected`、`test_baseline_incomplete_refused`、`test_manifest_must_declare_baseline` |

## 24 条测试逐项反查

| # | 测试 | 主映射条文 |
|---:|---|---:|
| 1 | `test_seven_metrics_layered` | 1 |
| 2 | `test_zero_denominator_returns_none` | 1 |
| 3 | `test_ece_bins_configurable` | 3 |
| 4 | `test_regret_definition` | 2 |
| 5 | `test_refuses_explore_from_ineligible_packet` | 6 |
| 6 | `test_non_strict_marks_contamination` | 6 |
| 7 | `test_r2_synthetic_forces_ineligible` | 12 |
| 8 | `test_r2_insufficient_samples` | 12 |
| 9 | `test_r2_no_quality_threshold_hardcoded` | 12 |
| 10 | `test_explore_record_cannot_claim_bypass` | 6 |
| 11 | `test_shadow_rate_reproducible_evidence` | 7 |
| 12 | `test_frozen_unverified_expired_never_sampled` | 8 |
| 13 | `test_agreement_does_not_raise_conf_or_refresh_time` | 9 |
| 14 | `test_conflict_penalty_and_radius_tightening` | 10 |
| 15 | `test_conflict_replay_is_idempotent` | 11 |
| 16 | `test_review_requires_sampled_request` | 8 |
| 17 | `test_p_shadow_configurable` | 7 |
| 18 | `test_real_dependencies_verify` | 13 |
| 19 | `test_tampered_calibration_copy_rejected` | 13 |
| 20 | `test_missing_dependency_fail_closed` | 13 |
| 21 | `test_empty_manifest_refused` | 13 |
| 22 | `test_baseline_registered_spec_tamper_rejected` | 13 |
| 23 | `test_baseline_incomplete_refused` | 13 |
| 24 | `test_manifest_must_declare_baseline` | 13 |

## 计数

- 条文数：13
- 测试数：24
- 映射覆盖：24/24（唯一测试名）
- 任务卡原件覆盖：22/24（保留原缺口，不以本件冒充已改卡）

## 结论

`C1_MAPPING = COMPLETE_BY_SUPPLEMENT`；若 Qoder 要求“任务卡原件自身 24/24”，则仍为 `C1_CARD_GAP`，需另开修订单，不在本快照内改封板件。


## v2 执行补充（2026-12-03）

- canonical 目录：`m4_audit_snapshot_20261203_v2/snapshot/`
- 命令：`python3 a2a_vec/tests/run_tests.py`
- 结果：`Ran 71 tests ... OK`，独立 `TEST_EXIT_CODE` = `0`
- 证据：`evidence/M3_RESULT.log`、`evidence/TEST_EXIT_CODE`
