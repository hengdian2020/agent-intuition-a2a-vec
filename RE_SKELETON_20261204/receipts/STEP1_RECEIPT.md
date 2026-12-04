# `[HE-RESKELETON-20261204]` Step 1 回执

- 时间：2026-12-04
- 状态：**2.1＋2.2 完成；2.3–2.6 未开始。**
- 范围：换骨架路线的新约定与覆盖映射；不改旧文件、不写卡、不改题面/测试、不跑 B 臂。
- 旧 `CONVENTIONS.md` 未改：`CARRIER_STEP1_M4BUDGET_20261204/repo_skeleton/CONVENTIONS.md`
- 旧文件 sha256：`7fb220afbfac7b14518427a71915d77b2d26e5eb28e43bf8e385956ed04dbb7d`

## 1. 产物与 sha256

| 路径 | 字节 | sha256 |
|---|---:|---|
| `CONVENTIONS_V2.md` | 10349 | `dcd3bb0be9e26929a8ad984399c6f22e8bebd760f7caa0ab70ea2191b0d80601` |
| `CONTRACT_COVERAGE.csv` | 6265 | `faa4f4a078a4c64bd0f91402d73afd878aef4b41fe046cc253d2d4c67ea37206` |
| `CONTRACT_COVERAGE.md` | 3204 | `41d6311924bbe03a0f4730d87c4706db9e3c16afc499397177dce42302decc0e` |
| `CONTRACT_SELFCHECK.json` | 1752 | `f9670ffd6cfab4e2d0f7d802008d64791c6030806131634121efc58e286ddfca` |
| `scripts/build_step1.py` | 21481 | `3ada9f0e565f58d5ce580fbb875cc5fcf1c31e00d6d016219f7b9b33df0eb7e7` |
| `evidence/STEP1_CHECK.stdout` | 629 | `ebd0f3576a852a02c4b96417d0bc0748a79ac7f231d3728ec62ab6d30ac0954b` |
| `README.md` | 1237 | `f4265fc49c8f26697b619dd3665dbede3583dd76baf07a347b7ed7d346ee3d85` |

## 2. 关键 stdout 原文

```text
RC-01: coverage=3 questions=Q01,Q03,Q07 unique(tables/fields/codes/signatures)=True/True/True/True
RC-02: coverage=3 questions=Q02,Q05,Q08 unique(tables/fields/codes/signatures)=True/True/True/True
RC-03: coverage=3 questions=Q04,Q06,Q07 unique(tables/fields/codes/signatures)=True/True/True/True
covered=Q01,Q02,Q03,Q04,Q05,Q06,Q07,Q08
R_a_all_contracts_ge_3=True
R_c_all_name_sets_unique=True
coverage_ge_5=True
coverage_all_8=True
min_3_components_each=True
all_true=True
```

## 3. R-a / R-c 自检

| 契约 | 覆盖 | 表名唯一 | 字段集唯一 | 错误码集唯一 | 去数字名称签名唯一 |
|:--|:--|:--|:--|:--|:--|
| `RC-01` | Q01/Q03/Q07 | PASS | PASS | PASS | PASS |
| `RC-02` | Q02/Q05/Q08 | PASS | PASS | PASS | PASS |
| `RC-03` | Q04/Q06/Q07 | PASS | PASS | PASS | PASS |

- 覆盖：8/8 题；`Q07` 同时承载 `RC-01` 与 `RC-03`，其余 7 题各 1 条。
- 每条载体至少 3 个专有成分；实际最少 7 个（表名 + 字段 + 错误码）。
- 同一契约的 3 个载体表名、字段集、错误码集均不同；去数字后名称签名也不同，排除“只改数字”。

## 4. 契约摘要

| 契约 | 拟用卡 | 形状摘要 | 覆盖 |
|:--|:--|:--|:--|
| `RC-01` | `PC-01R` | 奇数戳上限先检 · 重复复用 | Q01/Q03/Q07 |
| `RC-02` | `PC-02R` | 先主后次双版本 · 模槽校验 | Q02/Q05/Q08 |
| `RC-03` | `PC-03R` | 倒序配额票面 · 状态后置 | Q04/Q06/Q07 |

## 5. 未完成项

| 项 | 状态 | 原因 |
|---|---|---|
| 2.3 双检索式清单 | 未开始 | 按派工顺序，待 2.1/2.2 审计通过后再做 |
| 2.3 自检检索结果 | 未填 | 不替审计方预填；R-b 由审计方独立双检索 |
| 2.4 三卡骨架替换说明 | 未开始 | 同上 |
| 2.5 变异探针与断言改造 | 未开始 | 同上 |
| 2.6 B 臂重跑 | 未开始 | 同上；未跑模型 |
| C 臂 / 正式题库 / `pattern_lib/` | 未触碰 | 边界 |

## 6. 边界核对

- 未修改旧 `CONVENTIONS.md`。
- 未修改 `CARRIER_STEP1_M4BUDGET_20261204` 下的任何文件。
- 未建 `pattern_lib/`。
- 未改题面、`tests/`、`harness/`。
- 未跑 B 臂或 C 臂。
- 未碰 holdout / candidate / golden_v22 / 生产台账 / `eval/RUN.lock` / A2A-VEC v5 冻结件。
