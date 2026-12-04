# M4 C2–C4 回执（2026-12-03）

> 范围：`a2a_vec/m3/metrics.py`、`a2a_vec/m3/router_receipt.py`、`a2a_vec/m3/integrity.py`、`a2a_vec/m3/BASELINE_ANCHOR.json`、`a2a_vec/tests/test_m3.py`、`a2a_vec/tests/run_tests.py`。
> 不触碰 `agent_sop/eval/`、`RUN.lock`、`math_exp/`；不调用模型，不读证明体。
> 结论：**C2 / C3 / C4 已闭合**；C5 仍是 `PENDING_QODER`。不声称 M4 全量验收完成。

## 1. 运行总账

| 字段 | 值 |
|---|---|
| command | `cd <repo> && python3 a2a_vec/tests/run_tests.py` |
| tests | 78 |
| result | `Ran 78 tests in 0.127s` / `OK` |
| exit_code | `0`（独立文件） |
| log | `M4_C2_C4_RESULT.log` |
| log_sha256 | `b10d0b72265afd24d05c24f676b988019212163ae07a20976cf475cfb7504f39` |
| exit_file_sha256 | `9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa` |
| test_m3.py_sha256 | `213ec80b2da4154875132e5efa2b33e8431e9e5c2090b57c8faa70e8f29d2344` |

原有 71 条（47 旧 + 24 M3-C1）全部保留；新增 7 条：C2 3 条、C3 1 条、C4 3 条。没有删除或改写 C1 的 24 条断言。

## 2. C2：域/类 30 对门槛与 None 口径

### 2.1 实现

- `EvalRecord` 新增可选 `domain`、`problem_class`；`to_dict()` 保留。
- `compute_metrics()` 新增 `min_samples_per_domain=30`、`min_samples_per_class=30`，输出 `domain_strata` / `class_strata`（每个含 `n` 与七指标）。
- 缺 `domain` / `problem_class` 的记录不伪造 `UNKNOWN` 层：分别计入 `DOMAIN_STRATUM_MISSING:<n>` / `CLASS_STRATUM_MISSING:<n>`，并阻断毕业资格。
- 任一域/类不足 30：`INSUFFICIENT_DOMAIN_SAMPLES:<key>(n<30)` / `INSUFFICIENT_CLASS_SAMPLES:<key>(n<30)`，`graduation_eligible=False`。
- 0 分母口径：`zero_denominator` 显式列出各层为 `None` 的指标；`zero_denominator_policy` 写明 **overall 由 pooled clean records 重算，不是各层平均；层内 None 不填补、不自动传播；只有 overall 的 None 进入阻断**。原有 `ZERO_DENOMINATOR:overall:<key>` 保留。

### 2.2 负例/边界

| 测试 | 断言 |
|---|---|
| `test_r2_domain_class_29_still_blocks` | 单域/单类 29 对，`INSUFFICIENT_DOMAIN_SAMPLES:math(29<30)` + `INSUFFICIENT_CLASS_SAMPLES:algebra(29<30)`，仍 `False` |
| `test_r2_domain_class_30_passes` | 恰好 30 对，域/类子门通过；计算器仍不判质量 |
| `test_domain_class_missing_is_not_imputed` | 缺失不进 `UNKNOWN` 层；`DOMAIN_STRATUM_MISSING:1` / `CLASS_STRATUM_MISSING:1` |
| `test_zero_denominator_returns_none` | 空输入下 `zero_denominator["overall"]` 含 `IHR`，policy 明示 |

### 2.3 条文出处（不挂 E9-DC-01 充数）

- 七指标定义：`a2a_vec_v1_0_2_final.md` §2.2，第 42–49 行；验收口径原文明确“不写死计算器”。
- `exploit`/`explore` 分层：同规范 **E12**，第 138 行“指标分层计算”；`overall` 是 pooled 汇总，不是第三类来源。
- 域码：同规范第 23 行 `domain` 层级领域码；类维度在本补充中作为 `problem_class` 显式 provenance，不冒充规范已有字段。
- **E9-DC-01 只用于说明 30 对是定标默认值变更的前置门，不是 M1 分层来源**；其现有语料仅 5 域 × 24 对（`a2a_vec/calibration/DESIGN_CHANGE_E9.md` 第 20/22 行），本身不满足 30，故不能拿来充作本项的已满足证据。C2 的 30 是 M3 计算器的**样本下限**，不是质量验收阈值；质量判断仍不进入计算器。

## 3. C3：真实 router 机读回执 + 幂等 + DEDUP cap

- 模块：`a2a_vec/m3/router_receipt.py` sha256 `a6c2c78c040d43b5363382b53792b4431edeef4df65ee45e1da569e523d84666`。
- 产物：`C3_ROUTER_RECEIPT.json`，文件 sha256 `7d9f4f3984ca69c6620ac85c3331877fab0ee39aa9dc3892856cfd4ceef3af34`；内部 canonical `receipt_sha256` = `c111b59fac9e0ee5ac99505201ef340968c522e7927f470622b572fb1b6fd7c7`。
- 运行路径是真实 `A2AVecRouter.ingest` + `ShadowAuditor.record_review`，不是只构造 evidence dict：
  - 冲突：`CONTRADICT_DOWNGRADED`，`delta_conf_base=-0.45125`，`delta_r_lsh=-2`；
  - 重放：`IDEMPOTENT_OK`，`delta_conf_base=0`，`delta_r_lsh=0`；
  - 台账链：2 条，`chain_ok=True`；
  - DEDUP cap：`(16,10)->10`、`(10,16)->10`、`(12,12)->12`、`(17,12)->12`，所有 `wider_than_min=False`。
- 测试：`test_real_router_receipt_is_machine_readable`（另断言真实 router 的 `router_dedup_cap`：`r=10/16`、距离 12、`effective=10`、`INGESTED_OK`、未触发 freeze） 重算 internal sha 并核对 `all_checks_ok=True`；既有 `test_conflict_penalty_and_radius_tightening`、`test_conflict_replay_is_idempotent`、`test_dedup_never_wider_than_min` 保留。

## 4. C4：锁外锚 + 篡改锁 + TOCTOU

### 4.1 三层锚

| 层 | 文件/常量 | 作用 |
|---|---|---|
| manifest | `a2a_vec/m3/integrity_manifest.json` sha256 `394176b12da2d9c8861bb4dc04c99e78058e584fff8d78b98c1199ee0d43fe47` | 实算 spec / calibration / lock / anchor |
| 锁外锚 | `a2a_vec/m3/BASELINE_ANCHOR.json` sha256 `474392115d51cdf0372a7ee211b3a4230b21a47ef693665abf86bab0bb0b9a7c` | 钉住锁字节 `lock_sha256=5c4d668f913586e36d23e9c455cea52689714b3f754f32c0bfcaf3611d551ee1` 与 spec 字节 `68094285a1e5071955e4acff5884774e165a9a1cd6743a70b263bc4642797f76` |
| 代码根 | `integrity.py::BASELINE_ANCHOR_SHA256` | 钉住 anchor 文件自身；改 anchor 必须改代码并复算 |

`verify_dependencies()` 默认 `require_anchor=True`；只改锁并同步改 manifest 的锁哈希，仍会因锚中的旧 `lock_sha256` 抛 `BASELINE_LOCK_SHA256_MISMATCH`。只改锚（即使 manifest 同步）在未改代码常量时抛 `BASELINE_ANCHOR_SHA256_MISMATCH`。

### 4.2 TOCTOU

`read_bytes_stable()` 在读取前后比较 `(st_dev, st_ino, st_size, st_mtime_ns)`；变化即 `FILE_CHANGED_DURING_READ`。`verify_dependencies()` 对每个依赖只读一次，并把同一份 BASELINE.lock 字节传给 `verify_baseline_registry(..., lock_bytes=...)`，避免“哈希旧字节、解析新字节”。

### 4.3 测试

| 测试 | 断言 |
|---|---|
| `test_baseline_lock_tamper_detected_by_out_of_lock_anchor` | 改锁并同步改 manifest 锁哈希，仍 `BASELINE_LOCK_SHA256_MISMATCH` |
| `test_baseline_anchor_tamper_rejected` | 改锚后，代码钉住的旧哈希 → `BASELINE_ANCHOR_SHA256_MISMATCH` |
| `test_read_rejects_file_changed_during_read` | 前后 stat 不一致 → `FILE_CHANGED_DURING_READ` |
| `test_real_dependencies_verify` | 实仓 manifest 4 项 + anchor 校验通过，`policy=R1_FAIL_CLOSED` |

## 5. 状态与边界

| 项 | 状态 |
|---|---|
| C2 域/类 30 对 + None 口径 | `CLOSED` |
| C3 真实 router 机读回执 + 幂等 + DEDUP cap | `CLOSED` |
| C4 锁外锚 + 篡改锁 + TOCTOU | `CLOSED` |
| C5 Qoder 首次实物审计 | `PENDING_QODER` |
| M4 全量验收 / Lean 实验 / EPG pilot | 未开始，不由本回执宣布 |

本回执只覆盖 M3 C2–C4 的工程闭合；不修改封板 C1 任务卡，不改 `agent_sop/eval/`，不把 78/78 当成 M4 总体通过。


## 6. 机读证据（本包实算）

| 文件 | sha256 | 内容 |
|---|---|---|
| `C2_THRESHOLD_TRACE.json` | `54b204822017a0d8df2df48445b8ba6298b31fc131d79abf23031cdee9e05467` | 29 对阻断 / 30 对通过 / None 政策 |
| `C3_ROUTER_RECEIPT.json` | `7d9f4f3984ca69c6620ac85c3331877fab0ee39aa9dc3892856cfd4ceef3af34` | 真实 router 冲突、幂等、DEDUP cap |
| `C4_INTEGRITY_TRACE.json` | `72815b993e05fcbee1769c8f4399e30a37163ba458c5cc69ee4061b98159a396` | manifest + 锁外锚实算 |
| `C2_C4_TEST_MAP.md` | `ce70a6bee4dd53a122e011cd0c8b309a25060075fb0da58f9a3b982ed87d858e` | 新增 7 条测试映射 |

> `C3_ROUTER_RECEIPT.json` 内部 `receipt_sha256` 与文件 sha256 不同是正常的：前者是对 canonical body 的哈希，后者是对整份 pretty-print JSON 文件的哈希；两者都可复算。
