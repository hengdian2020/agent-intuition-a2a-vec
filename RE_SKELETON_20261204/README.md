# `[HE-RESKELETON-20261204]` / `[HE-RESKELETON-R2-20261204]`

- 状态：**V3 约定数值各异化完成；三张新卡已写入；2.3–2.6 未开始。**
- V2 保留留证：`CONVENTIONS_V2.md`、`CONTRACT_COVERAGE.csv`、`CONTRACT_SELFCHECK.json` 未覆盖。
- 旧 `CARRIER_STEP1_M4BUDGET_20261204/repo_skeleton/CONVENTIONS.md` 未改：
  `7fb220afbfac7b14518427a71915d77b2d26e5eb28e43bf8e385956ed04dbb7d`

## 当前权威文件

| 路径 | 内容 |
|---|---|
| `CONVENTIONS_V3.md` | 3 条契约；`RC-02` 三题 K/M/T/S 各异 |
| `CONTRACT_COVERAGE_V3.csv` | V3 机器可读映射 |
| `CONTRACT_COVERAGE_V3.md` | V3 人读映射 |
| `CONTRACT_SELFCHECK_V3.json` | 生成器自检，含 `r_c_numbers_unique_per_contract` |
| `CONTRACT_SELFCHECK_V3_INDEPENDENT.json` | 从 V3 CSV 独立复算 |
| `candidate_pattern_cards/PC-01R_odd_stamp_ceiling.md` | RC-01 新卡 + 区分点收窄 |
| `candidate_pattern_cards/PC-02R_modslot_pair.md` | RC-02 新卡 + 四区分点 |
| `candidate_pattern_cards/PC-03R_reverse_quota.md` | RC-03 新卡 + 三区分点 |
| `receipts/STEP2_RECEIPT.md` | 4.1＋4.2 单独回执 |
| `RETRIEVAL_QUERIES_V2.md` | 审计方检索式清单（外部提供，未改） |

## 复算

```bash
cd RE_SKELETON_20261204
PYTHONUTF8=1 python3 scripts/build_step2.py
PYTHONUTF8=1 python3 scripts/check_v3.py
```

## 未做

- 2.3 题面/断言重做、2.4 之外的三卡题面、2.5 变异探针、2.6 B 臂重跑。
- 未跑 B/C 臂，未建 `pattern_lib/`，未碰正式题库/holdout/candidate/golden_v22/生产台账/`RUN.lock`。
