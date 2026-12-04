# A2A-VEC M4 任务卡（载体无关部分）

| 字段 | 值 |
|---|---|
| 卡片 ID | `HE-M4-TASKCARD-CARRIER-AGNOSTIC-v0.1` |
| 日期 | 2026-12-04 |
| 状态 | `DRAFT_CARRIER_AGNOSTIC`；**不表示 M4 已开工** |
| 依据 | Qoder v4.1 终审 `FINAL_PASS`；何工 2026-12-04 `HE-M4-PRECONDITION-20261204` 派工 |
| 载体 | **未选定**；本卡不选载体、不建 Lean 题库、不造真实题池 |
| 可替换范围 | 仅载体无关段；载体相关段见 §5，**待何工批载体后以 append-only 增补** |

## 1. M4 阶段定义

M4 是**在何工批准载体并完成 D 组增补之后**，对选定载体执行“冻结题池 → dev/holdout 分层评测 → 记录级溯源 → 指标与毕业判定 → 结果封板”的阶段。

M4 的**入口**不是本卡发布，而是：

1. §2 的四组前置全部有可复核留证；
2. §5 载体相关段已经何工批准并以 append-only 增补；
3. 何工明确下达 M4 开工指令。

M4 的**出口**（阶段完成）至少要求：真实题池已按 HG-5 完成三方对账；真实 records 经 HG-4 加载路径装载；测试计数只增不减；指标与毕业判定可按预注册复跑；结果与未改动声明入新快照。上述是阶段定义，不是本卡对结果的预支。

## 2. 四组开工前置、验证方式与留证位置

> 口径：`M4 开工前置 = 何工三硬门槛 + 0.2 硬规则层 + M4-HG-4 + M4-HG-5`。  
> 本卡只规定验证形态与留证位置，不重命名何工原件，不把任一项写成“已完成”。

| # | 前置组 | 验证方式 | 留证位置 | 当前状态 |
|---:|---|---|---|---|
| P1 | **何工三硬门槛**（三条；名称与判据以何工批复原件为准，本卡不自行改写） | 三条逐条给出：可复跑命令/检查项 + 对应原件或回执 + 脚本实算 sha + stdout 原文；三条均有独立证据才可勾选 | `receipts/` 下逐条回执；`evidence/` 下 stdout 与 sha 文件 | 按何工原件执行；本 v5 不重做、不冒充 |
| P2 | **0.2 硬规则层** | 规则层的载体相关接线、规则覆盖用例、越权/冲突拒绝路径均有具名验证；真实题池对账后再进入 eval | 待 D 组 append-only 增补后登记；当前位置为 `receipts/M4_TASK_CARD_CARRIER_AGNOSTIC.md` §5 | **未接线**；D 组待批，不得写成已接 |
| P3 | **M4-HG-4 加载器接线及其负例** | 在唯一执行侧加载路径调用 `verify_pair_sha256()`；加载时拒绝字段篡改、缺 sha、fixture 误作 eval 输入；双变异探针两轮 stdout 留档 | `snapshot/a2a_vec/m3/record_loader.py:82-101`（校验）、`:104-142`（加载）、`:122-123`（fixture 拒绝）；`snapshot/a2a_vec/tests/test_m4_hg4.py:49-84`；`evidence/HG4_DOUBLE_MUTATION.log` | `REGISTERED`（已实现并留证；**不表示 M4 已完成**） |
| P4 | **M4-HG-5 真实题池三方对账** | 真实 records 引入后、任何 eval 前，用通用脚本对“自声明 ↔ 独立重算 ↔ EVAL_RECORDS”逐条对账，要求 0 不一致、0 空字段；stdout 原文入 receipts | `evidence/PAIR_SHA_RECON.py`；用法 `receipts/HG5_PAIR_RECON_USAGE.md`；80 行自检 `evidence/HG5_SELFTEST.log` | `REGISTERED`（机制就位；**真实题池未引入，未做真实题池对账**） |

### P1 的留证格式（统一）

每条门槛一个独立回执，回执必须含：执行命令、时间戳、退出码、stdout 原文、脚本实算 sha。禁止手填 sha；禁止用“已看过/已确认”代替 stdout。P1 的具体三条名称不在本卡内改写；若何工原件与本节编号不一致，以何工原件为准并以 append-only 更正。

### P2 的边界

0.2 硬规则层属于 D 组（载体相关）。本卡只登记“未接线”的事实与未来留证接口；不填规则名、不填题池、不填预算、不填臂定义。

## 3. 计数基线

- v4.1 基线：**80** 条（`M4_RESULT.log`，`Ran 80 tests`，rc=0）。
- v5 当前：**84** 条 = 80 + 4（`test_m4_hg4.py` 新增 4 条；`test_m3.py` 未改）。
- M4 计数规则：**80 + N，只增不减**；不得删除、合并、重命名既有 80 条，不得用别名/跳过凑数。
- 每一次 M4 相关变更都要在回执中给出“新增 N + 当前总数 + 全量运行 stdout”；新增负例必须能在接线被关闭时改变结果、接线恢复后全量通过（双变异探针）。

## 4. C2 边界句的引用规则

> **C2 闭合边界：结构夹具与记录完整性闭合，不含运行期篡改报警。**

引用规则：

1. 任何写 `C2 CLOSED` 的句子，**必须同时带本边界句**；不得只写“C2 CLOSED”。
2. 本句是**边界句**，不是 M4 门禁通过句，也不是“运行期篡改报警已验收”句。
3. M4-HG-4 的加载器接线是 M4 前置，不追溯改写、不废止本句；不得用接线完成来把 C2 边界扩成“运行期全链报警”。
4. 后续任务卡、回执、对外说明均按本句原文引用；不得改写、缩写或删除“不含运行期篡改报警”。

## 5. 载体相关段（待何工批载体后以 append-only 增补）

**状态：`PENDING_CARRIER_APPROVAL`。以下仅为占位，不含任何载体选择或实现内容。**

| 占位项 | 内容 |
|---|---|
| 载体名称/版本/来源 | `TBD_AFTER_HE_APPROVAL` |
| 题池规格（dev/holdout/boundary） | `TBD_AFTER_HE_APPROVAL` |
| 0.2 硬规则层接线 | `TBD_AFTER_HE_APPROVAL` |
| 交接侧车等价物（题面 sha / 求解耗时 / 编译器 rc） | `TBD_AFTER_HE_APPROVAL` |
| 预算、轮次、臂定义 | `TBD_AFTER_HE_APPROVAL` |
| 预注册与隔离门变更 | `TBD_AFTER_HE_APPROVAL` |

> 本段不得由执行方自行填写。何工批准载体后，以**新 append-only 增补件**写入，并重新计算本卡与快照 sha；不得覆盖本卡原文。

## 6. 开工判定与停止条件

| 条件 | 判定 |
|---|---|
| P1–P4 全部有留证 | 仍不等于开工；还须 §5 经何工批准并 append-only 增补 |
| §5 未批准 | **`M4_NOT_OPEN`**；不得跑真实 eval、不得消耗 holdout、不得造题池 |
| 任一前置缺证据 | 停在缺证据项；不得以“已完成”措辞绕过 |
| C2 边界句被省略 | 回执不合格；补回原文后重签 |

## 7. 本卡不包含

- 不选载体、不建 Lean 新题库、不造真实题池、不填预算/臂定义；
- 不宣布 M4 开工；
- 不改写 C2 边界句；
- 不替代 P1–P4 的原始回执，只提供任务卡级索引。

---

## 8. Qoder v5 收口追加：HG-4 三条可执行残余 R1–R3

> 本 §8 是 **v5 closeout append-only 增补**。v5 zip 内的同名任务卡保持冻结；本件为包外可核版本，待下一版入包时逐字合并。
> 性质：**条件性残余**，不是 HG-4 的完成声明。HG-4 仍为 `REGISTERED`，不得升 `CLOSED`。

**总约束：R1、R2、R3 任一不满足 → HG-4 在 M4 收口时判 `FAILED`，并追溯撤销 HG-4 的 REGISTERED 结论。**

| ID | 可执行残余 | 当前状态 |
|---|---|---|
| **R1** | M4 真实跑批装载 records **必须且只能**经 `load_eval_records`；不得另开 JSONL→EvalRecord 旁路。 | `M4_DELIVERY_CONDITION`（跑批模块未建立，尚无可核调用点） |
| **R2** | M4 交付时在**真实跑批入口**做负例探针：篡改 pair 经真实 runner 进入 → 必须拒绝；并对 runner 调用点做一次**关线变异**（关线 → 该负例必须 `FAILED`）。**仅 loader 层探针不够。** | `M4_DELIVERY_CONDITION`（当前只有 loader 层探针，不能替代 runner 入口探针） |
| **R3** | M4 交付时附**静态单入口证据**，回灌两条 `grep` 的 stdout：<br>`grep -rn "EvalRecord(" snapshot/a2a_vec --include='*.py' \| grep -v tests`<br>`grep -rn "load_eval_records" snapshot/a2a_vec --include='*.py' \| grep -v tests`<br>预期：非测试代码构造 `EvalRecord` **仅 `record_loader.py` 一处**；**跑批模块**出现在第二条输出中。 | `PARTIAL`：第一条唯一构造点已满足；第二条目前只有 loader/CLI/导出，**跑批模块尚未建立**（载体未批、跑批未开始） |

### R3 当前静态证据（2026-12-04）

```text
$ grep -rn "EvalRecord(" snapshot/a2a_vec --include='*.py' | grep -v tests
a2a_vec/m3/record_loader.py:141:        loaded.append(EvalRecord(**kwargs))

$ grep -rn "load_eval_records" snapshot/a2a_vec --include='*.py' | grep -v tests
a2a_vec/m3/record_loader.py:104:def load_eval_records(records_path: str, pairs_path: str) -> List[EvalRecord]:
a2a_vec/m3/record_loader.py:151:        loaded = load_eval_records(args.records, args.pairs)
a2a_vec/m3/__init__.py:8:from a2a_vec.m3.record_loader import RecordLoadError, load_eval_records  # noqa: F401
a2a_vec/m3/__init__.py:22:    "load_eval_records",
```

- 第一条：计数 **1**，唯一构造点成立。
- 第二条：计数 **4**，均为 loader/CLI/导出；**没有跑批模块**。因此 R3 不能现在勾选，只能作为 M4 交付时条件。
- 完整 stdout：`R3_STATIC_EVIDENCE.log`。

### R1/R2 的留证接口（M4 交付时）

- R1：跑批入口源码 + `grep -rn "load_eval_records"` 命中该入口；不得有旁路 `EvalRecord(`。
- R2：真实 runner 入口负例 stdout（篡改 pair → 拒绝）+ runner 调用点关线变异两轮 stdout（关线轮该负例必须 `FAILED`，恢复轮通过）。
- 任一缺证据：HG-4 在 M4 收口判 `FAILED`，追溯撤销 REGISTERED；不得以 loader 层 4 条用例替代。
