# P1 方案正式废止登记（ABANDONED_BY_HE_GONG）

| 字段 | 值 |
|---|---|
| 文件性质 | append-only 废止登记；不修改任何 SEALED 正文 |
| p1_status | **`ABANDONED_BY_HE_GONG`** |
| 决定人 | 何晓健（何工） |
| 决定时间 | 2026-12-03 23:15（书面批复） |
| 依据登记 | `prereg/OVERLAY-001_REGISTRATION_DRAFT_20261203.md` |
| overlay sha256 | `83edd5e081addf1832e6f324b884ac6f555655f3d334f09bf0363dd3930035d2` |
| 关联 CR | `changelog/CHANGELOG.md` 追加 `CR-20261203-003`；CR-20261203-001 由该条关闭 |
| run_authorized | `false`（废止不是执行授权） |

> 本文件只登记废止与关闭事实，不改 `prereg/PREREG_MAIN_20261203_SEAL_CANDIDATE_v0.5.md`、不改 prompts/verify、不改 FREEZE、不建库、不造新题。后续如需恢复任何一项，须新开预注册/overlay 并经何工书面批准。

## 1. 废止范围

| 项 | 处置 |
|---|---|
| 当前 P1（math_exp Lean 经验复用方案） | **`ABANDONED_BY_HE_GONG`** |
| `lemma_lib/` | **不建**；不得以 Mathlib 现成引理名冒充“从旧题提炼的经验复用” |
| prompts / verify / packet | **不改**；三份 prompt 与 verify 保持现状 |
| FREEZE | **不重冻结、不扩项**；旧 FREEZE 归档保持原样 |
| Lean 新题库 | **不造**；不构造“自带微型理论体系”的新题集 |
| B2–B6 | **全部终止**：不再提引理提取、kernel 探针矩阵、prompts/verify 改造、FREEZE 重钉、全量重跑 |
| `dev_proofs/` 8/8 | **保留作留证**；不删除、不改写、不作为新实验的建库输入 |
| EPG / A2A-VEC | 独立线，不受本废止影响；各自按原授权推进 |

## 2. 事实依据（只列已登记产物）

| 支柱 | 产物 | sha256 |
|---|---|---|
| A · 声明级目标重叠审计 | `audit/DECL_OVERLAP_AUDIT.json` | `83529909c2e83c8e57fdf9727013d16ed7df82b97e41949aeac1b18d6d15f632` |
| B · 证明结构普查 | `audit/PROOF_STRUCTURE_CENSUS.txt` | `75170aa0f1b54afc31a0f54845a7d63993545a267218651c5d5d23e7f1b9d68e` |
| B1 判定 | `audit/B1_DECISION.md` | `40645a2816d46d4cf1d7ded130fb0fe07b687d888daa9dde1914cbd287b08cdf` |
| B1 裁定请求 | `audit/B1_RULING_REQUEST.md` | `ced065c5be1033ff30c39deaaae1ed615d3c8496bab239f0af3bf1cf50f59c67` |
| dev 证明回执 | `dev_proofs/RECEIPT.json` | `ec05f6b52dd77126b3acf8098aea9a2f4b34c24b19c3addf861e80cca62302e8` |

两支柱要点（详见 OVERLAY-001 §1/§3）：

- 声明层：`EXACT_TARGET_OVERLAP=0`、`BRIDGE_OVERLAP=1`（仅 `P01→P09`，经核为 vacuous）、`CONST_LEAK=0`、`NO_MATCH=95`；
- 证明体层：8/8 份 dev 证明的 `have/let/suffices/calc` 计数全为 0，tactic 为单个 `exact`/`rw` 或单常量 term-mode；中间子目标层为空集，可提取内容仅为现成 Mathlib 引理名。

## 3. 唯一允许结论句

> **「C 组无法检验经验复用（构造不可实例化，未执行）」**

本句是正式结论句。**不得**改写为 OVERLAY-001 §4 与 §9.4 所列任何禁用表述；§4/§9.4 的禁用词表具有全局效力，本件不重复抄录以免制造二次传播。

## 4. 归因口径（按 OVERLAY-001 §9.3 限定）

本废止登记的范围**严格限定**为：

> **当前基于 Mathlib 标准库的初等题集过浅、无中间引理层**，因此经验复用操纵在该题集上构造不可实例化。

**明确不作以下外推**：

- 不对外推为「Lean 路线本身不可行」；
- 不对外推为「任何 Lean 题都必然被 Mathlib 覆盖」；
- 不对外推为「任何形式的经验复用无效」——本件登记的是特定题集上的构造不可实例化，假设**未检验**，非证伪；
- 不对外推为「任何形式的提示检索无价值」。

若后续在 Lean 上构造自带微型理论体系（Mathlib 无对应现成引理）的题集，须另开 overlay 重做构造可行性审计，不得引用本废止登记作为该新题集的结论。

## 5. CR-20261203-001 的关闭

| 字段 | 值 |
|---|---|
| CR id | `CR-20261203-001` |
| 原状态 | `OPEN`（等 dev 证明完成 → 建库 → 冻结 → 回填 new sha） |
| 新状态 | **`CLOSED_BY_ABANDONMENT`** |
| 关闭依据 | 何工 2026-12-03 23:15 裁定废止 P1 |
| old baseline sha256 | `b0e9c046274c1a8aef2f2eb02d5522657496c1b5f68ace6433b425670545dd82`（FREEZE v0，CR-001 变更前基线） |
| new sha256 | **`NOT_APPLICABLE_BY_DECISION`** |
| 关闭理由（照写） | 「P1 方案经 B1 双支柱审计判定构造不可实例化，何工裁定废止，故无 new sha 可回填；dev_proofs 8/8 已冻结部分保留作留证」 |

**不得伪造 new sha。** 本件不以任何“新 FREEZE sha”“新 lemma_lib sha”填补 `NOT_APPLICABLE_BY_DECISION`；`dev_proofs/` 只作历史留证保留。

## 6. 变更控制

1. 本文件 append-only：只允许在末尾追加新节；不得改写已登记行。
2. 废止状态不为任何后续工作提供授权；B2–B6 不得因本文件重启。
3. 若何工未来决定恢复 P1，须新开 `OVERLAY-002` / 新预注册并重新审计，不得静默改回。
4. 本文件自身 sha 由旁车登记，禁止在正文内自引用或手填。
