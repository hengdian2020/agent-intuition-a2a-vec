# QODER_VERDICT_RC2 · A2A-VEC M4a v1.0-rc2 复审裁决

- 裁决方：Qoder（独立第三方 Gatekeeper，只读）
- 日期：2026-12-10
- 复审对象：`orchestration/qoder_audit_pkg_m4a_rc2/`（任务卡/覆盖矩阵 v1.0-rc2、交付说明、manifest；SCNet 3 提交 `78b2054`/`47c7c33`/`71c7588`）
- 范围：仅核回炉条目 R1–R4 + 回归 5 项 + 闸门字段；不重审首轮已 PASS 项
- 独立性声明：全部核查由 Qoder 在项目根独立实跑；`M4a_v1.0-rc2_审计方复核意见_20261210.md` 在自查全部完成**之后**才打开对照，未采信其结论作为判定依据。

---

## 最终裁决：**APPROVED** ✅

R1–R4 逐条实测通过；回归 5 项全绿；manifest 9/9 哈希相符；闸门字段三个 `false` 正确；生产边界未破。
**本裁决不是 C1 签认。何工签批锁死 v1.0 前，闸门保持关闭，T2-2 不得启动正式跑批。**

---

## 一、必核项逐条对照表（文件:行号）

### R1｜任务卡本地独立映射表 + 三元组 —— ✅ PASS

| 核查点 | 证据（文件:行号） | 实测 |
|:--|:--|:--|
| §4.1.1 独立四列映射表本地落盘 | 任务卡 `:124–131` | A1↔RC-01 Q01/Q03/Q07=9 / A2↔RC-02 Q02/Q05/Q08=12 / A3↔RC-03 Q04/Q06/Q07=9 / 合计 30，与 TSV 实测分布逐一吻合（见机械核查①及 contract×question 分布） |
| 三元组 `(contract, assertion, question)` | 任务卡 `:135`；覆盖矩阵 `:57` | 两处书写顺序一致；TSV 物理列序 `question/contract/assertion/method` 澄清在案，源文件未改（sha 相符） |
| A1/D1 跨题复用 3 次非重复 | 任务卡 `:136` | TSV 实测 `test_A1_D1_Q01 / test_A1_D1_Q03 / test_A1_D1_Q07` 恰 3 次 |
| 不得二元组去重成 10 条 | 任务卡 `:137`；覆盖矩阵 `:58` | 实测二元组模式数=10、三元组 30/30 唯一、method 30/30 唯一 |
| Q07 六条不是 A4 | 任务卡 `:137`；覆盖矩阵 `:59–60` | TSV 实测 Q07 = A1 D1–D3 + A3 D1–D3 共 6 条，无 A4 |

### R2 / R3·ScopeRef / R3·§8｜三处追认改动逐条披露 —— ✅ PASS

| 核查点 | 证据（文件:行号） | 实测 |
|:--|:--|:--|
| 逐条披露表（3 行：位置/实际改动/理由） | 交付说明 `:36–42` | ①覆盖矩阵 §5 N-B5-05 预期列→`ANCHOR_GRANULARITY_MISMATCH`（覆盖矩阵 `:119` 实文相符）；②ScopeRef 新增 `assertion_ids`（任务卡 `:42–43` 实文相符）；③签认行版本/日期同步 |
| 何工书面追认 | 交付说明 `:44` | 「经何工 2026-12-09 17:13 书面追认纳入 v1.0-rc2」 |
| 「负例预注册清单开工前冻结」单次例外 | 交付说明 `:46` | 明示单次例外、不构成先例、rc2 不再改动其余负例预期；覆盖矩阵 `:97–121` 其余 18 条负例预期与首轮一致 |
| 备注（不阻断） | 任务卡 `:185`、`:195` | 披露表第 3 项记录的是 rc1 改动（12-04→12-05）；rc2 签认行再同步为「提交 v1.0-rc2 审阅 / 2026-12-09」，属版本记录在案的同类版本同步，无语义变更，判定被披露理由覆盖 |

### R3·§5｜恢复 v0.9 原句（不追认、回退） —— ✅ PASS（逐字节）

| 项 | 内容 |
|:--|:--|
| 包内任务卡 `:150` | `C1–C6 任一未闭合，M4a 不开工；T2-2 可以写代码，但不得启动任何正式 A/B/C 跑批。` |
| 工作树任务卡 `:150` | 同上 |
| `git 617b901:A2A-VEC/M4a_任务卡_20261204.md` 第 124 行 | 同上 |

`cmp` 逐字节比对：**包内==617b901:124、工作树==617b901:124 均一致**；行 sha256 三方同为 `277984c5f826c1222646ca574e647babf9ef80c99f40e053c4e4576cd0f91619`。「T2-2 可以写代码」未删改；RC1 口径注记已移除（`git show 78b2054` diff 确认整句替换）。

### R4｜RC-02 Q08 五码 + 措辞收紧 —— ✅ PASS

| 核查点 | 证据（文件:行号） | 实测 |
|:--|:--|:--|
| Q08 五码含 `=E_*` 后缀 | 覆盖矩阵 `:90` RC-02 行第三载体列 | `SchemaMajor_8123=E_MAJOR / SchemaMinor_8124=E_MINOR / SchemaZero_8125=E_ZERO / SchemaDrift_8126=E_DRIFT / SchemaAxis_8127=E_AXIS`，与 `CONTRACT_COVERAGE_V3.csv` Q08 行 `error_codes` 列逐字一致（实测 grep）。注：`78b2054` 初版无后缀，`71c7588` 补齐，最终态正确 |
| `:95` 收紧为「非缺断言」 | 覆盖矩阵 `:95` | 「两层口径差异，**非缺断言**；是否增补由 T2-5 另行评审」 |

### 闸门字段 —— ✅ PASS

manifest `:5–7`：`final_v1_0=false`、`c1_signed=false`、`hard_rule_created=false`。

### manifest 哈希 9/9 —— ✅ PASS（Qoder 独立实算）

| 文件 | manifest sha256 | 实算 | 判定 |
|:--|:--|:--|:--|
| M4a_任务卡_20261204.md | `8701af3f…fcd79dfa` | 包内=工作树=`8701af3f4ee01ea3fd8408880ad2f4e22673ef42b58eccd199fabdb9fcd79dfa` | ✅ |
| M4a_覆盖矩阵_20261204.md | `30091ab7…d13ffe14a` | 包内=工作树=`30091ab79352fe5e8a7d42690e79ddb2fce2fa45bef293700f36372d13ffe14a` | ✅ |
| M4a_交付说明_v1.0-rc2_20261209.md | `7da38c2d…b7b373c68a0e0c2b155ea` | 包内=工作树=`7da38c2d690fd530a21d0a034bf94f4d9ba694f86da37b373c68a0e0c2b155ea` | ✅ |
| CONTRACT_COVERAGE_V3.csv | `22fb14eb…` | `22fb14eb52484f16de66ffb408110881917e72dc82945a37a16c835c1e7609d4` | ✅ |
| ASSERTION_INDEX.tsv | `c8b61733…` | `c8b6173307cc2b7e759741fd0ff2a76d41ce2be7443dd07758462c5d6084ddbc` | ✅ |
| GATE_SUMMARY.tsv | `8983cc20…` | `8983cc20622a01ab06bcb97d1300919498d68ab19ba41a03e058e9a82e13f663` | ✅ |
| PC-01R_odd_stamp_ceiling.md | `373bf1f9…` | `373bf1f93d29a3204b5726c03c049dd69e2a79ff1b53bd09228a011e8339b014` | ✅ |
| PC-02R_modslot_pair.md | `fee2fde6…` | `fee2fde64add27632a02cef65865d095f5f5ce65d367ae4aa0facbbbed92f1fd` | ✅ |
| PC-03R_reverse_quota.md | `047b4cc5…` | `047b4cc50153848b9a9c629b0139dd238e8e2e028d8247fa4bb2833b767746dc` | ✅ |

（PC 卡实际路径为 `RE_SKELETON_20261204/candidate_pattern_cards/`；包内 4 件与工作树 `cmp` 全等。）

---

## 二、回归 5 项机械核查（Qoder 于项目根实跑，真实输出）

### ① 断言分布（期望 A1:9 / A2:12 / A3:9）

```
$ awk -F'\t' 'NR>1{c[$2]++} END{for(k in c) print k, c[k]}' RE_SKELETON_20261204/R3/evidence/ASSERTION_INDEX.tsv
A1 9
A2 12
A3 9
```

补充实测（contract×question）：`A1 Q01 3 / A1 Q03 3 / A1 Q07 3 / A2 Q02 4 / A2 Q05 4 / A2 Q08 4 / A3 Q04 3 / A3 Q06 3 / A3 Q07 3`；二元组模式数 `10`；method 唯一数 `30`；TSV 总行数 `31`（含表头）。✅

### ② 三元组唯一性（期望无输出）

```
$ awk -F'\t' 'NR>1{print $2"/"$3"/"$1}' RE_SKELETON_20261204/R3/evidence/ASSERTION_INDEX.tsv | sort | uniq -d
（无输出）
```
✅ 零重复。

### ③ SHA 基线 --verify

```
$ python3 gen_manifest_sha256.py --verify MANIFEST_SHA256_20261204.txt
清单条目：2081
内容不一致：0
mode 不一致：0
缺失文件：0

RUN.lock mode：清单=444 ✔

=== 复算结论：100% 一致 ===
```

✅。说明：交付说明/前置复核记录的是交付时点 **2079** 条；其后 `5722aff`/`649f478` 按「提交后刷新基线」纪律合法刷新至 2080/2081 条。当前基线复算 100% 一致，属基线正常演进，非证据被改（6 证据源 sha 与 manifest 逐一相符，见上表）。

### ④ 硬矛盾 2 零残留（期望全 0）

```
$ grep -c "Lean\|Mathlib\|P1" A2A-VEC/M4a_任务卡_20261204.md A2A-VEC/M4a_覆盖矩阵_20261204.md
A2A-VEC/M4a_任务卡_20261204.md:0
A2A-VEC/M4a_覆盖矩阵_20261204.md:0
```

加严大小写不敏感 `grep -ic "lean\|mathlib\|P1"` 亦为 `0/0`。「假锚」出现处（任务卡 `:103,:107`；覆盖矩阵 `:6,:17,:83`）全部为 B5 fail-closed 机制语境。✅

### ⑤ hard_rule/ 未创建（期望 Not Found）

```
$ ls a2a_vec/hard_rule/
ls: a2a_vec/hard_rule/: No such file or directory
```
✅。

---

## 三、生产边界抽验（Qoder 独立实算）

| 项 | 实测 | 判定 |
|:--|:--|:--|
| 生产台账 `agent_sop/logs/skill_events.jsonl` | sha256 `245d48b9c4b68b93f60bcce7afbcc500f9315bf4aaf07902d0c68bb356b5a671`，4 行，与 `EPG_DEV_PILOT_20261203/evidence/before/after_prod_shas.txt` 钉死值一致 | ✅ 未变 |
| `eval/RUN.lock`（agent_sop） | sha256 `889007324f171b89d17e3612c839377c384f4d67026f264f7c453020bc921768`，mode `444` | ✅ 未变 |
| 提交链 | `78b2054`（正文，仅任务卡+覆盖矩阵）→ `47c7c33`（交付说明+manifest+基线）→ `71c7588`（R4 补码+manifest+基线），作者均 `SCNet <scnet@local>`，改动范围未越允许清单 | ✅ |
| 工作树 | `git status --porcelain` 无输出（clean） | ✅ |
| 首轮 PASS 项回归 | 2.1 CSV 语境（任务卡 `:114`、覆盖矩阵 `:65,:83` 均为「不提供断言编号/契约路径层」）；2.2 取数路径（覆盖矩阵 `:64–76`）；2.4 两层口径（覆盖矩阵 `:78–95`）均未被改坏 | ✅ |

---

## 四、非阻断观察项（不影响裁决，报何工）

1. **manifest 提交链不完整**（独立确认，与审计方观察一致）：`commit.main` 仅 `78b2054`，未列 `47c7c33`/`71c7588`。三提交均在 git 历史、作者一致、内容与 manifest 哈希自洽，机械核查不依赖该字段。建议最终签批件记录完整三提交号，或由 SCNet 补 `commit.chain` 字段。
2. **基线条数口径**：交付说明写 2079 条（交付时点属实），当前基线 2081 条（后续合法刷新）。建议签批件以「复审时点 2081 条、复算 100% 一致」为准，避免口径混淆。

---

## 五、与审计方前置结论对照（自查完成后打开）

WorkBuddy 前置复核结论（R1–R4 PASS、5 项全绿、9/9 哈希、闸门三 false、1 处提交链观察项）与 Qoder 独立实测**一致**；唯基线条数因其复核时点为 2079、本次复审时点为 2081（见观察项 2），非矛盾。

---

## 六、裁决与流转

- **裁决：APPROVED**（必核项 R1/R2/R3·ScopeRef/R3·§8/R3·§5/R4 全部通过；回归 5 项全绿；闸门字段正确）。
- 回炉条目：无。
- 流转：本回执 → 何工签批。何工锁死 v1.0 并签认 C1 前，`a2a_vec/hard_rule/` 不得创建、T2-2 不得启动正式 A/B/C 跑批（任务卡 `:150` 原句约束持续有效）。

**Qoder 边界声明**：本次复审全程只读；仅写入本回执文件（及 `/tmp` 下 3 个逐字节比对临时文件）；未修改任务卡/覆盖矩阵/交付说明/manifest/任何证据源；未创建 `a2a_vec/hard_rule/`；未触碰生产台账、`eval/RUN.lock`、正式题库/holdout/candidate/golden_v22、v5 冻结件（生产台账与 RUN.lock 仅做只读哈希抽验）。