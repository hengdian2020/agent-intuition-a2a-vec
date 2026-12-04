# `[HE-RESKELETON-R2-20261204]` 4.1＋4.2 回执

- 时间：2026-12-04
- 状态：**4.1 采用方案 A；4.2 三张新卡已写入；2.3–2.6 未开始。**
- 审计判定依据：`math_exp/换骨架双检索判定_RC01_RC02_RC03_20261204.md`
- 检索式清单：`RE_SKELETON_20261204/RETRIEVAL_QUERIES_V2.md`（审计方文件，未改）
- append-only：`CONVENTIONS_V2.md`、旧 `CONTRACT_COVERAGE.csv`、旧 `CONTRACT_SELFCHECK.json` 原样保留；V3 另存。

## 1. 4.1 决定与修订

**采用方案 A。** `RC-02` 三题数值串改为：

| 题 | K | M | T | S | 新数值串 |
|---|---:|---:|---:|---:|---|
| Q02 | 13 | 7 | 2 | 3 | `K=13; M=7; T=2; S=3; slot=(major*K+minor)%M; expected=(try*S)%M` |
| Q05 | 17 | 9 | 2 | 5 | `K=17; M=9; T=2; S=5; slot=(major*K+minor)%M; expected=(try*S)%M` |
| Q08 | 11 | 5 | 3 | 7 | `K=11; M=5; T=3; S=7; slot=(major*K+minor)%M; expected=(try*S)%M` |

- 三题的 `K/M/T/S` 均不同；不是只改表名或只改数字。
- `slot` 仍为主/次版本线性组合取模；`try>T` 漂移校验仍成立。
- 已补 `r_c_numbers_unique_per_contract`：生成器 JSON 与独立 CSV 复算均为 `True`。
- 可构造边界：
  - Q02 零槽 `(1,1)`；漂移 `(1,2), try=3`。
  - Q05 零槽 `(1,1)`；漂移 `(1,2), try=3`。
  - Q08 零槽 `(1,4)`；漂移 `(1,0), try=4`。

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
r_c_numbers_unique_per_contract=True
all_true=True
```

独立复算（从 `CONTRACT_COVERAGE_V3.csv` 重读）：

```text
RC-02: coverage=3 questions=Q02,Q05,Q08
  unique(tables/fields/codes/signatures/numbers)=True/True/True/True/True
  numbers: K=13; M=7; T=2; S=3; ...
  numbers: K=17; M=9; T=2; S=5; ...
  numbers: K=11; M=5; T=3; S=7; ...
R_a_ge_3=True
R_c_names=True
r_c_numbers_unique_per_contract=True
coverage_ge_5=True
coverage_all_8=True
all_true=True
```

## 3. 4.2 三张新卡

| 卡 | 契约 | 覆盖 | 写入的区分点收窄 |
|---|---|---|---|
| `candidate_pattern_cards/PC-01R_odd_stamp_ceiling.md` | `RC-01` | Q01/Q03/Q07 | 只保留：上限先于查重、奇数戳 `2*(c+1)+1`、三类错误码分立；不再以幂等去重/重试上限/单调序列号为区分点 |
| `candidate_pattern_cards/PC-02R_modslot_pair.md` | `RC-02` | Q02/Q05/Q08 | 只保留：槽算术 K/M、零槽拒绝、`try>T` 双算式漂移、轴序错误码；明确“不把先主后次当区分点” |
| `candidate_pattern_cards/PC-03R_reverse_quota.md` | `RC-03` | Q04/Q06/Q07 | 只保留：倒序槽 `2*(limit-n)-1`、配额超限 `mark=0` 且状态不变、顺序颠倒专门错误码＋回滚；明确不把配额前置/普通事务回滚当区分点 |

每张卡均含：

- “不得当区分点”与“只能当区分点”两段；
- 每个允许区分点对应 `A1/A2/A3-D*` 断言编号；
- 按 Q01–Q08 载体列出输入、精确错误码、写入/不写状态；
- 多步性自证与“不属于正式题面/`pattern_lib`”声明。

## 4. 产物 sha256

| 路径 | 字节 | sha256 |
|---|---:|---|
| `CONVENTIONS_V3.md` | 10775 | `f56749e27ac2e069ea412c874a92d97459964434a1486bfda7b165c6f201593e` |
| `CONTRACT_COVERAGE_V3.csv` | 6424 | `22fb14eb52484f16de66ffb408110881917e72dc82945a37a16c835c1e7609d4` |
| `CONTRACT_COVERAGE_V3.md` | 3243 | `3adccc6237fed68112733aaff9ca2766fc9a3c922402069faa115a5cc10bcadd` |
| `CONTRACT_SELFCHECK_V3.json` | 1887 | `faea3308b14c709ca960a21a2c9fc1ed1048baf082100ca1a1235cc19d094c25` |
| `CONTRACT_SELFCHECK_V3_INDEPENDENT.json` | 1904 | `e371cbd754b4444b8767f3000d597181676ec059329b3e615baf51b50bde0552` |
| `scripts/build_step2.py` | 22209 | `24b2caf3582d86cae6c31958656cfc95d259eec5a3ff0c1f70cdf38108c6afbf` |
| `scripts/check_v3.py` | 3167 | `10716b6853d503a90ce947aac8540ea7217750af60caf76a7be517186b5e2b14` |
| `evidence/STEP2_CHECK.stdout` | 675 | `02e26ed4786bf3652b778730af1c520fff04485e7327579a7569df065353e2b3` |
| `evidence/STEP2_V3_INDEPENDENT.stdout` | 1061 | `97c7e43011a9b14e502d034235a02583a23b3a8780e14b1552f8fddd0ed7355e` |
| `candidate_pattern_cards/PC-01R_odd_stamp_ceiling.md` | 5544 | `373bf1f93d29a3204b5726c03c049dd69e2a79ff1b53bd09228a011e8339b014` |
| `candidate_pattern_cards/PC-02R_modslot_pair.md` | 6452 | `fee2fde64add27632a02cef65865d095f5f5ce65d367ae4aa0facbbbed92f1fd` |
| `candidate_pattern_cards/PC-03R_reverse_quota.md` | 5470 | `047b4cc50153848b9a9c629b0139dd238e8e2e028d8247fa4bb2833b767746dc` |
| `README.md` | 1557 | `7d487985a9d41fc330028a9ab1e946ee4ad8a2f82d7818deefc3820dbd2864b2` |

旧文件保留（未覆盖）：

| 路径 | sha256 |
|---|---|
| `CONVENTIONS_V2.md` | `dcd3bb0be9e26929a8ad984399c6f22e8bebd760f7caa0ab70ea2191b0d80601` |
| `CONTRACT_COVERAGE.csv` | `faa4f4a078a4c64bd0f91402d73afd878aef4b41fe046cc253d2d4c67ea37206` |
| `CONTRACT_SELFCHECK.json` | `f9670ffd6cfab4e2d0f7d802008d64791c6030806131634121efc58e286ddfca` |
| 旧 `repo_skeleton/CONVENTIONS.md` | `7fb220afbfac7b14518427a71915d77b2d26e5eb28e43bf8e385956ed04dbb7d` |

## 5. 未完成项

| 项 | 状态 | 原因 |
|---|---|---|
| 2.3 题面/断言重做 | 未开始 | 本次只做 4.1/4.2，等回执通过 |
| 2.5 变异探针 | 未开始 | 同上 |
| 2.6 B 臂重跑 | 未开始 | 同上；未调用模型 |
| C 臂 / 正式题库 / `pattern_lib/` | 未触碰 | 边界 |

## 6. 边界核对

- 未修改 `CONVENTIONS_V2.md`；V3 为新文件。
- 未修改旧 `CARRIER_STEP1_M4BUDGET_20261204` 下任何文件。
- 未改题面、`tests/`、`harness/`。
- 未跑 B 臂/C 臂；未建 `pattern_lib/`。
- 未碰 holdout / candidate / golden_v22 / 生产台账 / `eval/RUN.lock` / A2A-VEC v5 冻结件。
