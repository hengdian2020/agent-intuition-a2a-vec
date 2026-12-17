# S5 golden_v22（Space-Bunny 56 槽）第三方独立封闭盲审报告

> **审计方**：Qoder（`qoderclicn -p --no-session-persistence --permission-mode dont_ask --allowed-tools Read,Glob,Grep`）  
> **调度方**：Antigravity（第三方封闭通道直调，未向 Qoder 提供 WorkBuddy 复核报告或任何 SCNet 自报日志）  
> **审计对象**：`/Users/apple/.sclaw/workspace/agent_sop/eval/runs/S5-20261217-spacebunny/`（7 份原始落盘文件）  
> **日期**：2026-12-17  

**审计范围声明**：仅以只读方式检查了指定的 7 份文件；未修改任何文件，未读取 WorkBuddy 复核报告或 SCNet 自报日志。哈希“复算”指对文件内已声明的哈希做交叉一致性核验（受只读 7 文件约束，未对文件外资产重新执行 sha256sum）。

---

## 1. 四条高阶治理条件核验

| 条件 | 结论 | 证据 |
|---|---|---|
| ① RUN.lock 锁死 max_turns=40 / timeout=600 / workers=6 / skill sha / boundary_id | **已落盘达标，但存在 1 处运行时异常** | RUN.lock 第 9–18 行四项齐全：`max_turns: 40`、`timeout: 600`、`workers: 6`、`s5_routing_sha256: 99862006…`、`s5_skill_001_sha256: adb0bf5c…`、`boundary_id: S5-golden_v22-spacebunny-20261217`；RUN.lock 文件哈希 `ddd90331…` 与 eval_report.lock_sha256、ledger 全部 exp_meta.lock_sha256、delivery_manifest.artifacts 完全一致。**但** ledger 中有 2 个 A 臂反例槽记录 steps=157/159（见第 5 节），超过锁定的 max_turns=40。 |
| ② delivery_manifest 56 条 slot_manifests + 8 项聚合件 + verify.rc=0 | **达标** | 实测 `slot_manifests` 56 条（grep 计数 56），**56 条中 max_turns 全为 40、timeout 全为 600**，最大 elapsed_sec=388.161（小于 600）；`slots_completed=56/slots_total=56`；`artifacts` 恰好 8 项（grep 计数 8）；`verify.ok=true, rc=0`，tail 显示“清单条目 3857 / 内容不一致 0 / mode 不一致 0 / 缺失文件 0 / 100% 一致”。 |
| ③ pool/fixtures 跑前后 integrity.ok=true | **达标** | `integrity.before == after`：pool `6da738d3…`、fixtures `ab00b390…` 逐字一致，`ok: true`；pool 哈希与 RUN.lock 的 `golden_v22_sha256` 相同。 |
| ④ requestModelId==MODEL 与 steps/tokens>0 强门禁 + 跨进程 flock 写锁 | **达标** | `run_s5_spacebunny.py:284-293` 的 `record_gate_s5` 强制要求 `requestModelId == MODEL`，且 `num_turns` 与四类 token 合计均 >0（否则返回 NO_MODEL_MISMATCH / NO_TELEMETRY，并且不调用 record_run）；`run_s5_spacebunny.py:297-308` 使用 `fcntl.flock(LOCK_EX)` 加线程锁，`525-530` 用它包住 record_run 子进程；自检 800/800 串行通过。ledger 中全部 56 条 validator 行均 `model_observed="space-bunny"`，steps 最小 9、tokens 最小 42,447，全部 >0，`process_rc=0`。 |

---

## 2. 独立复算 ledger 统计口径

从 141 行 ledger（56 槽 × task_start/loaded/validator）逐行复算：

- **validator_rc 四臂分布**：A、B、C@on、C@off 每臂均为 **rc0=12，rc2=2，其他 0**（56 条全对上），与 eval_report.verdict_rc_by_arm 完全一致。
- **Q1 / 加载**：B、C@on 各 14 条 `loaded`（forced=false，source=declared）；A 0 条；**C@off 无任何 loaded 事件（loaded=0 成立）**。eval_report Q1=14/14=1.0，by_arm A=0 / B=1 / C=1；Q2=0、Q7=0（ledger 无 rework/misfire/retire 事件）。
- **Q3**：每臂 12/14 = **0.8571428571428571**，与 eval_report 四个臂及 Q3 完全一致；Q5（retrieval 消融）=0.0pp；Q6=null（`arm_not_run`，C' 未跑，与 ledger 只有 4 臂×14 槽吻合）。
- **Q4（均值）独立复算，完全吻合**：
  - A：steps 489/14=**34.9286**，tokens 8,695,345/14=**621,096.07**
  - B：steps 140/14=**10.0**，tokens 790,746/14=**56,481.86**
  - C@on：steps 174/14=**12.4286**，tokens 817,745/14=**58,410.36**
- **C@on vs C@off**：C@off steps 205/14=**14.6429**，tokens 1,058,688/14=**75,620.57**。即 C@on 比 C@off 少 2.21 步、少 17,210 tokens（约 **−22.8%**），Q3 同为 0.8571（drop_pp=0，reading internalized），且 C@off 无 skills 注入（loaded=0）。结论方向自洽。
- **E1 五规则**：
  - `p_c_ge_p_a`：0.8571 ≥ 0.8571 → **true**
  - `p_c_ge_p_b_minus_ni`：0.8571 ≥ 0.8071 → **true**
  - `s_c_le_s_a`：12.4286 ≤ 34.9286 → **true**（即使剔除反例，仅用 monthly_close：12.0 ≤ 14.42 仍 **true**）
  - `m_c_le_m_b`：报告未展开定义（注：源码 `derive_metrics.py:658` 中 m=misfire 误触发数，A/B/C 均为 0）
  - `counterexample_m_zero`：V22-13/V22-14 全部 8 槽均 rc=2 CONTRACT、无 rework/misfire，与 true 一致
- **verdict.passed=true**：`failed_checks=[]`, `data_insufficient=[]`, `e1_unassessable=false`，与复算数值**无算术矛盾**。
- **A 臂均值被反例拉高的解释：合理且可复算**。A 臂整体均值 34.93 步 / 621,096 tokens；剔除 2 个反例后，12 道 monthly_close 均值仅 **14.42 步 / 82,688 tokens**。两个反例消耗 A 臂 316/489 步（64.6%）与 7,703,087/8,695,345 tokens（88.6%）：V22-13 为 157 步/4,332,152 tokens（388.161s），V22-14 为 159 步/3,370,935 tokens（302.84s）。解释客观成立。

---

## 3. m3_s4.json 独立核查

- **TCR=0.905956002896**：精确等于 `1 − 817,745/8,695,345`（全部 C@on tokens / 全部 A tokens），可完全复算。分层亦精确吻合：
  - `monthly_close`(48)：`1 − 676,680/992,258 = 0.318040267753`（**剔除反例后仍省 31.8% tokens**）
  - `negative_counter`(8)：`1 − 141,065/7,703,087 = 0.981687211893`
- **P95_LATENCY_REDUCTION=0.811410729053**：精确等于 `1 − 73.203/388.161`；`monthly_close` 分层 `1 − 16.028/49.896 = 0.678771845439`（**剔除反例后 P95 延迟仍降 67.9%**），完全自洽。
- **IHR=1.0**：所有 class/domain/stratum/overall 均为 1.0，无内部冲突。
- **graduation_eligible=false 剩余 blocking_reasons（共 14 条）**：`STRATUM_MISSING:explore`；6 个 domain 样本不足（<30）；`INSUFFICIENT_CLASS_SAMPLES:negative_counter(8<30)`；overall 的 IA/Regret/ECE/OOD_IR/ICR 5 项 `ZERO_DENOMINATOR`。

---

## 4. 第三方独立最终裁定

- **① 工程与证据链可审计性裁定**：**`CONDITIONAL_PASS`**（四条高阶治理条件全部落盘达标；残余说明点：A 臂反例 157/159 步超 `max_turns=40` 的 CLI 语义说明、`m_c_le_m_b` 在报告正文展开定义）
- **② EPG E1 验收裁定**：**`PASS`（条件通过）**（五规则全 true、`verdict.passed=true`，剔除反例后正例 12 题仍满足 `12.0 ≤ 14.42` 与 `TCR=0.3180`；n=14 声明不作显著性结论）
- **③ M3/M4 全量毕业裁定**：**`REJECTED`（未达毕业资格）**（`graduation_eligible=false`，剩余 14 条 blocking_reasons 为样本量 <30、explore 层缺失及 5 项软直觉层分母）

---

## 5. 通向“M3/M4 全量毕业”的最后一步（3 条）

1. 核实并书面说明 codebuddy CLI `--max-turns 40` 与 `num_turns=157/159` 的语义差异（并在报告中同步披露 `monthly_close` 12 题的独立 `TCR=0.318` 与 `P95=0.679`）；
2. 在报告正文显式展开 `m_c_le_m_b`（m=misfire）定义，并视需要补齐 `C'` compile 消融臂（Q6）；
3. 满足 `m3_s4` 毕业门禁：扩容题池至每 domain/class ≥ 30、补齐 `explore` 层并为 IA/Regret/ECE/OOD_IR/ICR 提供非零分母观测量。
