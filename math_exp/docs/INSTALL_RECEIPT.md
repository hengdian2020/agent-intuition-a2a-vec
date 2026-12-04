# Lean / Mathlib 安装回执（2026-12-02）

## 版本与路径
- elan 4.5.0 (36ddaff58 2026-11-30)，安装于 `~/.elan`（3.6 GB）
- Lean 4.37.0-rc1，commit 0b77e12952ad39077d80d8bd6b66d601f225c321，arm64-apple-darwin24.6.0
- Lake 5.0.0-src+0b77e12
- mathlib4：`lean/mathlib4`，commit `7b706cc67efa2d3f32e6a0a8beee5eb81b9ee7bd`，`lean-toolchain` = `leanprover/lean4:v4.37.0-rc1`
- 工作目录：`/Users/apple/Desktop/Agent直觉培养/math_exp`

## 步骤与耗时（UTC）
| 步骤 | 命令 | 耗时 | 结果 |
|---|---|---|---|
| elan | `elan-init.sh -y --no-modify-path` | 3.19s | ok |
| clone | `git clone --depth 1 mathlib4` | 10.80s | 150 MB |
| toolchain | 首次 `lake --version` 触发下载 | 138.17s | 3.6 GB |
| cache | `lake exe cache get` | 136.54s | **9160/9160 文件，成功**；`.lake` 7.3 GB |
| smoke | `lake env lean Smoke.lean` | 22.47s | 见下 |

- `cache.mathlib.org` 根路径返回 404，但对象路径可用；`cache get` 未回退源码构建。
- 磁盘：安装前 62 GB 可用 → 安装后 50 GB 可用（约 12 GB）。
- 时间线见 `logs/00_timeline.log`，原始日志 `logs/01_elan.log` … `logs/07_counterexamples.log`。

## 冒烟输出（原文）
```lean
import Mathlib

theorem smoke_add_zero (n : Nat) : n + 0 = n := by simp

#print axioms smoke_add_zero
```
```
'smoke_add_zero' depends on axioms: [propext]
real 22.47
user 1.12
sys 3.31
```

## 题库与 harness 自检
- 26 题合并编译 `lean/CheckAll.lean`：rc=0（仅 `sorry` 警告）。
- 6 道 boundary 反例 `lean/CheckCounter.lean`：rc=0，10.02s。
- verify.py 双向判错见 `results/selftest/` 与 `docs/VERIFY_SELFTEST.md`。
