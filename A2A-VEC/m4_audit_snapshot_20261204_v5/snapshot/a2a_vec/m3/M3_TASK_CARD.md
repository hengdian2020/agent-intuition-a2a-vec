# M3 任务卡覆盖矩阵（七指标 · 5% Shadow Auditing · sha256 完整性）

> 基线：`a2a_vec_v1_0_2_final.md`（v1.0.2-Final）
> 范围：`a2a_vec/m3/`、`a2a_vec/tests/test_m3.py`；不触碰 `agent_sop/`、`RUN.lock`、`math_exp/`
> 运行时：Python 3.9.6，纯标准库，零第三方依赖；汉明距离沿用 `bin(x).count("1")`

## 一、条文追溯

| # | 条文 | 实现 | 验收口径 | 测试 |
|---|---|---|---|---|
| 1 | §2.2 效能增益 | `metrics.py::_metrics_for` 计算 `IHR = N_bypass / N_total`、`TCR = 1 - Σhybrid / Σsys2` | 分层输出；分母 0 → `None`，禁止填 0/1 | `test_seven_metrics_layered`、`test_zero_denominator_returns_none` |
| 2 | §2.2 决策保真 | `IA = N_correct_bypass / N_bypass`；`Regret = P(S1错 ∧ S2对)`，仅统计 S1/S2 标签齐全的记录 | 与 S1 bypass 集合对齐；无样本 → `None` | `test_regret_definition`、`test_seven_metrics_layered` |
| 3 | §2.2 边界校准 | `ECE` 按 `M` 等宽桶加权（默认 10，可配 `ece_bins`）；`OOD-IR = N_ood_intercepted / N_ood` | 空桶跳过；`n=0` → `None` | `test_ece_bins_configurable`、`test_seven_metrics_layered` |
| 4 | §2.2 冲突防御 | `ICR = N_caught_by_lsh / N_actual_contradictions`；附 `P95_LATENCY_REDUCTION = 1 - p95_hybrid / p95_sys2` | 仅以真实冲突为分母；P95 用 nearest-rank | `test_seven_metrics_layered` |
| 5 | E12 分层计算 | 所有指标按 `exploit` / `explore` / `overall` 三层输出 `strata`，并保留总览 `metrics` | 三层均存在；层内 `n` 可核查 | `test_seven_metrics_layered` |
| 6 | E12 禁探索脏包 | `_explore_violation()`：explore 记录必须携带 `state_eff >= 2`、`ACTIVE`、`conf_eff >= 0.30`、未过期；违规则 `MetricsRefused` 拒算 | 冻结/挂起/未验证/过期/缺溯源均显式拒算，不降级出数 | `test_refuses_explore_from_ineligible_packet` |
| 7 | E12 可复现 | `shadow_audit.py` 注入 `random.Random(seed)`；逐次留证 `request_id, packet_id, p_shadow, rand_val, sampled, mode` | 同 seed 序列逐位一致；默认 `p=0.05` | `test_shadow_rate_reproducible_evidence`、`test_p_shadow_configurable` |
| 8 | §2.2 影抽样边界 | 仅活跃有效 S1 命中包可抽样；不合格包不消耗随机数、`rand_val=None`、`mode=NOT_ELIGIBLE` | 冻结/挂起/未验证/过期包 100 次抽样均为 0 | `test_frozen_unverified_expired_never_sampled` |
| 9 | §2.2 双盲一致 | `record_review()` 一致时只读快照并复核，包 `conf`、`last_verified_at`、`r_lsh` 均不变化 | 禁止借复核抬 `conf` 或刷验证时间 | `test_agreement_does_not_raise_conf_or_refresh_time` |
| 10 | E6 / E6-a 冲突闭环 | 冲突时构造带有效实测锚点（`TOOL_RUN` + 白名单 engine + 绑定 `claim_key`）的高优 `CONTRADICT`，真实调用 `A2AVecRouter.ingest` | Q-B `α=0.5` 作用于 base；`r_lsh = max(2, r_lsh-2)`；输出 before/after | `test_conflict_penalty_and_radius_tightening` |
| 11 | E6-a 幂等 | 同一 `(target, request)` 重放走 `ContradictEngine` 幂等键，返回 `IDEMPOTENT_OK`，不再扣分/收紧 | 二次复核 `conf`、`r_lsh` 不变 | `test_conflict_replay_is_idempotent` |
| 12 | Qoder R2 防毕业门 | `compute_metrics` 不含任何 60%/55%/98.5%/0.03/95% 门槛；只输出 `graduation_eligible` + `blocking_reasons` | 合成、样本不足、分层缺失/污染 → 强制 `False`；质量再差也不由计算器判“毕业” | `test_r2_synthetic_forces_ineligible`、`test_r2_insufficient_samples`、`test_r2_no_quality_threshold_hardcoded` |
| 13 | Qoder R1 sha 实算 | `integrity.py::verify_dependencies` 用 `hashlib.sha256` 实算 `calibration.json`、`BASELINE.lock`、规范文件；`verify_baseline_registry` 复核锁内 `spec_sha256` | 缺失/空清单/路径逃逸/哈希不符 → `IntegrityError` fail-closed | `test_real_dependencies_verify`、`test_tampered_calibration_copy_rejected` |

## 二、七指标分层与零分母规则

| 指标 | 分子 | 分母 | 分母为 0 |
|---|---|---|---|
| IHR | `bypass == True` 的记录数 | 该层全部记录 | `None` |
| TCR | `1 - Σtokens_hybrid / Σtokens_sys2_only` | `Σtokens_sys2_only` | `None` |
| IA | `s1_correct == True` 且 `bypass` | 有 `s1_correct` 标签的 bypass 记录 | `None` |
| Regret | `s1_correct is False and s2_correct is True` | S1/S2 标签齐全的记录 | `None` |
| ECE | `Σ |B_m|/n · |acc(B_m)-conf(B_m)|` | 有 `s1_conf`/`s1_correct` 的记录 | `None` |
| OOD-IR | `ood_intercepted == True` | `ood == True` 的记录 | `None` |
| ICR | `actual_contradiction and lsh_caught` | `actual_contradiction == True` | `None` |
| P95 降幅（附） | `1 - p95_hybrid / p95_sys2` | `p95_sys2 > 0` | `None` |

## 三、负例矩阵

| 编号 | 负例 | 预期 | 测试 |
|---|---|---|---|
| N1 | explore 记录来自 `FROZEN` 包 | `MetricsRefused`，原因 `PACKET_NOT_ACTIVE` | `test_refuses_explore_from_ineligible_packet` |
| N2 | explore 记录来自 `SUSPENDED` 包 | 同上 | 同上 |
| N3 | explore 记录来自过期包 | `PACKET_EXPIRED` 拒算 | 同上 |
| N4 | explore 记录来自 `state_eff=1` 包 | `STATE_LT_2` 拒算 | 同上 |
| N5 | explore 记录 `conf_eff=0.10` | `CONF_BELOW_0.30` 拒算 | 同上 |
| N6 | explore 记录缺包溯源 | `PROVENANCE_MISSING` 拒算 | 同上 |
| N7 | 合成数据 | `graduation_eligible=False` + `SYNTHETIC_DATA` | `test_r2_synthetic_forces_ineligible` |
| N8 | 每层仅 5 条 | `INSUFFICIENT_SAMPLES` 阻断 | `test_r2_insufficient_samples` |
| N9 | 非严格模式混入脏 explore | 剔除、`STRATUM_CONTAMINATION`、仍不可毕业 | `test_non_strict_marks_contamination` |
| N10 | 冻结/挂起/未验证/过期包抽样 | 永不命中（`sampled=False`, `rand_val=None`） | `test_frozen_unverified_expired_never_sampled` |
| N11 | 未抽中却提交复核 | `REVIEW_WITHOUT_SHADOW_SAMPLE` | `test_review_requires_sampled_request` |
| N12 | 冲突重放 | `IDEMPOTENT_OK`，不二次扣分/收紧 | `test_conflict_replay_is_idempotent` |
| N13 | 篡改 `calibration.json` 副本 | `SHA256_MISMATCH` | `test_tampered_calibration_copy_rejected` |
| N14 | 缺失依赖文件 | `MISSING_DEPENDENCY` | `test_missing_dependency_fail_closed` |
| N15 | 空完整性清单 | `MANIFEST_EMPTY` | `test_empty_manifest_refused` |
| N16 | `BASELINE.lock` 内 spec 哈希不符 | `BASELINE_SPEC_SHA256_MISMATCH` | `test_baseline_registered_spec_tamper_rejected` |
| N17 | 清单未登记 `BASELINE.lock` | `BASELINE_LOCK_NOT_DECLARED` | `test_manifest_must_declare_baseline` |

## 四、运行

```bash
cd "/Users/apple/Desktop/Agent直觉培养"
python3 a2a_vec/tests/run_tests.py
```

旧 47 条 + M3 新增 24 条 = 71 条；输出存档 `a2a_vec/M3_RESULT.log`。
