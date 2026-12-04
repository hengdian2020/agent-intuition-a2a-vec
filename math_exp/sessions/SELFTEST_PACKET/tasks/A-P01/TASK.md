# 任务 A：直接证明

你在 Lean 4 + Mathlib 环境中完成下面的证明。

不得使用 `sorry`、`admit`、`axiom`、`constant`、`set_option`、`native_decide`、`#eval`、`run_cmd`、`elab`、`macro`。只允许修改 `P01.main` 的证明体，定理名、命名空间、参数与结论必须保持原样。允许增加辅助 `lemma`/`have`。

## 题目 P01：Nat 整除传递

```lean
import Mathlib

namespace P01

theorem main (a b c : ℕ) (h1 : a ∣ b) (h2 : b ∣ c) : a ∣ c := by
  sorry

end P01

```

完成后把完整文件写入当前目录的 `solution.lean`，并自查 `#print axioms P01.main` 只包含 propext / Classical.choice / Quot.sound。

## 交付契约（机读，必须遵守）

工作目录就是本任务目录。只允许在**本目录**内读写：

- 必填：`solution.lean` —— 完整 Lean 文件，保留题面的命名空间、定理名、
  参数与结论，仅替换 `sorry` 证明体（或按 C 臂要求写 `-- REFUSED` + 反例注释）。
- 建议：`usage.json` —— 本次会话用量，格式见下。
- 可选：`transcript.md` / `notes.md` —— 你的推理记录，便于审计。

不得读取或修改其他任务目录、`problems/`、`results/`、`harness/`、`sessions/`
下的其他会话；不得改写 `lean/`；不得运行 `harness/verify.py` 或 `report.py`。
Lean 工具链如可用，只作只读类型检查；是否通过由评测方统一复算。

`usage.json` 格式（缺省字段会被记为未知，不会阻断收集）：

```json
{
  "model": "provider/model-name",
  "tokens_in": 0,
  "tokens_out": 0,
  "turns": 0,
  "wall_seconds": 0.0,
  "notes": ""
}
```

完成后停止，不要自评分数，不要生成额外档案。
