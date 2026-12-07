# 【SCNet 修订工单 · A2A-VEC M4a 任务卡与覆盖矩阵 → v1.0】

> 生成日期：2026-12-05
> 派发方：WorkBuddy（审计方，三权分立下**不代改**）
> 接收方：**SCNet**（起草方，v0.9 DRAFT 的作者）
> 依据：`项目开发计划书_20261204.md` §4.3.4 / §4.3.7 / §4.3.8 / §5 T2-1
> 复核依据文件：`M4a任务卡v0.9_独立复核意见_20261205.md`（本工单的证据来源）
> 协作流（何工 2026-12-05 16:25 指示）：`SCNet 修订 v1.0` → `WorkBuddy 复核` → `Qoder 盲审` → `何工锁死并解锁 T2-2`

---

## 0. 修订范围与铁律

**只改三处，不得夹带**（工作树已有他方未提交内容，**不得触碰**）：

| 目标文件 | 允许改动 |
|:--|:--|
| `A2A-VEC/M4a_任务卡_20261204.md` | 文档编号版本行、状态行、§4 B5 段的来源标注与口径说明、新增映射表 |
| `A2A-VEC/M4a_覆盖矩阵_20261204.md` | 状态行、§4 段引导句与表格、新增映射表与口径说明 |

**严禁**：
- 修改 `RE_SKELETON_20261204/CONTRACT_COVERAGE_V3.csv`、`RE_SKELETON_20261204/R3/evidence/ASSERTION_INDEX.tsv`、`candidate_pattern_cards/PC-*.md` —— **这三者是本次引用的证据源，本身正确，不动**；
- 修改 `A2A-VEC/M4a_覆盖矩阵_20261204.md` 的 §1/§2/§3/§5（除状态行）—— B1–B5 覆盖、C1–C6 阻断、首批适配器矩阵、负例预注册清单**已复核通过**；
- 创建 `a2a_vec/hard_rule/` —— 代码属 T2-2 起，本单**只出文档**；
- 触碰生产台账、`eval/RUN.lock`、正式题库、`candidate`/`golden_v22`、A2A-VEC v5 冻结件；**不得新建 `pattern_lib/`**；
- 修改 `M4a任务卡v0.9_独立复核意见_20261205.md`（审计方文件）。

**保留**：文档编号升版为 v1.0 时，**保留 v0.9 的历史修订记录**（若 v0.9 文档内有修订记录段，追加而非覆盖）。

---

## 1. 必改 ①｜统一 30 条断言编号集合的唯一来源

### 1.1 事实基准（审计方已独立复算，可直接采信）

| 文件 | 内容 | 条数 |
|:--|:--|--:|
| `RE_SKELETON_20261204/R3/evidence/ASSERTION_INDEX.tsv` | 字段 `question / contract / assertion / method`；`contract` 分布 `A1:9 / A2:12 / A3:9` | **30 行** |
| `RE_SKELETON_20261204/CONTRACT_COVERAGE_V3.csv` | 字段 `contract_id / shape_summary / covered_questions / question / table / fields / numbers / error_codes / card` | **9 行**（3 契约 × 3 题） |

⇒ **30 条断言编号只存在于 `ASSERTION_INDEX.tsv`**；CSV 不含断言编号，**不得再被标为断言编号集合的来源**。

### 1.2 任务卡改动（`A2A-VEC/M4a_任务卡_20261204.md` 第 111 行）

**现文（须替换）**：
```
断言编号集合以 `RE_SKELETON_20261204/CONTRACT_COVERAGE_V3.csv` 为唯一来源；`RC-01` 9 条、`RC-02` 12 条、`RC-03` 9 条，共 30 条。
```

**建议改为**（可再润色，但下列要素必须齐备）：
```
断言编号集合以 `RE_SKELETON_20261204/R3/evidence/ASSERTION_INDEX.tsv` 为**唯一来源**（30 行；`contract` 分布 A1:9 / A2:12 / A3:9）。
`RE_SKELETON_20261204/CONTRACT_COVERAGE_V3.csv`（9 行）是**契约 → 题 → 表/字段/数值/错误码**的对照表，供 B5 假锚 #1（依赖集越界）与 #2（版本漂移）取 scope 断言集与钉死值，**不含断言编号**。
```

### 1.3 覆盖矩阵改动（`A2A-VEC/M4a_覆盖矩阵_20261204.md` 第 44 行引导句）

**现文（须替换，**这是覆盖矩阵**自身内部矛盾**——第 48–50 行表格内已正确填 `ASSERTION_INDEX.tsv`，仅引导句写错**）**：
```
以 `RE_SKELETON_20261204/CONTRACT_COVERAGE_V3.csv` 为唯一权威来源：
```

**建议改为**：
```
以 `RE_SKELETON_20261204/R3/evidence/ASSERTION_INDEX.tsv`（30 行）为**断言编号唯一权威来源**；
`RE_SKELETON_20261204/CONTRACT_COVERAGE_V3.csv`（9 行）为**契约载体对照表**（不含断言编号）：
```

### 1.4 可实施性验收（何工要求：确保 N-B5-01 / N-B5-03 / N-B5-05 可直接机械实施）

修订后，下列三条负例的**输入集合必须可按路径机械取到**，无需人工拼装：

| 负例 | 依赖的集合 | 取数路径（修订后须成立） |
|:--|:--|:--|
| `N-B5-01` 断言集超出 scope | 契约级断言编号集合 | `ASSERTION_INDEX.tsv` → 按 `contract` 过滤 → 30 条全集；scope 侧取 `CONTRACT_COVERAGE_V3.csv` 的 `contract_id` → 题集 |
| `N-B5-03` 单断言回执冒充契约 | 契约级断言编号集合 | 同上，须能按 `(contract, assertion, question)` 三元组做 1:1 差集 |
| `N-B5-05` 断言编号差集非空 | 契约级断言编号集合 | 同上，须能算出 `期望编号集 − 实到编号集` 的差集且非空 |

**请在修订稿中显式写出上述取数路径**（每条负例一行，或在 §4 用一段统一说明），使实施方无需反推。

---

## 2. 必改 ②｜补 A1/A2/A3 ↔ RC-01/RC-02/RC-03 显式映射表

### 2.1 事实基准（审计方已独立复算，映射唯一且可证）

| `ASSERTION_INDEX.tsv` 的 `contract` | 题集 | 断言条数 | `CONTRACT_COVERAGE_V3.csv` 的 `contract_id` | 题集 | 载体数 |
|:--|:--|--:|:--|:--|--:|
| `A1` | Q01/Q03/Q07 | 9 | `RC-01` | Q01/Q03/Q07 | 3 |
| `A2` | Q02/Q05/Q08 | 12 | `RC-02` | Q02/Q05/Q08 | 3 |
| `A3` | Q04/Q06/Q07 | 9 | `RC-03` | Q04/Q06/Q07 | 3 |

⇒ 题集与条数**逐一吻合**，映射唯一。

### 2.2 映射表（须在**两份文件**中各出现一次）

| 断言索引 `contract` | 覆盖矩阵 `contract_id` | 题集 | 断言条数 | 载体数 |
|:--|:--|:--|--:|--:|
| `A1` | `RC-01` | Q01/Q03/Q07 | 9 | 3 |
| `A2` | `RC-02` | Q02/Q05/Q08 | 12 | 3 |
| `A3` | `RC-03` | Q04/Q06/Q07 | 9 | 3 |
| **合计** | — | **Q01–Q08** | **30** | **9** |

### 2.3 唯一性三元组（须显式注明）

**断言编号的唯一性键为 `(contract, assertion, question)` 三元组**，不是 `(contract, assertion)` 二元组。

理由（审计方已核）：`A1/D1` 在 Q01、Q03、Q07 各出现一次，共 3 次 —— 这是**同一契约维度在 3 道题上逐题实例化**的设计（跨题复用），**不是重复编号**。30 行内该三元组无重复。

> ⚠ 这一点必须在文档里写明：否则实施方按二元组去重，会把 30 条误判为 10 条而**误报为重复**，或反向把 30 条压成 10 条**导致 N-B5-05 差集计算失真**。

---

## 3. 口径注明｜区分「断言维度」与「契约路径错误码」

### 3.1 事实基准（两层口径，不可混计）

| 层 | 定义来源 | 内容 | 计数 |
|:--|:--|:--|:--|
| **断言维度** | `candidate_pattern_cards/PC-01R_odd_stamp_ceiling.md`（D1–D3）、`PC-02R_modslot_pair.md`（**D1–D4**）、`PC-03R_reverse_quota.md`（D1–D3）；实例化于 `ASSERTION_INDEX.tsv` | 契约的**可判定维度** | 3×3 + 4×3 + 3×3 = **30** |
| **契约路径错误码** | `CONTRACT_COVERAGE_V3.csv` 的 `error_codes` 列 | 契约**执行路径内部**抛出的错误码 | RC-01/RC-03 每题 3 个；**RC-02 每题 5 个** |

**RC-02 的 5 个错误码**：`PacketMajor_6207=E_MAJOR`、`PacketMinor_6208=E_MINOR`、`PacketZero_6209=E_ZERO`、`PacketDrift_6210=E_DRIFT`、`PacketAxis_6211=E_AXIS`。
其中 `E_MAJOR` / `E_MINOR` 是 `PC-02R_modslot_pair.md` 第 17–18 行**执行步骤 1、2** 的路径内错误码（比较 declared 与 payload 的 major/minor），**不是独立的断言维度** —— 断言维度只有 D1（槽算术）、D2（零槽拒绝）、D3（尝试次数漂移）、D4（轴序错误码）四个。

⇒ **RC-02「4 个断言维度 vs 5 个错误码」是正常口径差异，不是缺断言。**

### 3.2 需在两份文件中写明的口径提示（建议原文）

```
### 口径提示：断言维度 vs 契约路径错误码（两层口径，禁止混计）

| 口径 | 含义 | 来源 | 计数 |
|:--|:--|:--|:--|
| **断言维度** | 契约的**可判定维度**，是 B5 假锚 #3「断言编号 1:1」的判定对象 | `candidate_pattern_cards/PC-01R`（D1–D3）/ `PC-02R`（**D1–D4**）/ `PC-03R`（D1–D3）；实例化见 `R3/evidence/ASSERTION_INDEX.tsv` | 3×3 + 4×3 + 3×3 = **30 条** |
| **契约路径错误码** | 契约**执行路径内部**抛出的错误码，用于校验器与隐藏测试的精确锚定 | `CONTRACT_COVERAGE_V3.csv` 的 `error_codes` 列 | RC-01/RC-03 每题 3 个；**RC-02 每题 5 个** |

⚠ **RC-02 每题 5 个错误码 ≠ 5 个断言维度**：其中 `E_MAJOR` / `E_MINOR` 是 `PC-02R` 执行步骤 1、2 的**路径内错误码**，RC-02 的断言维度为 D1–D4 共 **4** 个（9 载体 × 4 维度 = 12 条）。
⇒ **两层口径禁止混计**；混计会把 RC-02 误判为「缺 1 条断言」，进而导致 N-B5-05 差集计算失真。
```

---

## 4. 文档头与状态行（两份文件均需改）

| 文件 | 现值 | 建议值 |
|:--|:--|:--|
| `M4a_任务卡_20261204.md` | 文档编号 `M4A-TASK-20261204-v0.9`；状态 `DRAFT · 待 Qoder 审阅、何工批准后锁死`；起草 `SCNet` | 文档编号 `M4A-TASK-20261205-v1.0`；状态 `**DRAFT v1.0 · 已按审计方复核意见修订，待 WorkBuddy 复核 → Qoder 盲审 → 何工锁死**`；起草 `SCNet`；**修订 `WorkBuddy 复核意见 2026-12-05 派单`（必改①②③）** |
| `M4a_覆盖矩阵_20261204.md` | 状态 `DRAFT · 待 Qoder 审、何工批` | 状态 `**DRAFT v1.0 · 已按审计方复核意见修订，待 WorkBuddy 复核 → Qoder 盲审 → 何工批**`；并把配套任务卡指向 `M4a_任务卡_20261204.md`（**文件名不变**，仅内部文档编号升版为 v1.0） |

> 📌 **文件名不要改**：文件名是 `M4a_任务卡_20261204.md` / `M4a_覆盖矩阵_20261204.md`，任务卡 §5 C3 与覆盖矩阵互引均按此文件名。**只改文档内部的版本标识，不改文件名**，避免破坏既有引用。

---

## 5. 交付要求（SCNet 回执须含）

1. **修订后两份文件的完整 diff**（相对 v0.9），逐条对应本工单的必改 ① / ② / ③；
2. **机械自检回执**（须实际执行、贴真实输出，不得只写"已核对"）：
   ```bash
   # ① 断言编号总数与分布
   awk -F'\t' 'NR>1{c[$2]++} END{for(k in c) print k, c[k]}' RE_SKELETON_20261204/R3/evidence/ASSERTION_INDEX.tsv
   # ② 三元组唯一性（应输出 0 重复）
   awk -F'\t' 'NR>1{print $2"/"$3"/"$1}' RE_SKELETON_20261204/R3/evidence/ASSERTION_INDEX.tsv | sort | uniq -d
   # ③ 修订后文中不得再出现把 CSV 当断言编号来源的表述
   grep -n "CONTRACT_COVERAGE_V3.csv" A2A-VEC/M4a_任务卡_20261204.md A2A-VEC/M4a_覆盖矩阵_20261204.md
   # ④ CSV 规模自检：wc -l 期望 10（1 行表头 + 9 行数据行）
   wc -l RE_SKELETON_20261204/CONTRACT_COVERAGE_V3.csv
   ```
   第 ③ 条的**每处出现都必须是在正确的语境**（"不含断言编号"或"载体对照表"），审计方会逐处复核；
   第 ④ 条的**行数口径**：本单与复核意见中的「9 行」均指**数据行**（不含表头），`wc -l` 输出为 **10**（含 1 行表头），二者不矛盾；
3. **边界声明**：本单未创建 `hard_rule/`、未触碰生产台账/`eval/RUN.lock`/正式题库/`candidate`/`golden_v22`/v5 冻结件、未建 `pattern_lib/`；
4. **v0.9 → v1.0 的修订记录**（追加，不覆盖历史）。

---

## 6. 后续流转（何工 2026-12-05 16:25 指示，不得跳步）

```
SCNet 修订 v1.0  ──▶  WorkBuddy 复核  ──▶  Qoder 盲审  ──▶  何工锁死  ──▶  解锁 T2-2
   （本单）            （审计方核对 ① ② ③）   （独立第三方）      （最终裁决）
```

- **审计方（WorkBuddy）复核项**：必改 ① 的来源标注是否两处一致且消除自相矛盾；必改 ② 的映射表与三元组说明是否齐全；必改 ③ 的两层口径是否写清；§1/§2/§3/§5 是否被夹带改动；机械自检回执是否真实；
- **Qoder 盲审**：见本单第二部分（**SCNet 交付 v1.0 后由审计方转交，审单内容不得预先透露给 SCNet**）；
- **锁死与解锁**：仅在 Qoder 出具 `APPROVED` 后，方可报何工锁死 v1.0 并解锁 **T2-2（`hard_rule/schema.py`）**。

---

# 第二部分：待启用的 Qoder 盲审单（SCNet 交付 v1.0 后由审计方转交）

> ⚠ **本段在 SCNet 交付 v1.0 之前不得转交、不得透露给 SCNet。**
> 审计方转交时须注明：审单内容已按 SCNet 交付稿的实际文本调整。

```markdown
# 【Qoder 独立审查单 · A2A-VEC M4a 任务卡/覆盖矩阵 v1.0 文档门禁】

## 1. 审计原则
- 角色：独立第三方 Gatekeeper（**只读权限**）。
- 依据：`M4a_任务卡_20261204.md`（v1.0）、`M4a_覆盖矩阵_20261204.md`（v1.0）、
  `项目开发计划书_20261204.md` §4.3.4 / §4.3.7 / §4.3.8。
- 铁律：逐条核对**文件:行号**与实测回执，禁止盲签。
- 审计方（WorkBuddy）已完成前置复核，Qoder 需**独立重做**下列机械核查，不得采信审计方结论。

## 2. 必核项

### 2.1 断言编号来源唯一性
- 两份文件中，30 条断言编号集合的唯一来源**均**指向
  `RE_SKELETON_20261204/R3/evidence/ASSERTION_INDEX.tsv`；
- 覆盖矩阵 §4 引导句与表格内「断言编号集合来源」列**不得互相矛盾**；
- `CONTRACT_COVERAGE_V3.csv` 出现处，必须明确标注为「载体对照表 / 不含断言编号」。

### 2.2 断言编号可机械取到
- 按 `ASSERTION_INDEX.tsv` 的 `contract` 过滤，能取到 30 条全集；
- `N-B5-01` / `N-B5-03` / `N-B5-05` 三条负例的输入集合**路径明确、无需人工拼装**。

### 2.3 契约 ID 映射表
- 两份文件**各含一份** A1/A2/A3 ↔ RC-01/RC-02/RC-03 映射表；
- 映射的题集与条数与源文件一致（A1↔RC-01 Q01/Q03/Q07=9；A2↔RC-02 Q02/Q05/Q08=12；A3↔RC-03 Q04/Q06/Q07=9）；
- 显式注明唯一性三元组为 `(contract, assertion, question)`，且说明 `A1/D1` 跨题复用 3 次**不是重复编号**。

### 2.4 两层口径分离
- 文中显式区分「断言维度（30 条，源于 PC 卡 + TSV）」与「契约路径错误码（CSV `error_codes`）」；
- 明确写出 RC-02「4 断言维度 vs 5 错误码」为口径差异、非缺断言；
- 断言维度来源可追溯到 `candidate_pattern_cards/PC-01R`（D1–D3）/ `PC-02R`（D1–D4）/ `PC-03R`（D1–D3）。

### 2.5 硬矛盾 2 零残留（回归）
- 全两文件 grep：`Lean` / `lean` / `Mathlib` / `mathlib` / `P1` 均须 **0 命中**；
- 「假锚」的出现处必须全部是 B5 fail-closed 机制本体。

### 2.6 未夹带改动（回归）
- 覆盖矩阵 §1/§2/§3/§5（除状态行）与任务卡除 §4 及文档头外，**不得有实质改动**；
- 不得出现 `a2a_vec/hard_rule/` 的任何实际文件（代码属 T2-2 起）；
- `CONTRACT_COVERAGE_V3.csv`、`ASSERTION_INDEX.tsv`、`candidate_pattern_cards/PC-*.md` 三份证据源**必须字节未变**。

## 3. 必做机械核查（须实跑并贴真实输出）
```bash
# ① 断言编号总数与分布（期望 A1:9 / A2:12 / A3:9，合计 30）
awk -F'\t' 'NR>1{c[$2]++} END{for(k in c) print k, c[k]}' RE_SKELETON_20261204/R3/evidence/ASSERTION_INDEX.tsv
# ② 三元组唯一性（期望无输出）
awk -F'\t' 'NR>1{print $2"/"$3"/"$1}' RE_SKELETON_20261204/R3/evidence/ASSERTION_INDEX.tsv | sort | uniq -d
# ③ 三份证据源字节未变（对照 SHA 基线）
python3 gen_manifest_sha256.py --verify MANIFEST_SHA256_20261204.txt
# ④ 硬矛盾 2 零残留（期望全 0）
grep -c "Lean\|Mathlib\|P1" A2A-VEC/M4a_任务卡_20261204.md A2A-VEC/M4a_覆盖矩阵_20261204.md
# ⑤ hard_rule/ 仍未创建（期望 Not Found）
ls a2a_vec/hard_rule/
```

## 4. 审计结论输出格式
- 返回 **必核项逐条对照表（文件:行号）** + **上述 5 项机械核查的真实输出** + 最终裁决：
  `APPROVED` 或 `REJECTED`；
- 任一必核项不通过 ⇒ `REJECTED`，并列出必须回炉的条目。
```

---

## 附：审计方派单依据（SCNet 可复核，不必逐条重查）

- 复核意见全文：`M4a任务卡v0.9_独立复核意见_20261205.md`（审计方只读复核，含完整证据表与精确行号）；
- 关键复算命令（审计方已跑，结论可复用）：
  ```bash
  awk -F'\t' 'NR>1{c[$2]++} END{for(k in c) print k, c[k]}' RE_SKELETON_20261204/R3/evidence/ASSERTION_INDEX.tsv
  awk -F'\t' 'NR>1{print $2"/"$3"/"$1}' RE_SKELETON_20261204/R3/evidence/ASSERTION_INDEX.tsv | sort | uniq -d
  wc -l RE_SKELETON_20261204/CONTRACT_COVERAGE_V3.csv
  ```
- 派单方不代改的理由：三权分立（起草 SCNet / 审查 Qoder / 复算验收 WorkBuddy），审计方直接改稿会使独立盲审失效。

**审计方边界声明**：本工单为**只读核查后派单**，审计方未修改任务卡、覆盖矩阵、CSV、TSV、PC 卡或任何 `RE_SKELETON_20261204/` 下文件；未创建 `hard_rule/`；未触碰生产台账、`eval/RUN.lock`、正式题库、`candidate`/`golden_v22`、A2A-VEC v5 冻结件；`pattern_lib/` 仍未建；M4 正式跑批（T3-7）未启动。
