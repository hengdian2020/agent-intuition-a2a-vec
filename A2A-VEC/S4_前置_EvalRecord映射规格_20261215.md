# S4 前置：EvalRecord 映射规格（a2a_vec.eval_record/1）

- 日期：2026-12-15
- 范围：S4 正式跑批前的 EvalRecord 接线；**不是** S4 开工令
- 唯一构造/校验路径：`a2a_vec/m3/record_loader.py::load_eval_records`
- 配对哈希：`a2a_vec/m3/pair_provenance.py::compute_pair_sha256`
- 生成器：`A2A-VEC/scripts/build_eval_records.py`
- 真实入口：`agent_sop/eval/validators/derive_metrics.py::s4_record_check`（`--mode s4`）

## 1. 原则

1. **不得编造字段**：源中有值才搬运；源中没有的字段标 `NO_SOURCE`，不默认、不推断。
2. **mode 不从 arm 推断**：EPG `exp_meta.arm=A/B/C` 是检索/消融臂，不是 S1/S2 的
   `exploit/explore` 闸门；不得把 A 当 exploit、B/C 当 explore。
3. **pair_sha256 只由 pair 四字段实算**，不从 record 回填、不手填。
4. `EvalRecord(...)` 构造只允许出现在 `record_loader.py`；生成器只写 JSON，
   再由 loader 构造与校验。
5. 源缺必填 `mode` 时生成器拒绝（`NO_SOURCE_MODE`），不能“先写一个默认值再说”。

## 2. 逐字段映射

| EvalRecord 字段 | 类型/约束 | 来源 | 状态 |
|:--|:--|:--|:--|
| `record_schema` | 常量 | 生成器固定 `a2a_vec.eval_record/1` | 可生成 |
| `request_id` | 非空 str、唯一 | S4 原始记录 `request_id`；T3-7 台账可映射 `task_id` | 可生成/需 S4 唯一 |
| `mode` | `exploit` / `explore` | **S4 原始记录 `mode`**；T3-7 台账无此字段 | **NO_SOURCE（T3-7）** |
| `bypass` | bool | S4 原始记录 `bypass`；EvalRecord 有默认值但默认不等于实测 | NO_SOURCE（T3-7） |
| `s1_correct` | bool | S4 原始记录 `s1_correct`；`validator_rc` 不能代替 | NO_SOURCE（T3-7） |
| `s2_correct` | bool | S4 原始记录 `s2_correct` | NO_SOURCE（T3-7） |
| `s1_conf` | [0,1] float | S4 原始记录 `s1_conf` | NO_SOURCE（T3-7） |
| `tokens_hybrid` | int>=0 | S4 原始记录 `tokens_hybrid`；台账 `tokens` 是总量，不能冒名拆分 | NO_SOURCE（T3-7） |
| `tokens_sys2_only` | int>=0 | S4 原始记录 `tokens_sys2_only` | NO_SOURCE（T3-7） |
| `latency_hybrid_ms` | float | S4 原始记录 `latency_hybrid_ms` | NO_SOURCE（T3-7） |
| `latency_sys2_ms` | float | S4 原始记录 `latency_sys2_ms` | NO_SOURCE（T3-7） |
| `ood` | bool | S4 原始记录 `ood` | NO_SOURCE（T3-7） |
| `ood_intercepted` | bool | S4 原始记录 `ood_intercepted` | NO_SOURCE（T3-7） |
| `actual_contradiction` | bool | S4 原始记录 `actual_contradiction` | NO_SOURCE（T3-7） |
| `lsh_caught` | bool | S4 原始记录 `lsh_caught` | NO_SOURCE（T3-7） |
| `packet_id` | str | S4 原始记录 `packet_id` | NO_SOURCE（T3-7） |
| `packet_state_eff` | int | S4 原始记录 `packet_state_eff` | NO_SOURCE（T3-7） |
| `packet_status` | str | S4 原始记录 `packet_status` | NO_SOURCE（T3-7） |
| `packet_conf_eff` | float | S4 原始记录 `packet_conf_eff` | NO_SOURCE（T3-7） |
| `packet_expired` | bool | S4 原始记录 `packet_expired` | NO_SOURCE（T3-7） |
| `domain` | 任意可哈希 | pair 四字段之一；源 `domain` 必须与 pair 相等 | 可生成（pair） |
| `problem_class` | 任意可哈希 | S4 原始记录 `problem_class`；T3-7 可映射 `task_class`；必须与 pair 相等 | 可生成（T3-7 仅此项） |
| `pair_sha256` | 64 hex | `sha256(canonical_pair_json(pair))` | 可生成 |
| `synthetic` | bool | S4 原始记录 `synthetic`，缺省 false；自检样本显式 true/false | 可生成 |

### 2.1 `mode` / `bypass` / `s1` / `s2` 语义依据

- `mode` 是 M3 的**闸门分层**：`exploit` 表示可走 System-1 直出，`explore` 表示必须探索/不得绕过；
  与 EPG 的 A/B/C 检索臂正交。EPG 台账没有该字段，故 T3-7 数据不能直接生成 EvalRecord。
- `bypass` 是“本次是否实际绕过 System-1”的记录；`exploit` 允许 bypass，`explore` 禁止 bypass。
  EvalRecord 的 dataclass 默认值只是构造便利，**不能当作实测**；S4 必须在原始记录中显式给出。
- `s1_correct` / `s2_correct` 必须由评估器分别记录；`validator_rc` 是最终校验结果，不能拆成 S1/S2。
- `s1_conf` 是 System-1 置信度；台账没有，标 NO_SOURCE。

### 2.2 `PAIR_CONTENT_FIELDS` 派生规则

`pair_sha256` 只覆盖四个源字段：

```text
question, reference_answer, domain, problem_class
```

规范化（与 `pair_provenance.py` 逐字一致）：

```python
json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
```

UTF-8 编码后取 sha256。`request_id`、`pair_sha256`、时间戳、run 元数据**不进入**哈希。
生成器只接受 pair 行中的上述四字段；record 的 `domain`/`problem_class` 必须与 pair 相等，
否则 loader 抛 `PAIR_DIMENSION_MISMATCH`。若 pair 行声明了 `pair_sha256`，生成器会比对该声明值；
不一致直接拒绝（`PAIR_SHA_DECLARATION_MISMATCH`）。

## 3. T3-7 台账能提供什么

`EPG_RUN_LOGS/t37_formal_ledger_batch1/2.jsonl` 的有用字段：

- 顶层：`ts`、`event`、`task_id`、`task_class`、`forced`、`steps`、`tokens`、`validator_rc`、`detail`、`exp_meta`
- `exp_meta`：`round_id`、`case_id`、`arm`、`condition`、`lock_sha256`、`skill_version`、`model_observed`、`checker_sha256`、`runner_sha256`、`pool`

可映射：`request_id`（`task_id`）、`problem_class`（`task_class`）。
**不可映射**：`mode`、`bypass`、`s1/s2`、`s1_conf`、`tokens_hybrid/tokens_sys2_only`、`latency_*`、
`ood*`、`packet_*`、`domain`（台账没有 domain；`task_class` 不等于 domain）。
因此生成器对 T3-7 台账会以 `NO_SOURCE_MODE` 拒绝，而不是生成半真半假的记录。

## 4. 生成器行为

```bash
# 自检（内置合成样本，唯一路径 load_eval_records）
python3 A2A-VEC/scripts/build_eval_records.py --self-check

# 真实转换（S4 原始记录必须有 request_id/mode；pair 必须有四字段）
python3 A2A-VEC/scripts/build_eval_records.py \
  --source <s4_raw_records.jsonl> \
  --pairs <source_pairs.jsonl> \
  --out-dir <隔离输出目录>
```

默认输出目录：`A2A-VEC/S4_前置_接线输出_20261215/`（隔离，非生产 `eval/`）。
输出：`records.jsonl` + `pairs.jsonl`，按 `request_id` 排序；写临时文件后 `os.replace`。

## 5. 真实入口

`agent_sop/eval/validators/derive_metrics.py`：

- `s4_record_check(args)`：`--mode s4` 专用；只调用 `load_eval_records` 与 `compute_metrics`。
- `main()` 在 `--mode s4` 时先进入该函数；`prod`/`eval` 路径不变。
- 不传 `--mode s4` 时，不导入 `a2a_vec`、不改变旧输出。

```bash
python3 agent_sop/eval/validators/derive_metrics.py --mode s4 \
  --records <records.jsonl> --pairs <pairs.jsonl> --s4-out <report.json>
```

## 6. 未闭合项

- **没有任何 T3-7 台账字段能提供 `mode`**；S4 原始记录必须在评估器侧显式落 `mode` 与 S1/S2 字段。
  这是 HG-4 R1 的真实缺口，不用默认值掩盖。
- EvalRecord 没有 `boundary_id` / `boundary_version`；边界回退只能靠外部清单和 pair hash 观测，
  见 `S4_前置_边界变化安全回退验证用例设计_20261215.md` §5。

## 7. 生产改动、备份与 diff

- 生产文件：`/Users/apple/.sclaw/workspace/agent_sop/eval/validators/derive_metrics.py`
- 备份：`/Users/apple/.sclaw/workspace/agent_sop/eval/validators/derive_metrics.py.bak-20261215-pre-s4wire`
- 改前 sha256：`286d53985ddd6b57af77c92f39eb78bd83b3b2e18fbd4176a2b51bc94dff0499`（1184 行）
- 改后 sha256：`5e9bbcccb9f7032a241b8c1a456e9d9ec26537b288b8a611e66e82cc36c95fdc`（1245 行）
- diff：`A2A-VEC/S4_前置_derive_metrics_s4wire.diff`
- 入口行号：`s4_record_check` 定义在 1114 行；`load_eval_records` 调用在 1130 行；
  `if args.mode == "s4"` 分派在 1185 行。
- 向后兼容：未传 `--mode s4` 时不会 import `a2a_vec`，prod/eval 分支不变；
  既有 `derive_metrics.py` CLI 参数均保留，仅新增 `--records` / `--pairs` / `--s4-out`。
- `agent_sop/` 不是 git 仓库，生产文件不能进项目提交；因此项目源码提交包含本规格、生成器与
  上述 diff，生产文件本体 + 备份由基线清单（绝对路径）覆盖。
