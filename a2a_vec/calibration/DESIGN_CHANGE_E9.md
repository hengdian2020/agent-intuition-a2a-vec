# E9 设计变更登记（Qoder 部分签认后修订）

- 编号：E9-DC-01
- 旧值：schema/EpiHeader 默认 `r_lsh = 10`（**不变**）
- 运行时 profile：`recall = 16`（`default_profile`）；`precision = 10`
- 证据：`calibration.json`、`CALIBRATION_REPORT.md`，seed=20261202，120 正 + 120 负
- 状态：部分签认；默认值变更仍被“人工/自由改写复验”前置门阻断

## 数据结论（与预期相反）
| r | TPR | FPR | 总误判率 |
|---:|---:|---:|---:|
| 10 | 0.3333 | 0.0083 | 0.3375 |
| 15 | 0.8667 | 0.0917 | 0.1125 |
| 16 | 0.8917 | 0.1083 | 0.1083 |

AUC=0.9514，Youden 最优 r=16（J=0.7833）。**10 不是过宽，而是过窄**：结构改写使正例距离 P50=12；放宽到 16 才把漏检压到 10.8%，代价是硬负例误判 10.8%。

## Qoder 修正（已落实）
1. **效度限定**：P50=12 是程序化结构改写的生成器属性；结论只限“对结构改写类正例，10 过窄”，不能外推到人工自由改写。
2. **per-domain provisional**：每域 24 对，15 vs 16 的 Youden 差在噪声内，**per-domain 15/16 拆分暂缓，统一 16**；raw `youden_r` 仅留审计。
3. **矛盾消歧**：schema 默认仍是 10；`calibration.json` 显式 `profiles`，`default_profile=recall` 读 16 是命名 profile 选择，不是把 schema 默认偷改成 16。
4. **默认值变更前置门**：人工/自由改写集（每域每类 ≥30 对）复验完成前，不改 schema 默认。

## 治理四条（合并前强制）
1. `calibration.json` 是唯一数值源；调用方按命名 profile（`recall`/`precision`）取数，调用点禁硬编码；`test_profiles_are_single_numeric_source` 机械拦截。
2. 结果记录 `calibration_used{profile, r_lsh, sha256}`（M2 `run` 已落）。
3. “去重”改名消歧：**候选召回半径**（router 查询） vs **入库自动合并半径**（DEDUP），不再混用“去重”。
4. DEDUP 取 `min(候选召回, 入库合并)`；回归 `min(16,10)=10` 已加（`test_dedup_never_wider_than_min`）。

## 影响面
- `EpiHeader.r_lsh` 默认值：不变（10）。
- `m2/pipeline.py::r_for_domain()`：只读 profile，不再读 global 裸值。
- router 查询半径（候选召回）与 DEDUP 的 min 语义不变。
