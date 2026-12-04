# v5 未闭合项

| 项 | 状态 | 说明 |
|---|---|---|
| C1 24/24 / N1–N17 | `CLOSED_BY_SUPPLEMENT` | 13/13、24/24、N1–N17 17/17；历史封板件不改；见 `receipts/HG2_C1_RECONCILIATION.md` |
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
