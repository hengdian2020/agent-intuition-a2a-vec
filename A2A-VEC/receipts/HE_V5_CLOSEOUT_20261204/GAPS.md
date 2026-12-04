# v5 未闭合项（closeout 叠加件）

> 本件为 v5 closeout 的包外 append-only 叠加件；v5 zip 内 `GAPS.md` 保持冻结。新增 `C1_CARD_GAP` 行按 Qoder v5 裁定挂账。

| 项 | 状态 | 说明 |
|---|---|---|
| C1 24/24 / N1–N17 | `CLOSED_BY_SUPPLEMENT` | 13/13、24/24、N1–N17 17/17；历史封板件不改；见 `receipts/HG2_C1_RECONCILIATION.md` |
| **C1_CARD_GAP** | **`OPEN_TRACKED`** | 24/24 双向映射**已足**（按唯一测试名覆盖）；「任务卡原件自身 24/24」**未做**，原因：不改封板件，需另开修订单。**不阻断** v5 登记与 M4 前置，但**未决**；若 M4 任务卡要求引用封板原件的 24/24，须先开修订单。 |
| **D_BINDING_LEVEL** | **`OPEN_TRACKED`** | 六份既有 FINAL.log 为**声明级绑定**：事后追加 `[provenance]` 行不证明日志由该版源生成；**声明级绑定已补，生成级绑定待运行时自证或重生成**。生成级自证路径已在新版 `run_arms_selfsha.py` 实际执行并留证（`SELF_SHA_RUNTIME.log`/`SELF_SHA_VERIFY.log`）；既有六份日志仍封顶声明级、未重生成，不据此升格。 |
| **E_3STATE_VERIFIED** | **`CLOSED_VERIFIED`** | 65B 原版逐字节副本 `cmp` 一致；65/99/99 三态与 `corrections/README.md` 第 9–10 行明示区分；本轮已验证收口，不再以 OPEN 未决项引用。 |
| **EPG_RESIDUAL_POOL_DEFAULT** | **`OPEN_TRACKED`** | fail-closed 只校验「是否显式 `--pool-kind`」，未校验 kind 与 `--pool` 文件的类别一致性；显式 `--pool-kind holdout` + 默认 HLD 文件仍合法，反向误标也可经显式路径复发。**收窄 ①**：`:222` 守卫带 `commit and` 前置——该守卫仅覆盖 commit 路径；非 commit 路径靠『默认值已改 dev』兜底，而非守卫本身。**收窄 ②**：下一版修法建议应为「由 `--pool` 文件内容/路径推导池类别，与 `--pool-kind` 交叉校验，不一致即拒绝，不区分 commit/dry-run」。**本轮不实现**，不阻断。 |
| C2 R-A / R-B | `CLOSED` | Qoder v4.1 终审；**须带边界句**：见下行 |
| **C2 闭合边界** | **永久有效** | **C2 闭合边界：结构夹具与记录完整性闭合，不含运行期篡改报警。** 引用 C2 CLOSED 时不得省略 |
| C2 30 对 / None | `CLOSED` | v3 已闭合 |
| C3 真 router / 幂等 / DEDUP cap | `CLOSED` | v3 PASS，v4/v5 未改 |
| C4 数据级锁外 / TOCTOU | `CLOSED`（表述收紧） | **不等于仓外锚定**；仓外根=审计方登记快照 sha |
| C5 Qoder 复审 | `CLOSED` | Qoder v4.1 终审 `FINAL_PASS`；信任根 `58ffcf66…e186` |
| M4-HG-4 加载器接线及负例 | `REGISTERED` | 已实现并留证；**不表示为 M4 已完成**；见 `receipts/M4_HG4_HG5_RECEIPT_20261204.md` |
| M4-HG-5 真实题池三方对账 | `REGISTERED` | 机制就位；**真实题池未引入，未做真实题池对账** |
| M4 开工 | `NOT_OPEN` | 前置尚有 D 组（载体相关）待何工批载体后另派；本包不宣布开工 |
| B2–B6 | `BLOCKED_PENDING_RULING` | 不因 v5 启动 |

C2 边界句原文：

> **C2 闭合边界：结构夹具与记录完整性闭合，不含运行期篡改报警。**

该句是边界句，不是 M4 门禁通过句；M4-HG-4 的接线完成也不改写或废止该句。
