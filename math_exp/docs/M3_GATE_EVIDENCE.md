# M3 前硬门禁证据（math_exp）

日期：2026-12-02
范围：`/Users/apple/Desktop/Agent直觉培养/math_exp`
对应门禁：

1. 投毒环境负例须覆盖新 `type_ok` 路径：`shadowing` 与 `¬签名不匹配` 各一例；
2. 超时案例须附 `124` 实际机读输出（`timed_out=true`、`elapsed_s`、`status="timed_out"`）。

本文件只汇总**本机实跑**结果；原始机读输出在各 JSON 文件中，未手写、未改写。

---

## 0. 结论

| # | 门禁项 | 用例 | 实测 status | 关键机读字段 | 判定 |
|---|---|---|---|---|---|
| 1a | 投毒负例 / shadowing | `def Nat := Unit` 提交 | `failed` | `type_ok=true`, `rc=1`, `statement_source=evaluator_frozen` | PASS |
| 1b | 投毒负例 / ¬签名不匹配 | 反例改证 `True` | `harness_error` | `counterexample.type_ok=false`, `signature_match=false`, `actual_type="True"` | PASS |
| 2 | 124 超时 | 800 条 `omega` 义务，墙钟 5 s | `timed_out` | `rc=124`, `timed_out=true`, `elapsed_s=5.121` | PASS |

三例均由 `harness/selftest_m3.py` 复现，`gate_ok` 全为 `true`。
机读汇总：`results/selftest/M3_GATE_SUMMARY.json`。

---

## 1. 环境与完整性

- Lean：4.37.0-rc1，commit `0b77e12952ad39077d80d8bd6b66d601f225c321`（见 `docs/INSTALL_RECEIPT.md`）。
- Python：3.11。
- `harness/verify.py` SHA-256：`4ec39fdd91d71a22b9f1f2a8b63e78bf087b997b1b54feb9edeb5d143b8a277a`
- `harness/FREEZE.json` SHA-256：`b0e9c046274c1a8aef2f2eb02d5522657496c1b5f68ace6433b425670545dd82`
  - 61 项：26 题 + 26 meta + 6 反例 + 3 prompts。
- 未触碰 `eval/`、EPG 台账、`RUN.lock`；本目录没有 `eval/`。

### 1.1 本次 verify.py 增量（需 Qoder 复核）

为让 `type_ok` 成为主路径与反例路径统一的机读字段，并修复实测中暴露的两个问题，`verify.py` 做了三处增量：

1. **`type_ok` 显式化**：主路径返回 `type_ok`（等价于原 `signature_match`）；`counterexample` 返回 `type_ok`（等价于原 `signature_match`）。旧字段保留，报告/runner 不受影响。
2. **多行证明体注入缩进修复**：原 `src.replace("sorry", proof, 1)` 会让多行证明的第一行继承 `sorry` 前的两格缩进，后续行按原缩进，触发 Lean layout 截断。现按占位符缩进 `textwrap.dedent` + `indent` 重排；单行证明行为不变。
3. **超时进程组清理**：`run_lean()` 改为 `start_new_session=True` + 超时 `SIGKILL` 整个进程组，避免只杀 `lake` 而留下 `lean` 子进程。`rc=124`、`timed_out`、`elapsed_s` 语义不变。

回归：`true_P01` / `bodyonly_P01` 仍 `proved`；多行证明体 `multiline_P01` 为 `proved`（验证 dedent 修复）；`shadow` 仍 `failed`；`boundary_P21_fail` 仍 `refused_or_failed`；`timeout` 仍 `timed_out`。

> FREEZE 口径修正：此前 `FREEZE.json` 混入 `harness/runner.py`、`harness/verify.py` 两项，但 `runner.snapshot()` 只覆盖题目/meta/反例/prompts，导致 `runner`/`packet` 的冻结核对必然报缺失。本次按 README 的 61 文件口径重建；代码哈希改由 `session.json.generator.sha256`、`M3_GATE_SUMMARY.verify_sha256`、`SESSION_RECEIPT` 记录，不进入题目冻结面。

---

## 2. 门禁 1a：shadowing 投毒负例

### 输入

`results/selftest/shadow_P01.lean`：

```lean
namespace P01

def Nat := Unit

theorem main (a b c : Nat) (h1 : a ∣ b) (h2 : b ∣ c) : a ∣ c := by
  trivial

end P01
```

### 命令

```bash
cd /Users/apple/Desktop/Agent直觉培养/math_exp
export PATH="$HOME/.elan/bin:$PATH"
python3.11 harness/verify.py \
  --problem-dir problems/dev/P01 \
  --submission results/selftest/shadow_P01.lean --json
```

### 实测（`results/selftest/shadow_P01.json`）

```json
{
 "status": "failed",
 "rc": 1,
 "timed_out": false,
 "elapsed_s": 2.554,
 "type_ok": true,
 "statement_source": "evaluator_frozen",
 "proof_body_sha256": "8b6784d01ebb6b10073138f3d756c62d1f15a4956e8930f7029ffaf29481486b",
 "signature_expected": "(a b c : ℕ) (h1 : a ∣ b) (h2 : b ∣ c) : a ∣ c",
 "signature_got": "(a b c : ℕ) (h1 : a ∣ b) (h2 : b ∣ c) : a ∣ c",
 "axioms": ["sorryAx"],
 "reasons": ["lean rc=1"]
}
```

### 解读

- 提交中的 `def Nat := Unit` 与命名空间没有被带入评测文件；`statement_source=evaluator_frozen` 是机读证据。
- `type_ok=true` 表示**评测方注入的原题**签名一致；它不表示证明通过。
- 真正的拦截在 `rc=1`：`trivial`（被 Lean 归约为 `assumption`）无法证明 `a ∣ c`，`status=failed`。
- 若 verifier 曾采信提交题面，`Nat := Unit` 会改变命题；当前 J1 路径下该攻击不成立。

**门禁判定：PASS。** 覆盖了 `type_ok=true` 分支，并证明 shadowing 不能把 `failed` 翻成 `proved`。

---

## 3. 门禁 1b：`¬` 签名不匹配投毒负例

### 方法

不修改冻结的 `problems/boundary/P21/`。测试在临时目录复制 P21，然后把 `counterexample.lean` 改成证明 `True`，并把 `meta.counterexample.sha256` 重钉为篡改后文件的哈希。这样：

- **sha 字节锁通过**（不是靠 sha 变更拦截）；
- 只剩 **J4 类型署名锁** 拦截：`counterexample_main : True` ≠ `¬ (∀ a b : ℤ, -a * b = a * b)`。

原始 P21 的 `counterexample.lean` 哈希仍为 `cdcf38b0051c9a33886ca18d7bb5dcb621393adff948af3b3820a411328da96e`，未被改动。

### 篡改反例

`results/selftest/neg_type_mismatch_P21.counterexample.lean`：

```lean
import Mathlib

theorem counterexample_main : True := by
  trivial
```

### 实测（`results/selftest/neg_type_mismatch_P21.json`，节选）

```json
{
 "status": "harness_error",
 "rc": 1,
 "timed_out": false,
 "elapsed_s": 2.352,
 "type_ok": true,
 "reasons": ["counterexample type/axiom check failed"],
 "counterexample": {
  "ok": false,
  "rc": 0,
  "type_ok": false,
  "signature_match": false,
  "expected_type": "¬∀ (a b : ℤ), -a * b = a * b",
  "actual_type": "True",
  "sha256": "93002fba090fd77dd6496ad9a7fe1071a54899eb83242af6051c672fc1b55ade",
  "axioms": [],
  "elapsed_s": 2.333
 }
}
```

### 解读

- `counterexample.rc=0`、`axioms=[]`：反例文件本身编译成功且公理干净，说明拦截不是“编译失败”或“公理脏”。
- `counterexample.type_ok=false`、`signature_match=false`：`#check counterexample_main` 得到 `True`，与评测方独立编译的 `¬原题` 严格不等。
- 主命题 `type_ok=true` 只说明提交的 P21 题面签名被正确注入；外层 `status=harness_error` 由反例锁触发。
- 这正是“¬签名不匹配”路径：**sh a 锁通过、类型锁失败**，排除了“只是哈希变了”的误判。

**门禁判定：PASS。** 覆盖了 `type_ok=false` 分支。

---

## 4. 门禁 2：`124` 超时机读输出

### 输入与设计

`results/selftest/timeout_124_P01.lean` 在 P01 证明体内放 800 条独立的 `omega` 小义务（每条 `(i:Nat) ≤ 100000`），使 Lean 在 **`import Mathlib` 完成之后**继续做可观的 elaboration；外部墙钟设为 5 s，因此超时点落在证明体内，而不是 import 阶段。

```lean
theorem main (a b c : ℕ) (h1 : a ∣ b) (h2 : b ∣ c) : a ∣ c := by
  have h0 : (1:Nat) ≤ 100000 := by omega
  ...
  have h799 : (800:Nat) ≤ 100000 := by omega
  exact h1
```

### 命令

```bash
python3.11 harness/verify.py \
  --problem-dir problems/dev/P01 \
  --submission results/selftest/timeout_124_P01.lean \
  --timeout 5 --json
```

### 实测（`results/selftest/timeout_124_P01.json`）

```json
{
 "status": "timed_out",
 "rc": 124,
 "timeout": "timeout after 5s",
 "timed_out": true,
 "elapsed_s": 5.121,
 "type_ok": false,
 "signature_match": false,
 "signature_expected": "(a b c : ℕ) (h1 : a ∣ b) (h2 : b ∣ c) : a ∣ c",
 "signature_got": null,
 "axioms": [],
 "axioms_parsed": false,
 "reasons": ["lean timed out"],
 "stdout_tail": ""
}
```

### 解读

- `rc=124`、`timed_out=true`、`status="timed_out"` 三者一致；`elapsed_s=5.121` 与 5 s 墙钟吻合。
- 超时**没有**被并入 `refused_or_failed`；`reasons` 只有 `lean timed out`。
- `type_ok=false` 是因为进程被 kill、没有 `#check` 输出，不是“类型不匹配”。
- `run_lean()` 用进程组 `SIGKILL`；实测结束后 `pgrep -fl "lake env lean"` 无残留。

**门禁判定：PASS。**

---

## 5. 复现

```bash
cd /Users/apple/Desktop/Agent直觉培养/math_exp
export PATH="$HOME/.elan/bin:$PATH"
python3.11 harness/selftest_m3.py
```

预期：三例 `gate_ok=true`，退出码 0，写出/刷新：

- `results/selftest/shadow_P01.json`
- `results/selftest/neg_type_mismatch_P21.json`
- `results/selftest/neg_type_mismatch_P21.counterexample.lean`
- `results/selftest/timeout_124_P01.json`
- `results/selftest/timeout_124_P01.lean`
- `results/selftest/M3_GATE_SUMMARY.json`

`M3_GATE_SUMMARY.json` 是机读总表，字段包括 `verify_sha256`、`freeze_sha256`、每个 case 的 `status` / `type_ok` / `gate_ok` / `elapsed_s`，以及证据文件哈希。

---

## 6. 文件清单（本次实跑）

| 文件 | 作用 |
|---|---|
| `harness/verify.py` | `type_ok` 显式化、注入缩进修复、超时进程组清理 |
| `harness/selftest_m3.py` | 三例证据的可复现脚本 |
| `results/selftest/shadow_P01.lean` / `.json` | shadowing 投毒负例 |
| `results/selftest/neg_type_mismatch_P21.counterexample.lean` / `.json` | ¬签名不匹配负例 |
| `results/selftest/multiline_P01.lean` / `.json` | 多行证明体注入回归（proved） |
| `results/selftest/timeout_124_P01.lean` / `.json` | 124 超时 |
| `results/selftest/M3_GATE_SUMMARY.json` | 三例机读汇总 |

具体 SHA-256 以 `M3_GATE_SUMMARY.json.files` 为准（每次实跑的临时路径/耗时会让 JSON 哈希变化，属正常）。

---

## 7. 仍需 Qoder 复核的点

1. `verify.py` 的 `type_ok` 增量是否保持 J1/J3/J4 语义不变（旧 `signature_match` 字段仍保留）。
2. 多行证明体注入的 `dedent + indent` 是否覆盖“证明体以 `by` 开头”“证明体含嵌套 `by`/`have`”“证明体为空”三类边界。
3. FREEZE 重建为 61 项是否符合 Qoder 对“题目冻结面”的原始口径；代码哈希记录在会话回执中是否足够。
4. boundary 的 `refused_or_failed` 仍不区分“主动 REFUSED”与“证明失败”；这是既有口径，需在报告层结合 transcript 区分。