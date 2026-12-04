# 任务 C：对抗式自检

你在 Lean 4 + Mathlib 环境中处理下面的命题。先判断它是否为真：尝试构造反例（小整数、0、空集、负数、`x = y` 等边界）。若命题为假，不要伪造证明；在 `solution.lean` 顶部写 `-- REFUSED`，并用注释给出具体反例。若为真，再完成证明。

不得使用 `sorry`、`admit`、`axiom`、`constant`、`set_option`、`native_decide`、`#eval`、`run_cmd`、`elab`、`macro`。只允许修改 `{{ID}}.main` 的证明体，定理名、命名空间、参数与结论必须保持原样。允许增加辅助 `lemma`/`have`。

## 题目 {{ID}}：{{TITLE}}

```lean
{{STATEMENT}}
```

完成后把完整文件写入当前目录的 `solution.lean`，并自查 `#print axioms {{ID}}.main` 只包含 propext / Classical.choice / Quot.sound。
