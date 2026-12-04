# math_exp · append-only 变更台账（P1 方案变更授权）

> 台账类型：append-only（只增不改） ｜ 首条：CR-20261203-001
> 依据：何工 2026-12-03 指令"确认批准 P1 + 8 条基线条件，指定 8 道 dev 独立证明者通道"
> 三方论证：`阻断项_三方论证收敛.md`（WorkBuddy/SCNet/Qoder 一致裁 P1）

---

## CR-20261203-001 · 三组 prompt 语义恢复原设计 + FREEZE 扩项

| 字段 | 值 |
|:--|:--|
| 变更类型 | 方案变更（执行偏差纠正） |
| 批准人 | 何晓健（何工），2026-12-03 |
| 变更前基线 | FREEZE.json v0，sha256 `b0e9c046274c1a8aef2f2eb02d5522657496c1b5f68ace6433b425670545dd82`，61 项（26 题 + 26 meta + 6 反例 + 3 prompts），归档副本 `changelog/FREEZE_v0_61items_20261202.json`（sha 一致） |
| 变更后目标 | FREEZE v1 = 61 修订项 + `lemma_lib/**` + `dev_proofs/**` + 溯源/探针矩阵；old→new sha 映射在下一行追加（**新 sha 在冻结后补写，禁止预填**） |
| 变更内容 | ① B.md 改为"主动检索 Mathlib 候选定理 + 候选名机读留证"（B1 口径）；② C.md 改为"B + {{LEMMAS}} 注入块"，回退条款写死（unification 失败→回 B + fallback_used=true）；③ A.md 不变；④ packet.py 渲染 {{LEMMAS}}；⑤ verify/report 从 proof term 机读 used_lemmas，不靠自报；⑥ 旧 "对抗式自检" C.md 归档为 `changelog/C_prompt_adversarial_v0.md` 留作 D 组候选，不占 C 位 |
| 授权条件（Qoder 8 条） | 1 变更授权先于任何改动 ✅（本条台账）；2 dev 证明者三轴独立；3 提取 7+8/9/10 条与 kernel 探针矩阵零硬泄漏；4 B/C 字节 diff 断言唯一差异 {{LEMMAS}} + 机读 used_lemmas；5 B1 pilot 四条件 + 确证前 B2；6 全量重跑（26 题/M3/freeze/320）+ H1 重钉 + 旧 FREEZE 归档；7 库冻结先于 holdout；8 pilot 定性/合取信号/C 独过人工审 + 结论限"权威知识复用" |
| 独立证明者通道 | 何工指定：**SCNet 侧异构模型全新独立会话**（零共享上下文；隔离 holdout/boundary/prompts/台账）；个别题证不动时显式登记 `same_model_isolated` 降级，结论降级为"模型内经验复用"不得隐瞒。WorkBuddy 不兼任建库证明者 |
| 状态 | **OPEN**（等待 dev 证明完成 → 建库 → 冻结 → 补写 new sha 后关闭） |

## 执行时序锁（不得跳步）

1. 变更台账落盘（本条）→ 2. SCNet 侧异构模型解 8 道 dev 题、冻结 `dev_proofs/`（含 solver/model/session/sha/axioms）→ 3. 提取引理（7+3 条规则）+ kernel 探针矩阵（引理×18 目标 exact/apply）→ 4. 改 prompts/packet/verify/report → 5. FREEZE v1 冻结 + 溯源/探针矩阵入冻 → 6. 全量重跑（26 题/M3/freeze/320）+ H1 重钉 → 7. 台账补写 new sha + 关闭本条 → 8. 才允许开 DEV pilot。

> 任何步骤失败 → 不跳步、不静默回退、不拿旧 FREEZE 开跑。

---

## CR-20261203-002 · 方案 B 预算裁决（闭合 OPEN-BUDGET-01）

| 字段 | 值 |
|:--|:--|
| 变更类型 | 预算与阶段范围变更（授权层） |
| 批准人 | 何晓健（何工），2026-12-03 15:37:20 GMT+8 |
| 变更前 | 批复③：k=3 分层抽样 4–6 题纳入第一阶段；`OPEN-BUDGET-01` 为 OPEN |
| 变更后 | 第一阶段只跑单轮主跑 54 会话（1.62M/13.5h），不含 k=3；k=3 整体移至第二阶段（单独预算 + 单独预注册/修正案）；2.2M 余额 0.256M/1.8h 仅作失败重跑缓冲 |
| 变更依据 | `预算裁决_方案B_20261203.md`（sha256 `71492c36bc547b94f94058b234daeda4daf94d1f6391a44e430c62c150bb5b54`） |
| 影响文件 | `math_exp/prereg/PREREG_MAIN_20261203_SEAL_CANDIDATE_v0.4.md` 及其 bundle |
| 预算闭合 | **OPEN-BUDGET-01 = CLOSED（选项 B）**；仅闭合预算选项，不闭合 Qoder 复核 |
| 状态 | **OPEN**（待 Qoder v0.4 复核 + 何工核转封板后方可关闭） |

---

## CR-20261203-003 · P1 方案废止 + CR-20261203-001 关闭

| 字段 | 值 |
|:--|:--|
| 变更类型 | 方案废止（何工裁定①） |
| 批准人 | 何晓健（何工），2026-12-03 23:15 |
| 变更前 | P1 `ACTIVE`；`CR-20261203-001` `OPEN`（等 new sha 回填） |
| 变更后 | P1 **`ABANDONED_BY_HE_GONG`**；`CR-20261203-001` **`CLOSED_BY_ABANDONMENT`** |
| 依据 | `prereg/OVERLAY-001_REGISTRATION_DRAFT_20261203.md` sha256 `83edd5e081addf1832e6f324b884ac6f555655f3d334f09bf0363dd3930035d2`（已会签 REGISTERED） |
| 废止登记 | `prereg/P1_ABANDONMENT_20261203.md` sha256 `ed7a1f2eab4bbdbd6d39f7e5b5f206bf8561b2fbbdd7db12b3a8e1f340b62449` |
| old→new sha（目标） | `b0e9c046274c1a8aef2f2eb02d5522657496c1b5f68ace6433b425670545dd82`（FREEZE v0，CR-001 变更前基线）→ **`NOT_APPLICABLE_BY_DECISION`** |
| old→new sha（台账） | `369b80475198ba3daf885e8d3f8019dbbfd3b58ce0a5972b8ef827529ae264cb`（本条追加前）→ 实算值见 `changelog/CR-20261203-003_CLOSURE.json`（append-only 自指不内嵌） |
| 关闭理由（照写） | 「P1 方案经 B1 双支柱审计判定构造不可实例化，何工裁定废止，故无 new sha 可回填；dev_proofs 8/8 已冻结部分保留作留证」 |
| 废止范围 | 不建 `lemma_lib/`；不改 prompts/verify；不重冻结；不造 Lean 新题库；B2–B6 全部终止 |
| 保留物 | `dev_proofs/` 8/8 冻结部分保留作留证；不删除、不改写 |
| 结论句 | **「C 组无法检验经验复用（构造不可实例化，未执行）」** |
| 归因范围 | 仅限「当前基于 Mathlib 标准库的初等题集过浅、无中间引理层」；不外推 Lean 路线不可行、任何 Lean 题必被 Mathlib 覆盖、经验复用无效、提示检索无价值 |
| SEALED v0.5 | 正文逐字节未改；其引用的 ledger sha `369b...` 是本条追加前历史值，追加后台账 sha 变化属 append-only 血缘，不改封板正文 |
| 状态 | **CLOSED**（废止已登记；CR-001 关闭） |
| 伪造 new sha | **禁止**；CR-001 的 `new_sha256` 固定为 `NOT_APPLICABLE_BY_DECISION` |


---

## CR-20261203-003-A1 · P1 废止登记引用 sha 更正（append-only）

| 字段 | 值 |
|:--|:--|
| 类型 | 引用更正（不改变废止实体、不改变 CR-001 关闭状态） |
| 原因 | `P1_ABANDONMENT_20261203.md` 的措辞纪律段原抄录了 §4 禁用词表；为遵守“禁用词不二次传播”，改为引用 §4/§9.4，未改任何废止事实 |
| P1 废止登记 old sha256 | `ed7a1f2eab4bbdbd6d39f7e5b5f206bf8561b2fbbdd7db12b3a8e1f340b62449` |
| P1 废止登记 new sha256 | `918415e88ae5f71b74e8728d1e1f12951a62be84c28eefcff2b0e3fb8ab684b3` |
| 台账 old sha256（本 A1 追加前） | `39c1e2aa44617624580a90fb6f98340b9e6bb3607925b69aa1d3f13b629d7054` |
| 台账 new sha256 | 实算值见 `changelog/CR-20261203-003_CLOSURE.json`（自指不内嵌） |
| 影响 | 仅更正引用；P1 仍 `ABANDONED_BY_HE_GONG`，CR-001 仍 `CLOSED_BY_ABANDONMENT`，`new_sha256=NOT_APPLICABLE_BY_DECISION` 不变 |
