# OVERLAY-001 登记草案（append-only）

| 字段 | 值 |
|---|---|
| overlay_id | `OVERLAY-001` |
| schema | `math_exp.overlay_registration/1` |
| status | `DRAFT_PENDING_HE_GONG_CO_SIGN` |
| append_only | `true`（只追加新节；不改已登记文本；变更须新 overlay id） |
| authored_by | SCNet |
| date | 2026-12-03 |
| base_sealed_body | `prereg/PREREG_MAIN_20261203_SEAL_CANDIDATE_v0.5.md` |
| base_sealed_body_sha256 | `8eded2e9f37d6ac2a703044f1294bd8cdbb1813c4a026d975ee1741be2a9d1d2` |
| base_bundle | `PREREG_SEAL_CANDIDATE_v0.5_BUNDLE.zip` |
| base_bundle_sha256 | `60897c23705d602ab2e9979b9f052111cce359d07ab6362b8b1392556d705585` |
| branch_attestation_sha256 | `493c8f253cc0e2ea1d149ede4edb4b2a39fd83399f064611f19dc06ab351ed90` |
| run_authorized | `false`（本件是登记草案，不是执行授权，不改封板正文） |
| signature | `PENDING_HE_GONG_CO_SIGN` |

> 本文件**不是**对 SEALED v0.5 正文的修改、替代或重冻结；SEALED 正文逐字节保持不变（sha 如上）。本件只在封板件之外追加登记 C 组构造不可实例化及其下游影响。任何对本草案的变更须新开 `OVERLAY-00x`，不得回写已签文本。

## 1. 登记事由

C 组原设计为“B + 从 dev 旧题提炼的已验证引理库”，但本批 dev 证明的证明结构普查显示：**8/8 份证明的 `have/let/suffices/calc` 计数 = 0；tactic 序列均为单个 `exact` 或 `rw`；所引 Mathlib 常量均为单个现成引理名**。因此不存在“从旧题提炼的多步中间引理”这一可注入对象，C 组的“经验复用”构造无法实例化，C 组未执行。

- `audit/PROOF_STRUCTURE_CENSUS.txt` sha256：`75170aa0f1b54afc31a0f54845a7d63993545a267218651c5d5d23e7f1b9d68e`
- `audit/B1_DECISION.md` sha256：`40645a2816d46d4cf1d7ded130fb0fe07b687d888daa9dde1914cbd287b08cdf`
- `audit/B1_RULING_REQUEST.md` sha256：`ced065c5be1033ff30c39deaaae1ed615d3c8496bab239f0af3bf1cf50f59c67`
- B1 审计：`EXACT_TARGET_OVERLAP=0`、`BRIDGE_OVERLAP=1`（仅 `P01→P09`）、`CONST_LEAK=0`、`NO_MATCH=95`；未读证明体、未调用模型。

## 2. Qoder 裁决原文（逐字引用，不改写）

> **P1 裁定，P2 不予采纳**——“设计原文是合同，落盘是履约；P2 等于先斩后奏追认改设计，此例一开冻结纪律失效”

> 裁2：
> 合取信号（第一阶段观察性口径）：① C 独过题数 ≥ B 独过题数（单轮主跑观察性方向，含平局，不构成显著性或信号超噪声结论）；② 至少 1 个经人工审确认的 C 独过真复用案例（外层机读留证：引理溯源 + proof term 提取，禁模型自报）。①②同时满足仅记「合取信号方向性满足（观察性）」，作为何工裁量是否启动第二阶段的输入，信号超噪声的最终确认以第二阶段预注册为准。

## 3. 裁2 合取信号的登记状态

| 裁2 组成 | 登记状态 | 理由 |
|---|---|---|
| ① `C 独过题数 ≥ B 独过题数` | `NOT_EVALUABLE` | C 组没有可实例化的“引理库”构造，未执行；无 C 独过/未过结果可计 |
| ② `至少 1 个经人工审确认的 C 独过真复用案例` | `NOT_EVALUABLE` | 无 C 独过案例，亦无“引理溯源 + proof term 提取”对象可审；不得用模型自报替代 |
| ①②同时满足 →「合取信号方向性满足」 | `NOT_EVALUABLE` | 两个合取项均不可评，不能填 true/false，也不能记为 0 |
| 第二阶段“信号超噪声”最终确认 | `NOT_EVALUABLE` | 第一阶段信号未形成，第二阶段预注册不能据此启动 |

**统一登记结论：** C 组无法检验经验复用（构造不可实例化，未执行）。

**下游依赖登记：** 复用臂：设计不可判。

> 以上 `NOT_EVALUABLE` 不是“阴性结果”，不是“0 效果”，也不是“失败”。不得把不可评状态折叠成任何方向性结论。

## 4. 措辞纪律（登记，不是结论）

允许的唯一结论句：

> **「C 组无法检验经验复用（构造不可实例化，未执行）」**

禁用为结论性表述（仅在此列禁用，不是本件主张）：

- 「C 组失败」
- 「经验复用无效 / 被证伪」
- 「C−B=0」「无增量」「阴性」「已排除经验复用」

理由：C 组没有执行，不存在可归因于“经验复用”的失败或零效应；把不可实例化写成失败/无效，属于把设计缺口伪装成实验结论。

## 5. Taxonomy v1.1 登记

| 字段 | 值 |
|---|---|
| taxonomy_version | `1.1` |
| new_subclass | `BRIDGE_VACUOUS` |
| reclassified_hit | `P01 → P09`（唯一） |
| reason | `P09` 的命题本身以 `Dvd.dvd a c` 为假设 `h2`；`P01` 结论恰好是该假设。把 `P01` 当 lemma 注入只是重复已有 hypothesis，不增加新证明路径，故属 classifier 的 false positive |
| scope_guard | 仅登记该一条；不外推为“所有 BRIDGE 都是 vacuous”，也不改动 `NO_MATCH`/`EXACT`/`CONST_LEAK` 计数 |
| alternative_control | 若 Qoder 不接受新增 subclass，则保留 `BRIDGE_OVERLAP` 但**强制所有 BRIDGE 命中人工复核**；复核前不得建库、不得把现成 Mathlib 引理名冒充“从旧题提炼的经验复用” |

**边界登记（不得省略）：** `P21–P26` boundary 的 48 对（8 dev × 6 boundary）**未审计**，状态记为 `BOUNDARY_UN_AUDITED`。可接受处置只有两种：

1. 补跑 48 对并把结果登记进本 overlay 的新增节；或
2. 在本 overlay 明确写出排除范围与理由，作为显式排除。

在任一处置完成前，不得写“全边界 0 泄漏”“全称无重叠”之类断言。

## 6. 对下游的约束

| 下游项 | 状态 | 约束 |
|---|---|---|
| B2 建库 | `BLOCKED_PENDING_RULING` | 不建 `lemma_lib/`；不把 Mathlib 现成引理名当经验复用 |
| B3–B6 | `BLOCKED_PENDING_RULING` | 不因本 overlay 启动 |
| prompts / verify / FREEZE | 不变 | 不改三份 prompt、不改 verify、不重冻结 |
| 主试验复用臂 | `设计不可判` | 不得以 C 组名义报告任何经验复用效应 |
| M4 / A2A-VEC | 独立线 | 本 overlay 不构成 M4 开工授权 |

## 7. 变更控制

1. 本文件为 append-only：只允许在文件末尾追加带日期的新节；不得删除、改写已登记行。
2. 任何对 SEALED v0.5 正文、B1 审计、census 或 taxonomy 的改动，须新开 overlay id + 新 sha + 何工/Qoder 复核；不得静默更新。
3. 本草案经何工会签后转为 `REGISTERED`；会签只登记“已知不可实例化”，不授权建库、不授权改 prompt、不授权开跑。

## 8. 会签

| 角色 | 结论 | 签名 / 日期 |
|---|---|---|
| SCNet（起草） | 提交登记，不自行转 REGISTERED | SCNet / 2026-12-03 |
| 何工 | `[ ] 同意登记  [ ] 退回修改` | __________ / __________ |
| Qoder（如需要） | `[ ] 无异议  [ ] 有异议（另附）` | __________ / __________ |

> 会签前状态保持 `DRAFT_PENDING_HE_GONG_CO_SIGN`；会签后只追加会签节，不改正文。

---

## 9. 会签与登记生效（2026-12-03 23:15，追加节；不改 §0–§8 任何已登记行）

> 本节为 append-only 追加，登记 `status` 由 `DRAFT_PENDING_HE_GONG_CO_SIGN` 转为 **`REGISTERED`**，并补齐 §5 边界留白的处置、限定归因口径。§0 表格中的 `status` 与 `signature` 字段**按 append-only 纪律保持原样不改**，以本节为生效记录。

### 9.1 会签

| 角色 | 结论 | 签名 / 日期 |
|---|---|---|
| SCNet（起草） | 提交登记，不自行转 REGISTERED | SCNet / 2026-12-03 |
| 何工 | **同意登记**（批复原文：同意会签转 REGISTERED） | 何晓健（何工）/ 2026-12-03 23:15 · 依何工书面批复授权，WorkBuddy 代为登记 |
| Qoder | 无异议（支柱B 满足、B1 停机上报、措辞纪律与 taxonomy 均为其裁） | Qoder / 2026-12-03 |

**登记生效**：`status = REGISTERED`。会签仅登记「已知不可实例化」，**不授权建库、不授权改 prompt、不授权开跑**（§7.3 口径不变）。`run_authorized` 保持 `false`。

### 9.2 §5 边界留白的处置（选定：显式排除，不补跑）

处置方式：**选项 2 —— 显式排除**。

| 字段 | 值 |
|:--|:--|
| boundary_pair_scope | `P21–P26` × 8 dev = **48 对未审计**，状态 `BOUNDARY_UN_AUDITED` |
| 排除理由 | P1 已由何工裁定废止、不再建库，无从注入亦无建库必要；补跑 48 对不再产生可据以行动的结果 |
| 禁止断言 | **不得**写「全边界 0 泄漏」「全称无重叠」「无泄漏」等覆盖 P21–P26 的断言 |
| 登记边界 | 本 overlay 的 B1 结论范围**仅限** 8 dev × 12 holdout = 96 对 |

### 9.3 归因口径限定（限定归因范围，防止过度外推）

本登记结论的适用范围**严格限定**为：

> **当前基于 Mathlib 标准库的初等题集过浅、无中间引理层**，因此经验复用操纵在该题集上构造不可实例化。

**明确不作以下外推**：

- **不**外推为「Lean 路线本身不可行」；
- **不**外推为「任何 Lean 题都必然被 Mathlib 覆盖」；
- **不**外推为「任何形式的经验复用无效」——本件登记的是**特定题集上的构造不可实例化**，假设**未检验**，非证伪；
- **不**外推为「任何形式的提示检索无价值」。

若后续在 Lean 上构造**自带微型理论体系 / 自建定义**（Mathlib 标准库中不存在对应现成引理）的题集，须另开 overlay 重做构造可行性审计。

### 9.4 措辞纪律的适用范围（澄清 §4 的适用范围）

§4 的允许句与禁用词适用于**一切正式文档、结论段、回执与对外表述**，不限于本 overlay 内部。具体：

- 允许的唯一结论句：**「C 组无法检验经验复用（构造不可实例化，未执行）」**；
- 禁用：「C 组失败」「经验复用无效 / 被证伪」「C−B=0」「无增量」「阴性」「已排除经验复用」；
- **既有工作稿中已出现的「阴性设计结论」「阴性结论」等表述，视为历史用语，一律以 §4 允许句为准**；相关文档已在 2026-12-03 23:15 追加勘误节标注更正。

### 9.5 下游影响（登记）

| 下游项 | 状态 |
|:--|:--|
| P1（math_exp 当前方案） | **废止**（何工 2026-12-03 23:15 裁定：① 废止当前 P1，不建 `lemma_lib/`、不改 prompts/FREEZE、不重造 Lean 题库） |
| 后续方向 | **③ 换载体**，后续单独立项；优先候选：带硬机验器且天然存在多步领域模式复用的任务（代码修复单测机验 / SQL 执行结果机验 / 直接对接 A2A-VEC 0.2 硬规则层的业务规则推理）。现有预注册框架、隔离门与协议框架可整套迁移 |
| A2A-VEC M4 | 独立线；本 overlay 不构成 M4 开工授权（M4 门禁为 v4 复审 C2 CLOSED） |
| EPG v2.2 DEV pilot | 独立线；按方案 A 推进，不受本 overlay 影响 |
