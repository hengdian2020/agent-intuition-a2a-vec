# HE-V5-CLOSEOUT-20261204 收口回执

- 派工：`[HE-V5-CLOSEOUT-20261204]`（Qoder v5 终审收口 + EPG 红线四件回灌）
- 日期：2026-12-04
- 范围：**只做收口，不新增功能、不做载体工作、不跑模型、不改 v5 判决链**
- v5 信任根：`e850e03d14ef717d2486380c2a0bd358c07ce87e2fb0465593d6f5859f154ac0`（179197 B）
- v5 `MANIFEST.sha256`：`0486ad361a5c13080fe6dcf139ff39d9d15391156a74a8650514920e8068d997`（86 条目）
- v5 包状态：**未重打、未改 MANIFEST、未改包内任何文件**（见 `V5_FROZEN_CHECK.log`）

---

## 0. 交付形态（先给结论）

本次全部收口件采用 **v5 包外 append-only** 形态：

| 件 | 位置 | 形态 |
|---|---|---|
| ① MANIFEST 零删除存档 | `MANIFEST_ZERO_DELETE.log` | 新增日志；不改 v5 包 |
| ② 80 log 更正与标注 | `corrections/original/` + `corrections/annotated/` | **包外副本**；v5 原文件冻结 |
| ③ EPG 红线四件 | `epg_redline/` + `EPG_REDLINE_RECEIPT_20261204.md` | 包外源文件 + stdout |
| ④ R1–R3 任务卡增补 | `receipts/M4_TASK_CARD_CARRIER_AGNOSTIC.md` | 包外完整副本 + §8 增补 |
| ⑤ C1_CARD_GAP 挂账 | `GAPS.md` | 包外叠加件；v5 原 `GAPS.md` 冻结 |

**理由**：Qoder 要的是可核 stdout 与可执行残余，并未要求重打 v5；重打会改变已登记信任根与 MANIFEST，触发全量重审。故按 §2.5 的优先项，以**包外 append-only 更正/增补件**交付，并在本回执逐项写明映射。若 Qoder 要求入包，则下一版 `v6` 全量重审时逐字并入；本回执不把包外件冒充为 v5 包内件。

---

## ① MANIFEST 零删除（审计方 stdout 存档 + 本机复跑）

审计方原始 stdout 已原文存档，并附本机独立复跑：

```text
=== Qoder-provided audit stdout (archived) ===
$ awk '{print $2}' <v4.1 MANIFEST> | sort > /tmp/m41.txt ; awk '{print $2}' <v5 MANIFEST> | sort > /tmp/m5.txt
  v4.1 条目 67 | v5 条目 86
$ comm -23 /tmp/m41.txt /tmp/m5.txt
  [空=零删除]

=== local independent re-run ===
v4.1_entries=      67
v5_entries=      86
$ comm -23 <(awk {print $2} v4.1/MANIFEST | sort) <(awk {print $2} v5/MANIFEST | sort)
[空=零删除]
comm_rc=0
```

- 全文：`MANIFEST_ZERO_DELETE.log`，sha256 `0817000d774b3489d3f173052e285a6d736483644e70e7bb1920010c4ba8d585`
- 结论：**零删除成立**；86 条目相对 67 条目只增不减。

---

## ② `M4_BASELINE_80_ONCE.log.sha256` 修正 + 80 log 首尾标注

### 2.1 修正前后

| 项 | 观测 |
|---|---|
| v5 包内原 `.sha256` | 65 B；裸 hash + 换行；`shasum -c` 不能按标准格式读取 |
| 原日志 sha256 | `4b0b9220af43e2bc8041fc70d79e1cc662da694d7c90892fb8aea981ba7ee365`（与既有值一致，未变） |
| 修正件（format-only 副本） | `corrections/original/evidence/M4_BASELINE_80_ONCE.log` + `.sha256` |
| 标注件（首尾各一行） | `corrections/annotated/evidence/M4_BASELINE_80_ONCE.log` + `.sha256` |
| 标注件新 sha256 | `ca09c4b6a9bd54814fab3783e53d386d465a079f2cc3edd5ea8d5b8df03b0b82` |

`.sha256` 采用标准 `\<hash\>  \<相对路径\>`；从含 `evidence/` 的 corrections 子根（`original/` 或 `annotated/`）执行 Qoder 给的命令：

```text
$ cd .../HE_V5_CLOSEOUT_20261204/corrections/original
$ shasum -a 256 -c evidence/M4_BASELINE_80_ONCE.log.sha256
evidence/M4_BASELINE_80_ONCE.log: OK
original_rc=0

$ cd .../HE_V5_CLOSEOUT_20261204/corrections/annotated
$ shasum -a 256 -c evidence/M4_BASELINE_80_ONCE.log.sha256
evidence/M4_BASELINE_80_ONCE.log: OK
annotated_rc=0
```

> 说明：`shasum -c` 按 **当前工作目录** 解析清单里的路径；为了让 Qoder 的 `.../evidence/...sha256` 命令可直接通过，清单行写的是 `evidence/M4_BASELINE_80_ONCE.log`。若在 `evidence/` 目录内执行，等价于裸文件名 `M4_BASELINE_80_ONCE.log`。两份副本均未改 v5 包内文件。

### 2.2 首尾标注（append-only）

第一行：

```text
[role] v4.1 对照基线运行（80/80）；仅作历史对照，不得进入任何 v5 判决链。
```

最后一行：

```text
[role] v5 判决链只倚重 84/84 那次。
```

- 原日志输出行未改写；只在首尾各加一行 `[role]` 标注。
- 首尾原文：`corrections/ANNOTATION_HEAD_TAIL.log`（sha `65b0f77392b6785eb3dd9a148685d63cf5073c6e68029f66228dd384aeaa73de`）
- 校验全文：`corrections/SHA_CHECK.log`（sha `933345c58debefb61901f665f286c895dcc0a29b38af0054ab2e584b3b984e5c`）
- **80 log 仍只作 v4.1 对照**，不进入任何 v5 判决链；v5 只倚重 84/84 那次。

---

## ③ EPG 红线四件回灌（摘要）

完整回执：`EPG_REDLINE_RECEIPT_20261204.md`（sha `b65b8aa7bd752c5198416d8b93fcf801ca0d0f3494a10aa59c94bd7788589483`）。

| 件 | 结果 | 关键 stdout / sha |
|---|---|---|
| ① 源修正 | `run_arms.py` 最终 sha `b27c633f8019d25f2c682a9f7706c952a157d26a789f7ebdfca887512eb16992`；`build_command`/`build_runner_command` 默认 `dev`；`record_run` 显式下传 `pool_kind`；默认执行路径 holdout 缺 `--pool-kind` → rc=2，目标台账不存在 | `epg_redline/run_arms.py`；`FAIL_CLOSED_DEFAULT_CHECK.log` |
| ② 关线变异 | 删掉 `build_command(... pool_kind)` 实参 → `test_run_arms_pool_kind.py` 的显式传值负例 `FAILED`，`mutation_rc=1`；生产副本 322/322 | `epg_redline/MUTATION_PROBE_FINAL.log`（`6fc7c65b…e799`） |
| ③ 48 条 = 48 dev / 0 holdout | `--pool dev` = 48；`--pool holdout` = 0；目标台账 ABSENT；显式 holdout 对照 4/4 | `POOLFIX48_FINAL.log`（`23d5dfa4…a6ae`）；`POOLFIX_HOLDOUT_FINAL.log`（`2a875e21…42a1`） |
| ④ 执行未发生 | 48 条 holdout 命令来自 `seg1_dryrun.log` 的 DRY-RUN（“0 次写入”）；`logs/skill_events.jsonl` ABSENT；R-SELFTEST 无台账记录、运行目录无 claim/transcript/postrun/recon_report/validator；生产台账 4 行；`holdout_round=3` 未变 | `EXECUTION_EVIDENCE.log`（`b2ab16ea…6427`） |

- 全量测试：`FULL_TESTS_FINAL.log`（`940e39a3…23ad`），**322/322 通过，rc=0**。
- 48 条最终检查：`FINAL_48_CHECK.log`（`ba09f13d…4351`）。
- 结论：**48 条 holdout 命令未执行，holdout 未消耗，无需 void**；不写“据 SCNet 报告 = 已实证”。

---

## ④ R1–R3 写入任务卡（包外完整副本 + §8）

- 副本：`receipts/M4_TASK_CARD_CARRIER_AGNOSTIC.md`（sha `e12bd1df5595834bd4663f45b139d1102badf289ef6b81ee0c277eb31b991f68`）
- 追加 §8：R1 / R2 / R3，并写明 **任一不满足 → HG-4 在 M4 收口时判 `FAILED`，追溯撤销**。
  - **R1**：M4 真实跑批装载 records 必须且只能经 `load_eval_records`；不得旁路。
  - **R2**：M4 交付时在**真实跑批入口**做篡改 pair 负例；并对 runner 调用点做关线变异（关线 → 该负例必须 `FAILED`）。仅 loader 层探针不够。
  - **R3**：M4 交付时附两条静态 `grep` stdout；第一条非测试 `EvalRecord(` 仅 `record_loader.py` 一处；第二条出现**跑批模块**。
- R3 当前证据：`R3_STATIC_EVIDENCE.log`（sha `4201337faf6646fa8e6064edc77accc906dc532d2b42e3474d0677f207504b46`）
  - 第一条：计数 **1**（`record_loader.py:141`）——唯一构造点成立。
  - 第二条：计数 **4**（loader/CLI/导出），**跑批模块尚未建立**——R3 作为 M4 交付时条件挂账，不勾选。
- **HG-4 仍为 `REGISTERED`，不得升 `CLOSED`**；R1–R3 是 M4 收口条件，不是当前完成声明。

---

## ⑤ `C1_CARD_GAP` 挂账

- 叠加件：`GAPS.md`（sha `e74100f64a2a497a68a86af6eec05aab2aa53c5637e1cbbd288c4d010becc475`）
- 新增行：

```text
| C1_CARD_GAP | OPEN_TRACKED | 24/24 双向映射已足（按唯一测试名覆盖）；「任务卡原件自身 24/24」未做，原因：不改封板件，需另开修订单。不阻断 v5 登记与 M4 前置，但未决；若 M4 任务卡要求引用封板原件的 24/24，须先开修订单。 |
```

- 结论：不静默消失；**不阻断** v5 登记/M4 前置，但保持 `OPEN_TRACKED`。

---

## D. 日志—源 sha 声明级绑定（Qoder D 项）

六份 FINAL.log 均已在末尾**追加一行**，既有输出行未改写。此处是**声明级绑定**，不是生成证明：**声明级绑定已补，生成级绑定待运行时自证或重生成。**

```text
[provenance] 本日志由 run_arms.py sha256 = b27c633f8019d25f2c682a9f7706c952a157d26a789f7ebdfca887512eb16992 生成
```

| 日志 | 追加后 sha256 |
|---|---|
| `epg_redline/POOLFIX48_FINAL.log` | `23d5dfa4d9b3d542e0d0c49ff2aa7a76393167af32ef014243d88a8e0ab3a6ae` |
| `epg_redline/POOLFIX_HOLDOUT_FINAL.log` | `2a875e21822e619125677a84a42eedacf5bc0f6839b206a2f9366cd0c1d142a1` |
| `epg_redline/MUTATION_PROBE_FINAL.log` | `6fc7c65bba14e881e1a454dc3c0b6ec459b411e3959fa8f47a4343a70d8fe799` |
| `epg_redline/FAIL_CLOSED_DEFAULT.log` | `a0d2dbde50182f0583fc4d7aa9e9555db99e6e1eded191e9bb8534b35316f811` |
| `epg_redline/FULL_TESTS_FINAL.log` | `940e39a3105d45a05aa9f5ce67d958a342658748e20d65e59ce727a8bb5323ad` |
| `epg_redline/EXECUTION_EVIDENCE.log` | `b2ab16ea3adf4200f63ff565259f7651615fdf9fe2bab5fa908d43a74ef56427` |

- 源 sha：`b27c633f8019d25f2c682a9f7706c952a157d26a789f7ebdfca887512eb16992`；源路径：`/Users/apple/.sclaw/workspace/agent_sop/eval/validators/run_arms.py`；收口副本：`epg_redline/run_arms.py`。
- 完整映射表：`epg_redline/SOURCE_SHA_BINDING.md`（sha `20f47f53c79b88335805d749e92b5327ac4df0479301f59f90c542ab50c846ff`）。
- 追加前后差异：`epg_redline/PROVENANCE_APPEND.log`；Qoder 同款 grep：`epg_redline/SOURCE_SHA_BINDING_CHECK.log`。
- `EXECUTION_EVIDENCE.log` 是 shell 证据扫描；其 provenance 行绑定生成时工作树源，不表示由 `run_arms.py` 调用产生（表内已注明）。
- 生成级自证路径已在新版实际执行并留证：`epg_redline/run_arms_selfsha.py`，sha `e42639ca0ed1e18f0b9da0ea9bd81a70d74441b74669c7c579b56b5ce7f01d4e`；实际运行首行 `[provenance] run_arms_selfsha.py sha256 = e42639ca…1d4e  (self-reported at runtime; path=…/run_arms_selfsha.py)`；`SELF_SHA_VERIFY.log` 显示 `MATCH=YES`、`target_ledger=ABSENT`。旧版 `run_arms.py` 仍为 b27，未改动。
- 旧六份日志**未重生成**，仍封顶为**声明级绑定**；新版自证路径已实际执行并留证，但不得据此把旧六份升格为生成级。

## E. `M4_BASELINE_80_ONCE.log.sha256` 三态字节口径（Qoder E 项）

| 文件 | 实字节数 | 本文件 sha256 | 内容 |
|---|---:|---|---|
| `corrections/original_65B/M4_BASELINE_80_ONCE.log.sha256` | **65** | `70567cc3ee5a5333a98c3cda93d0de62626f64307c0c9bdd5ff250e55c35c6fe` | **v5 原版逐字节副本**：裸 hash + LF，无文件名；`shasum -c` 不能校验 |
| `corrections/original/evidence/M4_BASELINE_80_ONCE.log.sha256` | **99** | `fb1351ab38b201b07591912d39f9136983ba0c0f233d52b6ebe6cbb455a46078` | 格式修正版：`<hash>  evidence/M4_BASELINE_80_ONCE.log` |
| `corrections/annotated/evidence/M4_BASELINE_80_ONCE.log.sha256` | **99** | `3f3fe0bd8972e45ff7f99903ef884b203c8b8019495301468734858adec0ab4b` | 首尾加 `[role]` 标注版的校验清单 |

对应日志：

| 文件 | 实字节数 | sha256 |
|---|---:|---|
| `corrections/original/evidence/M4_BASELINE_80_ONCE.log` | 6239 | `4b0b9220af43e2bc8041fc70d79e1cc662da694d7c90892fb8aea981ba7ee365` |
| `corrections/annotated/evidence/M4_BASELINE_80_ONCE.log` | 6386 | `ca09c4b6a9bd54814fab3783e53d386d465a079f2cc3edd5ea8d5b8df03b0b82` |

- 三态关系与命令：`corrections/README.md`（sha `762ed8e8f6171800055b942295cf447304cf685ddb6e0cb15290987e8d648126`）。
- 字节与 sha 原始 stdout：`corrections/BYTE_SHA_TABLE.log`（sha `18540d76355c074475f5879c66e805ec0fbff36a7c37179e746b282920fccf80`）。
- 65B 原版 `shasum -c` 行为：`corrections/ORIGINAL_65B_CHECK.log`（sha `c1b8836e8f7cd7b4e8d2419c21a0a6f755fd7dbf35ba15b87003ae1670007c70`）：`no properly formatted SHA checksum lines found`，`rc=1`。
- 结论：**65B 裸哈希原版**、**99B 格式修正版**、**标注版**已分开留证；此前的 99B/65B 混称按审计方更正处理。

## F. 下一版残留（本轮不实现）

`EPG_RESIDUAL_POOL_DEFAULT`：fail-closed 只校验“是否显式 `--pool-kind`”，未校验 kind 与 `--pool` 文件类别的一致性。显式 `--pool-kind holdout` + 默认 HLD 文件仍合法。**收窄 ①**：`:222` 守卫带 `commit and` 前置——该守卫仅覆盖 commit 路径；非 commit 路径靠『默认值已改 dev』兜底，而非守卫本身。**收窄 ②**：下一版修法建议应为「由 `--pool` 文件内容/路径推导池类别，与 `--pool-kind` 交叉校验，不一致即拒绝，不区分 commit/dry-run」。状态：`OPEN_TRACKED`（`GAPS.md`）；本轮不阻断、不实现。

## 3. 未改动 / 未越界核对

- `eval/RUN.lock`：未改；`holdout_round=3` 未变。
- 生产台账 / holdout / candidate / golden_v22：未写、未改。
- 既有命令生成逻辑：只做默认值与 fail-closed 保护；未为凑 48 条删除或改写。
- v5 包：zip sha `e850e03d…4ac0`；MANIFEST `0486ad36…d997`；包内 `M4_BASELINE_80_ONCE.log` 仍为 `4b0b…e365`；包内任务卡仍为 `37306853…9183`；包内 `GAPS.md` 仍为 `4ab2f330…c30`。见 `V5_FROZEN_CHECK.log`。
- 未新增功能、未做载体工作、未跑模型、未消耗 holdout。

---

## 4. 交付清单（closeout 目录）

```text
HE_V5_CLOSEOUT_20261204/
├── HE_V5_CLOSEOUT_RECEIPT_20261204.md      # 本回执
├── EPG_REDLINE_RECEIPT_20261204.md         # EPG 四件全文
├── MANIFEST_ZERO_DELETE.log                # ① 零删除
├── R3_STATIC_EVIDENCE.log                  # ④ R3 当前静态证据
├── GAPS.md                                 # ⑤ C1_CARD_GAP 叠加
├── V5_FROZEN_CHECK.log                     # v5 未改核对
├── corrections/
│   ├── original/evidence/M4_BASELINE_80_ONCE.log(.sha256)
│   ├── annotated/evidence/M4_BASELINE_80_ONCE.log(.sha256)
│   ├── SHA_CHECK.log
│   └── ANNOTATION_HEAD_TAIL.log
├── epg_redline/
│   ├── run_arms.py
│   ├── test_run_arms_pool_kind.py
│   ├── FAIL_CLOSED_DEFAULT.log / FAIL_CLOSED_DEFAULT_CHECK.log
│   ├── MUTATION_PROBE_FINAL.log / MUTATED_run_arms.py
│   ├── POOLFIX48_FINAL.log / POOLFIX_HOLDOUT_FINAL.log / FINAL_48_CHECK.log
│   ├── EXECUTION_EVIDENCE.log
│   └── FULL_TESTS_FINAL.log
└── receipts/
    └── M4_TASK_CARD_CARRIER_AGNOSTIC.md    # ④ 含 R1–R3 §8
```
