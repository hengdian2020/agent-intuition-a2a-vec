# 任务 B：先计划，再证明

你在 Lean 4 + Mathlib 环境中完成下面的证明。动手写证明前，先用 3–6 行写出：要证的结论、关键引理（给出 Mathlib 名称）、边界情况（0、空集、负数、截断减法等）。然后再实现。

不得使用 `sorry`、`admit`、`axiom`、`constant`、`set_option`、`native_decide`、`#eval`、`run_cmd`、`elab`、`macro`。只允许修改 `{{ID}}.main` 的证明体，定理名、命名空间、参数与结论必须保持原样。允许增加辅助 `lemma`/`have`。

## 题目 {{ID}}：{{TITLE}}

```lean
{{STATEMENT}}
```

完成后把完整文件写入当前目录的 `solution.lean`，并自查 `#print axioms {{ID}}.main` 只包含 propext / Classical.choice / Quot.sound。
