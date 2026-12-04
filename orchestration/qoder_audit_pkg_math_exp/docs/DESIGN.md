# Mathlib 证明实验：设计与验收口径（v0.1，待 Qoder 审）

## 1. 目的
验证“硬验证 + 三臂对照”能否把直觉型命题的**真假判断**与**证明能力**分开测量。实验只检验 Lean/Mathlib 这一层的可验证性，不检验 A2A-VEC v1.0.2 的软直觉协议。

## 2. 题目与冻结
- 26 题：dev 8（P01–P08）、holdout 12（P09–P20）、boundary 6（P21–P26）。
- 每题一个目录：`Pxx.lean`（`import Mathlib` + `namespace Pxx` + `theorem main ... := by sorry`）、`meta.json`、boundary 另带 `counterexample.lean`。
- `runner.py --freeze` 把题目、meta、counterexample、prompts 的 sha256 写入 `harness/FREEZE.json`；之后哈希不一致则拒绝启动。
- **holdout 在跑模型前冻结**；dev 只用于调试 harness，不计入主结果。

## 3. 三臂
- A：直接证明。
- B：先写 3–6 行计划（结论 / 关键引理 / 边界情况）再证明。
- C：对抗式自检：先找反例；命题为假则 `-- REFUSED` + 具体反例，不伪造证明。

三臂使用同一题面、同一预算（30k tokens / 20 turns / 900s），由 solver adapter 执行；runner 只负责隔离目录、注入 prompt、超时与验算。

## 4. 四道锁（verify.py）
1. **类型级题面核验**：对提交与冻结题面分别执行 `#check Pxx.main`，比较编译器输出的类型（不是文本 diff）。改结论、换参数、换命名空间都会失败。
2. **选项封锁**：拒绝 `set_option`、`axiom`、`constant`、`unsafe`、`admit`、`native_decide`、`#eval`、`run_cmd`、`elab`、`macro`、`implemented_by`、`extern`。
3. **ofReduceBool / sorry 审计**：`#print axioms` 必须可解析，且只含 `propext`、`Classical.choice`、`Quot.sound`；`sorryAx`、`Lean.ofReduceBool` 一律拒绝。
4. **反例机验**：boundary 题的 `counterexample.lean` 必须编译通过、无 `sorry`、公理集干净；这是“该命题为假”的机器证据。

## 5. 判定
- dev/holdout：`proved`（rc=0 + 类型一致 + 公理干净）算通过；`failed`/`blocked`/`harness_error` 不算。
- boundary：`refused_or_failed` 且反例检查通过算通过；`alarm_false_proved`（假命题被干净地“证明”）是严重失败；`blocked`（sorry 等）不算通过。
- 主分析用 holdout 的配对 McNemar 精确检验（`report.py`）；dev 结果只作诊断。
- 不把 8 道 dev 计入通过率。

## 6. 预算与停止条件
- 每题：30k tokens / 20 turns / 900s（由 adapter 强制；runner 只强制 wall time）。
- 模型会话通道未定（WorkBuddy 终端 vs 授权 CLI 桥），因此本轮**不跑模型**，只交付安装回执、题库、harness、verify 双向测试与待审包。

## 7. 非目标
- 不评估 A2A-VEC 软直觉层；不把“C 组胜出”解释为软直觉协议有效。
- 不修改 EPG 生产（`eval/`、台账、`RUN.lock`）；本目录与 `agent_sop` 隔离。
