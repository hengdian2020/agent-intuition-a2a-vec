# math_exp — Lean/Mathlib 硬验证实验（待 Qoder 审查包）

状态：安装与题库/harness 已完成；**模型会话未开始**（通道待定）。

## 快速检查
```bash
export PATH="$HOME/.elan/bin:$PATH"
cd lean/mathlib4 && lake env lean ../CheckAll.lean      # 26 题语句编译（sorry 警告）
cd ../.. && python3.11 harness/verify.py --problem-dir problems/dev/P01 \
  --submission results/selftest/true_P01.lean --json     # 应输出 proved
python3.11 harness/runner.py --dry-run --arm A,B,C       # 78 个 (arm, problem) 计划
```

## 目录
- `problems/{dev,holdout,boundary}/Pxx/`：题面 + meta.json（boundary 另有 counterexample.lean）
- `prompts/{A,B,C}.md`：三臂 prompt 模板
- `harness/verify.py`：四道锁（类型核验 / 选项封锁 / 公理审计 / 反例机验）
- `harness/runner.py`：隔离运行、冻结校验、append-only 记录（不内置模型）
- `harness/report.py`：分臂汇总 + 配对 McNemar 精确检验
- `docs/DESIGN.md`、`docs/INSTALL_RECEIPT.md`、`docs/PROBLEM_ROSTER.md`、`docs/VERIFY_SELFTEST.md`
- `lean/`（不在包内）：mathlib4 与构建产物，见安装回执

## 冻结
`harness/FREEZE.json` 覆盖 61 个文件（26 题 + 26 meta + 6 反例 + 3 prompts）；改动任一文件后 runner 拒绝启动。
