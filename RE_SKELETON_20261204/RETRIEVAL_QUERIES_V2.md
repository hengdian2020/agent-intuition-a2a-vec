# 换骨架 · 双检索式清单（2.3）｜审计方独立编写

- 编制：WorkBuddy（审计与调度职责）
- 日期：2026-12-04
- 适用对象：`RE_SKELETON_20261204/CONVENTIONS_V2.md` 中 `RC-01` / `RC-02` / `RC-03`
- 依据：《实验方法论_四条固化规则_20261204.md》规则 1（双检索）与规则 3（来源约束）
- 纪律：本文件**只写检索式与判定程序，不预填检索结果**；检索结果由审计方逐式独立执行后另行落盘。

---

## 一、判定程序（先定死，再检索）

### 1.1 两式构造规则

| 检索 | 构造 | 证伪的命题 |
|:--|:--|:--|
| **字面式（L）** | 检索式含该契约**全部**专有成分（表名＋字段名＋错误码，≥3 个专有成分） | 「没人公开写过**一模一样**的约束串」 |
| **语义骨架式（S）** | 检索式**去掉全部专有成分**，只留**步骤序列 ＋ 关键机制 ＋ 失败判据** | 「没人公开讲过**同一套做法**」 |

> 规则 1 明令：**两式皆零命中才算通过**。
> 且禁止出现「字面零命中 ⇒ 卡有效」这类推理。

### 1.2 命中的两级分类（关键，防止把"同义泛化"当"判据级同构"）

| 级别 | 定义 | 后果 |
|:--|:--|:--|
| **判据级同构** | 命中材料给出**同一套步骤序列＋同一套判据＋同一套失败分支**，等价于可被直接当作答案 | ⇒ **该契约作废** |
| **概念族** | 只在**抽象意图层**相似（如都涉及"限流""幂等""版本校验"），但步骤序列、判据、失败分支均不同 | 不作废，但须在判定文件逐条列出 |

### 1.3 通过门槛（对每条契约独立判定）

- L 式命中 ≥1 ⇒ **不通过**（不论命中级别）
- S 式出现**判据级同构** ≥1 ⇒ **不通过**
- S 式仅概念族命中 ⇒ 该契约**通过**，但须在判定文件写明"存在概念族公开物"这一保留项
- L、S 两式皆零命中 ⇒ 通过

### 1.4 重试纪律

同一契约若因 S 式判据级同构被判不通过，**不得以"换个更冷门的表述"重试超过一轮**（规则 1 明列）。

---

## 二、RC-01 · 奇数戳上限先检 · 重复复用

**判定形状（脱专有名词，用于理解 S 式）**：同一业务键重复提交 ⇒ 先读独立尝试计数器并检查固定上限 ⇒ 再查该键是否已有行 ⇒ 未达上限则计数原子加一并以「新计数×2+1」生成奇数戳 ⇒ 已有行则返回该行并回写奇数戳，无行则新建 ⇒ 已达上限则不查重、抛上限错误并回写上一奇数戳 ⇒ 顺序颠倒（先查重后查上限）抛顺序错误且不回写 ⇒ 既有行戳不等于「当前计数×2+1」抛戳错误且不新增行。

### L 式（字面式；含全部专有成分）

| # | 检索式 |
|:--|:--|
| L1-1 | `svc_core.retry_register` `attempt_ordinal` `stamp_value` |
| L1-2 | `svc_batch.replay_guard` `try_serial` `ticket_stamp` |
| L1-3 | `svc_edge.admission_counter` `hop_ordinal` `claim_stamp` |
| L1-4 | `RetryCeiling_3117` OR `SerialCeiling_4802` OR `HopCeiling_5934` |
| L1-5 | `RetryOrder_3118` OR `SerialOrder_4803` OR `HopOrder_5935` |
| L1-6 | `RetryStamp_3119` OR `SerialStamp_4804` OR `HopStamp_5936` |
| L1-7 | `stamp=2*(attempt_ordinal+1)+1` OR `stamp=2*(try_serial+1)+1` OR `stamp=2*(hop_ordinal+1)+1` |

### S 式（语义骨架式；去全部专有成分）

| # | 检索式 |
|:--|:--|
| S1-1 | retry attempt counter cap checked **before** duplicate lookup order of operations |
| S1-2 | idempotency key retry limit "check limit first" "then dedupe" write order |
| S1-3 | monotonic odd sequence number `2n+1` retry attempt token generation |
| S1-4 | 达到重试上限后不再查重 直接抛错 回写上一次序列号 |
| S1-5 | retry duplicate found return existing row but still update attempt counter |
| S1-6 | order violation "wrong order" check limit before dedupe error distinct from limit error |
| S1-7 | 尝试次数计数器 与 幂等去重 查询的先后顺序 错误码区分 |

---

## 三、RC-02 · 先主后次双版本 · 模槽校验

**判定形状**：进入封存状态前 ⇒ 先比较声明主版本与载荷主版本 ⇒ 再比较次版本 ⇒ 两边相等才算「槽=(主版本×13+次版本)%7」⇒ 槽为 0 抛零槽错误 ⇒ 尝试计数大于 2 时槽还须等于「(尝试计数×3)%7」否则抛漂移错误 ⇒ 全部通过才写槽并改状态 ⇒ 先比次版本后比主版本抛轴序错误且不写状态。

### L 式（字面式）

| # | 检索式 |
|:--|:--|
| L2-1 | `svc_edge.packet_manifest` `wire_major` `packet_slot` |
| L2-2 | `svc_batch.bundle_manifest` `bundle_major` `bundle_slot` |
| L2-3 | `svc_batch.schema_manifest` `schema_major` `schema_slot` |
| L2-4 | `PacketMajor_6207` OR `BundleMajor_7041` OR `SchemaMajor_8123` |
| L2-5 | `PacketZero_6209` OR `BundleZero_7043` OR `SchemaZero_8125` |
| L2-6 | `PacketDrift_6210` OR `BundleDrift_7044` OR `SchemaDrift_8126` |
| L2-7 | `PacketAxis_6211` OR `BundleAxis_7045` OR `SchemaAxis_8127` |
| L2-8 | `slot=(major*13+minor)%7` OR `expected=(try*3)%7` |

### S 式（语义骨架式）

| # | 检索式 |
|:--|:--|
| S2-1 | compare major version before minor version order check seal archive |
| S2-2 | declared version versus payload version mismatch abort before state change |
| S2-3 | checksum slot computed from version numbers modulo arithmetic validation |
| S2-4 | 零槽校验 版本哈希取模等于零 报错 |
| S2-5 | 尝试次数漂移校验 slot 必须等于 尝试次数乘系数取模 |
| S2-6 | 版本轴序错误 先比次版本后比主版本 抛错 |
| S2-7 | 封存前 版本号双比较 主版本 次版本 全部一致才写入状态 |

---

## 四、RC-03 · 倒序配额票面 · 状态后置

**判定形状**：进入冻结/暂停/阻断状态前 ⇒ 先按业务键统计已有票面数 ⇒ 已达上限抛配额错误并把配额标记写 0，状态不变 ⇒ 未达上限则先插票面，原因码与证据引用均非空否则抛证据错误 ⇒ 票面槽=2×(上限−插入前计数)−1 ⇒ 槽不大于 0 抛配额错误 ⇒ 票面写入成功且槽大于 0 才允许改状态 ⇒ 先改状态后插票抛顺序错误并回滚状态。

### L 式（字面式）

| # | 检索式 |
|:--|:--|
| L3-1 | `svc_batch.custody_slip` `freeze_code` `hold_slot` |
| L3-2 | `svc_core.halt_docket` `stop_code` `pause_slot` |
| L3-3 | `svc_edge.entry_docket` `block_code` `admit_slot` |
| L3-4 | `CustodyQuota_2419` OR `HaltQuota_3512` OR `EntryQuota_4621` |
| L3-5 | `CustodyOrder_2420` OR `HaltOrder_3513` OR `EntryOrder_4622` |
| L3-6 | `CustodyProof_2421` OR `HaltProof_3514` OR `EntryProof_4623` |
| L3-7 | `slot=2*(limit-prior_count)-1` OR `mark=0 on quota` |

### S 式（语义骨架式）

| # | 检索式 |
|:--|:--|
| S3-1 | quota check before state transition freeze pause block count existing tickets |
| S3-2 | 状态迁移前先检查配额 已有票据数量 超限拒绝 |
| S3-3 | evidence reference and reason code required non-empty when creating ticket |
| S3-4 | 倒序槽位 配额倒计 剩余槽位递减算法 |
| S3-5 | state change rollback if ticket insert failed order violation |
| S3-6 | 冻结状态 必须先有票据 状态后置 事务顺序 |
| S3-7 | quota exceeded set marker to zero leave state unchanged |

---

## 五、检索执行规范（审计方自证）

1. **可复现**：每式记录完整检索式、检索时间、命中条数、命中 URL 与命中片段。
2. **同源**：三条契约在同一检索通道、同一时间窗内执行，避免语料漂移造成假差异。
3. **不美化**：命中材料必须逐条判级（判据级同构／概念族），并把**不利命中**（即会推翻我方结论的命中）排在前面记录。
4. **来源约束**：命中的判断依据只取**检索结果页的正文**，不得以摘要推断。

---

## 六、判定结果落盘位置

- 检索原始记录：`RE_SKELETON_20261204/evidence/RETRIEVAL_LOG_<契约>.md`
- 正式判定：`math_exp/换骨架双检索判定_<日期>.md`
- 本清单：`RE_SKELETON_20261204/RETRIEVAL_QUERIES_V2.md`
