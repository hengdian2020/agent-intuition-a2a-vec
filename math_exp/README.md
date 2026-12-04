# math_exp — Lean/Mathlib 硬验证实验（待 Qoder 审查包）

状态：安装、题库、harness 与 M3 前门禁证据已完成；**模型会话未开始**（通道已定 WorkBuddy 凭据终端，建库待开跑）。

## 快速检查
```bash
export PATH="$HOME/.elan/bin:$PATH"
cd lean/mathlib4 && lake env lean ../CheckAll.lean      # 26 题语句编译（sorry 警告）
cd ../.. && python3.11 harness/verify.py --problem-dir problems/dev/P01 \
  --submission results/selftest/true_P01.lean --json     # 应输出 proved
python3.11 harness/runner.py --dry-run --arm A,B,C       # 78 个 (arm, problem) 计划
python3.11 harness/selftest_m3.py                        # 三份 M3 门禁证据复现
python3.11 harness/packet.py create --session SELFTEST-01 --arms A \
  --groups dev --problems P01                            # 任务包演练
```

## 任务包（WorkBuddy 凭据终端）
```bash
python3.11 harness/packet.py create --session WB-20261202-01 \
  --out sessions --arms A,B,C --groups holdout,boundary
python3.11 harness/packet.py list   --session sessions/WB-20261202-01
python3.11 harness/packet.py collect --session sessions/WB-20261202-01 --task A-P09
python3.11 harness/packet.py seal   --session sessions/WB-20261202-01
```
协议全文见 `docs/SESSION_PROTOCOL.md`；生成器不调用模型，只做隔离目录、prompt 注入、
回执收集与冻结核对。

## M3 前门禁证据
- `docs/M3_GATE_EVIDENCE.md`：shadowing、`¬` 签名不匹配、124 超时三例实测。
- `results/selftest/M3_GATE_SUMMARY.json`：机读汇总（含 verify/FREEZE 哈希）。
- 原始输出：`results/selftest/shadow_P01.json`、`neg_type_mismatch_P21.json`、
  `timeout_124_P01.json`。

## 目录
- `problems/{dev,holdout,boundary}/Pxx/`：题面 + meta.json（boundary 另有 counterexample.lean）
- `prompts/{A,B,C}.md`：三臂 prompt 模板
- `harness/verify.py`：四道锁（类型核验 / 选项封锁 / 公理审计 / 反例机验）
- `harness/runner.py`：隔离运行、冻结校验、append-only 记录（不内置模型）
- `harness/packet.py`：任务包生成 + 回执收集（create/list/collect/seal）
- `harness/selftest_m3.py`：M3 门禁三例复现
- `harness/report.py`：分臂汇总 + 配对 McNemar 精确检验
- `docs/DESIGN.md`、`docs/INSTALL_RECEIPT.md`、`docs/PROBLEM_ROSTER.md`、`docs/VERIFY_SELFTEST.md`
- `docs/SESSION_PROTOCOL.md`、`docs/M3_GATE_EVIDENCE.md`
- `lean/`（不在包内）：mathlib4 与构建产物，见安装回执

## 冻结
`harness/FREEZE.json` 覆盖 61 个输入文件（26 题 + 26 meta + 6 反例 + 3 prompts）；改动任一文件后 runner/packet 拒绝启动。`harness/*.py` 的哈希记录在会话回执与 `M3_GATE_SUMMARY.json`，不进入题目冻结面。
