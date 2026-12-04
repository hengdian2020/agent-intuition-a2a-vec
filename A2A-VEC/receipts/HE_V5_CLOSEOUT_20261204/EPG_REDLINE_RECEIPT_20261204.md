# EPG 红线四件回灌回执（v5 closeout）

- 回执：`HE-V5-CLOSEOUT-20261204` / EPG 红线四件
- 生成：2026-12-04
- 包形态：**v5 包外 append-only 回灌件**；v5 zip 不重打、MANIFEST 不改。下一版入包时逐字合并。
- 源文件（最终态）：`epg_redline/run_arms.py`，sha256 `b27c633f8019d25f2c682a9f7706c952a157d26a789f7ebdfca887512eb16992`
- 回归用例：`epg_redline/test_run_arms_pool_kind.py`，sha256 `f53a9eb08bdf21e58a757ba675751876da76f10062eac22adb3c5302dc441edc`
- 日志—源**声明级**绑定：`epg_redline/SOURCE_SHA_BINDING.md`，sha256 `20f47f53c79b88335805d749e92b5327ac4df0479301f59f90c542ab50c846ff`；六份 FINAL.log 已追加 provenance 行。**声明级绑定已补，生成级绑定待运行时自证或重生成。**
- 全量测试：`epg_redline/FULL_TESTS_FINAL.log`（322/322 通过，rc=0），sha256 `940e39a3105d45a05aa9f5ce67d958a342658748e20d65e59ce727a8bb5323ad`

---

## ① run_arms.py 传池值修正 + 源与 sha

### 修正点（最终源）

| 位置 | 内容 |
|---|---|
| `build_command` `:88-89` | `pool_kind="dev"` 默认；`:97` 生成 `--pool` 值 |
| `build_runner_command` `:109-110` | `pool_kind="dev"` 默认（不再以 holdout 为构造默认） |
| 显式下传 `:300-301` | `build_command(..., sys.executable, args.checker, args.claim_name, pool_kind)` |
| 显式下传 `:296-298` | `build_runner_command(..., pool_kind, fixtures_root)` |
| fail-closed `:221-225` | `commit` 且未显式 `--pool-kind` 且推断为 holdout → 立即 `return 2`，不进入 `lock_unsealed` / `record_run` |

### 默认路径 fail-closed 实测

不传 `--pool`（历史默认文件为 `golden_holdout.md`）、不传 `--pool-kind`、带 `--i-know-this-writes-ledger`：

```text
rc=2
[run_arms] 拒绝执行：holdout 池必须显式 --pool-kind holdout（fail-closed）
[run_arms] ⚠ 未给 --pool-kind，按文件名提示为 holdout（record_run 会显式记账）
--- target ledger ---
ABSENT
```

结论：默认路径在进入任何台账写入前被拒绝；目标台账不存在。完整 stdout：`epg_redline/FAIL_CLOSED_DEFAULT_CHECK.log`（`7ee079a418fd7673d012519e8bffedfd5ca1ff91ba1c0bd5a64e894cd4fd8ed2`）。

> 说明（不回避）：CLI 的 `--pool` **文件**参数仍保留历史默认 `golden_holdout.md`（`:162`），但 `pool_kind` 的构造默认已改为 `dev`，且真实执行 holdout 必须显式 `--pool-kind holdout`，否则 fail-closed。若 Qoder 要求把 `--pool` 的 CLI 默认也改为 `golden_dev.md`，需同步改现有以 HLD 为默认的用例；本回灌按“默认执行路径 fail-closed”处理，未改该 CLI 默认。

---

## D-2. 运行时自证（新增 `run_arms_selfsha.py`）

- 旧版 `epg_redline/run_arms.py`：sha `b27c633f8019d25f2c682a9f7706c952a157d26a789f7ebdfca887512eb16992`，本轮 EPG 红线复算版本，**未改动**。
- 新版 `epg_redline/run_arms_selfsha.py`：sha `e42639ca0ed1e18f0b9da0ea9bd81a70d74441b74669c7c579b56b5ce7f01d4e`；在 `main()` 入口用 `hashlib.sha256(Path(__file__).read_bytes())` 自算并打印，禁止硬编码。
- 实际运行 `SELF_SHA_RUNTIME.log` 首行：
  ```text
  [provenance] run_arms_selfsha.py sha256 = e42639ca0ed1e18f0b9da0ea9bd81a70d74441b74669c7c579b56b5ce7f01d4e  (self-reported at runtime; path=/Users/apple/.sclaw/workspace/agent_sop/eval/validators/run_arms_selfsha.py)
  ```
- `SELF_SHA_VERIFY.log`：`actual_sha == reported_sha`，`MATCH=YES`，`target_ledger=ABSENT`，`run_rc=0`。
- 旧六份 FINAL.log 仍是**声明级绑定**；生成级自证路径已在新版实际执行并留证，但旧六份未重生成、不据此升格。

## ② 关线变异探针（runner 调用点关线 → 负例必须 FAILED）

- 变异：把 `:300-301` 的 `pool_kind` 实参从 `build_command(...)` 调用中删除；其余不动。
- 变异副本：`epg_redline/MUTATED_run_arms.py`；diff 与 stdout 全文：`epg_redline/MUTATION_PROBE_FINAL.log`（`6fc7c65bba14e881e1a454dc3c0b6ec459b411e3959fa8f47a4343a70d8fe799`）。
- 在临时根内只跑 `test_run_arms_pool_kind.py`，原始 stdout 关键段：

```text
== test_run_arms_pool_kind.py（2 条）
   ok   test_build_command_defaults_to_dev

---- FAILED test_run_arms_pool_kind.py::test_run_arms_propagates_explicit_dev_and_holdout ----
Traceback (most recent call last):
  ...
AssertionError

合计 2 条，通过 1，失败 1
mutation_rc=1
```

判读：关线后，正是“显式传 dev/holdout”的回归负例被触发（`AssertionError`，`mutation_rc=1`）；未关线的生产副本 sha 仍为 `b27c633f…6992`，全量 322/322 通过。该探针满足“关线 → 负例必须 FAILED”，且不是只在 loader 层做。

---

## ③ 48 条 = 48 条 dev / 0 条 holdout + holdout 4/4 对照

最终 48 条命令（`R-POOLFIX-V5C2-20261204`，显式 `--pool-kind dev`，dry-run，目标为自检台账）：

```text
$ grep -c -- '--pool dev' POOLFIX48_FINAL.log
48
$ grep -c -- '--pool holdout' POOLFIX48_FINAL.log
0
[run_arms] dry-run 结束：48 条命令，0 次写入。要真正记账请加 --i-know-this-writes-ledger（且 RUN.lock 必须已封板）
--- target ledger ---
ABSENT
```

显式 holdout 对照（`HLD-01`，4 臂，显式 `--pool-kind holdout`，dry-run，目标为自检台账）：

```text
$ grep -c -- '--pool holdout' POOLFIX_HOLDOUT_FINAL.log
4
[run_arms] dry-run 结束：4 条命令，0 次写入。要真正记账请加 --i-know-this-writes-ledger（且 RUN.lock 必须已封板）
--- holdout target ledger ---
ABSENT
```

- 完整 stdout：`epg_redline/POOLFIX48_FINAL.log`（`23d5dfa4d9b3d542e0d0c49ff2aa7a76393167af32ef014243d88a8e0ab3a6ae`）、`epg_redline/POOLFIX_HOLDOUT_FINAL.log`（`2a875e21822e619125677a84a42eedacf5bc0f6839b206a2f9366cd0c1d142a1`）。
- 48 条来自 12 个 DEV case × 4 臂，命令级 `--pool dev`；无 holdout 行。
- 两条自检目标台账均未生成，证明本节只做命令生成，不写台账。

---

## ④ 执行未发生：48 条 holdout 命令的证据链

完整 stdout：`epg_redline/EXECUTION_EVIDENCE.log`（`b2ab16ea3adf4200f63ff565259f7651615fdf9fe2bab5fa908d43a74ef56427`）。

| 证据 | 观测 |
|---|---|
| 48 条 holdout 命令来源 | `seg1_dryrun.log` 的 DRY-RUN 输出；该日志明写“0 次写入” |
| 目标台账 `logs/skill_events.jsonl` | **不存在（ABSENT）** |
| `R-SELFTEST-20261204` 在台账中 | 无记录 |
| `R-SELFTEST-20261204` 运行目录 | claim/transcript/postrun/recon_report/validator 文件均为 0；其余 98 个文件均为输入目录内容 |
| 生产台账 `logs/skill_events.jsonl` | 4 行，sha `245d48b9…a671`，与基线一致 |
| `eval/RUN.lock` | sha `889007324f171b89d17e3612c839377c384f4d67026f264f7c453020bc921768`，`holdout_round=3` 未变 |
| 结果 | 48 条 holdout 命令**未执行**；holdout 未消耗；**无需 void**；无「已实证」表述 |

---

## 交付形态与理由

- 采用 **v5 包外 append-only 回灌**：`HE_V5_CLOSEOUT_20261204/epg_redline/`。
- 理由：Qoder 要求“红线不得凭报告闭合，须回灌四件”，但未要求重打 v5 包；重打会改变已登记信任根 `e850e03d…4ac0` 与 MANIFEST 86 条目，触发全量重审。包外回灌保留可核 stdout、源文件与 sha，且不产生“v5 已被修改”的歧义。
- 若 Qoder 要求入包：下一版 v6 全量重审时，将本回执四节与源文件逐字并入，不覆盖 v5。

---

## 下一版残留（本轮不实现）

`EPG_RESIDUAL_POOL_DEFAULT`：fail-closed 只校验“是否显式 `--pool-kind`”，未校验 kind 与 `--pool` 文件类别的一致性。**收窄 ①**：`:222` 守卫带 `commit and` 前置——该守卫仅覆盖 commit 路径；非 commit 路径靠『默认值已改 dev』兜底，而非守卫本身。**收窄 ②**：下一版修法建议应为「由 `--pool` 文件内容/路径推导池类别，与 `--pool-kind` 交叉校验，不一致即拒绝，不区分 commit/dry-run」。状态见 `GAPS.md`：`OPEN_TRACKED`；本轮不实现、不阻断。
