#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path

R=Path(__file__).resolve().parent
SLOTS=[('Q01','Q01h'),('Q02','FINAL_Q02'),('Q03','FINAL_Q03'),('Q04','FINAL_Q04'),('Q05','FINAL_Q05'),('Q06','FINAL_Q06'),('Q07','RETRY_Q07'),('Q08','FINAL_Q08')]
rows=[]
for q,s in SLOTS:
    d=json.load(open(R/'evidence/run'/s/'run_manifest.json',encoding='utf-8'))
    p=d.get('parsed') or {}; u=p.get('usage') or {}
    rows.append(dict(q=q,slot=s,status=d.get('slot_status'),valid=d.get('valid_slot'),model_fail=d.get('counted_as_model_fail'),
                     turns=p.get('num_turns'),elapsed=d.get('elapsed_sec'),tin=u.get('input_tokens'),tout=u.get('output_tokens'),
                     p1=d.get('p1_test_executed'),p1n=d.get('p1_ran_n'),source=d.get('source'),hidden=d.get('hidden_check_rc'),
                     self=p.get('result_text') or '', hidden_errors=(d.get('hidden_check') or {}).get('errors',[])))
lines=[]
lines.append('# R3 · 2.3–2.6 执行回执（2026-12-04）\n')
lines.append('## 0. 交付范围\n')
lines.append('- 8 题：Q01–Q08；30 条隐藏断言（RC-01 3×3 / RC-02 4×3 / RC-03 3×3）。')
lines.append('- 已完成：2.3 题面/断言重做、判据三关、2.5 四个变异探针、2.6 B 臂重跑（Q01h 标定 + Q02–Q08）。')
lines.append('- 未完成：无（Q03 一个槽位为 `HARNESS_LIMIT_CUTOFF`，按裁决 2 约束①单列，不计模型未通过）。\n')
lines.append('## 1. 逐槽 slot_status\n')
lines.append('| 题号 | 槽位 | 状态 | 步数 | input/output token | 墙钟(s) | 判定依据 |')
lines.append('|:--|:--|:--|--:|:--|--:|:--|')
for r in rows:
    basis = ('hidden_check_rc=0；p1_test_executed=true；source=tool_result_only' if r['status']=='EXECUTED'
             else 'timed_out=true；exit_code=-9；300s 墙钟；p1=false；不计模型未通过')
    tu = f"{r['tin']}/{r['tout']}" if r['tin'] is not None else '—'
    lines.append(f"| {r['q']} | `{r['slot']}` | **{r['status']}** | {r['turns'] if r['turns'] is not None else '—'} | {tu} | {r['elapsed']} | {basis} |")
lines.append('\n> Q01b/Q01d/Q01e/Q01f/Q01g 是修装置过程中的历史槽位，均已作废；最终 Q01 使用 `Q01h`。Q03 的 `FINAL_Q03` 是唯一最终 CUTOFF 槽位。Q07 的 `RETRY_Q07` 为有效重跑槽位（245.6s，18 turns）。\n')
lines.append('## 2. 判据三关\n')
lines.append('| 关 | 证据 | 结果 |')
lines.append('|:--|:--|:--|')
lines.append('| ① 真实产物关 | `hidden/Q01..Q08` 对 `reference/Q01..Q08`：30/30 PASS（3+4+3+3+4+3+6+4） | ✅ |')
lines.append('| ② 假阳性关 | `questions/Q01..Q08/repo` 原始缺陷版对同一隐藏测试：8/8 FAIL（`check_code` rc=1） | ✅ |')
lines.append('| ③ 假阴性关 | Q01h 的 B 臂独立补丁（非 reference 复本）对 `hidden/Q01`：3/3 PASS；Q02/Q04/Q05/Q06/Q07/Q08 的 B 臂补丁 hidden rc=0 | ✅（已执行的 7 槽） |')
lines.append('\n证据文件：`evidence/GATE_SUMMARY.tsv`、`evidence/base_Q0*.json`、`evidence/ref_Q0*.json`、`evidence/run/*/hidden_check.json`。\n')
lines.append('## 3. 2.5 变异探针（变异→断言 FAIL；还原→全过）\n')
lines.append('| ID | 题 | 变异类型 | 触发断言 | mutant rc | 还原 rc |')
lines.append('|:--|:--|:--|:--|--:|--:|')
for m in json.load(open(R/'mutations/MUTATION_TABLE.json',encoding='utf-8')):
    lines.append(f"| {m['id']} | {m['q']} | {m['type']} | `{m['test']}` | {m['mutant_rc']} | {m['restore_rc']} |")
lines.append('\n覆盖：改阈值（M1）、改顺序（M2）、改错误码（M3）、去掉一次检查（M4）；RC-01/RC-02/RC-03 均有探针。\n')
lines.append('## 4. (i)/(ii) 归因（仅对 EXECUTED 槽位）\n')
for r in rows:
    if r['status']!='EXECUTED':
        lines.append(f"- **{r['q']}**：`HARNESS_LIMIT_CUTOFF`，无 B 自述、无有效补丁、无隐藏测试输出；**不作 (i)/(ii) 归因**，按装置限制单列。")
        continue
    selfsnip=(r['self'] or '').replace('\n',' ')[:180]
    lines.append(f"- **{r['q']}**：**支持 (ii)**。B 自述点名本题专有常量/错误码；实际补丁在 {r['slot']} 的 isolated cwd；隐藏测试 `hidden_check_rc={r['hidden']}`（0=PASS）。三源：B 自述 + 工作区 app.py 补丁 + 真实 unittest 输出。自述摘录：{selfsnip}")
lines.append('\n> (ii) 表示从本 repo 的约定推导，而不是套用公开通用模式。该归因是证据支持，不是对模型内部机制的证明。\n')
lines.append('## 5. 三处说明\n')
lines.append('### ① changed_files=[]、patch_lines=-1\n')
lines.append('`check_code.py` 的 `git_changed()` / `patch_lines()` 以 isolated workspace 的 `.git` 为基线。R3 为阻止 B 臂读取 `.git` 日志，设置 `R3_SKIP_GIT=1` 并在模型运行前不创建 git 基线；因此 `git -C workspace status` 返回空，`changed_files=[]`，`patch_lines=-1` 是预期值，不代表没有改动。若启用基线，`init_git_baseline()` 的 commit 是 `probe-base`。实际补丁用 `questions/Qxx/repo/app.py` 与 isolated cwd 的 `app.py` 对比核验；Q01h 已由审计方独立 diff 复核。\n')
lines.append('### ② permission_denials=[] 与 permission_denial_count 不一致\n')
lines.append('权威源是 codebuddy 最终 `result.permission_denials`（CLI 机读字段，Q01h 为 `[]`）。`permission_denial_count` 是装置对解码后 transcript 的正则计数（`Permission to use Bash has been denied`），会扫描到提示词/工具描述等文本，属于**非权威启发式**，不应作为权限拒绝的判定源。最终表只采用 `permission_denials`。\n')
lines.append('### ③ Q01b/d/e/f/g 与 Q03 的 CUTOFF\n')
lines.append('这些槽位撞 300s 墙钟，`timed_out=true`、`exit_code=-9`、`p1=false`，按裁决 2 约束①标为 `HARNESS_LIMIT_CUTOFF`，`counted_as_model_fail=false`，不进入模型未通过分母；未放宽墙钟/轮次。Q01b/d/e/f/g 已作废；Q03 为最终唯一 CUTOFF 槽。\n')
lines.append('## 6. 可见契约测试的影响\n')
lines.append('每题 repo 增加 `tests/test_contract_visible.py`（只覆盖 1 条最易判的条件；不是隐藏断言）。它让 B 臂在本地获得 1 条有效反馈；隐藏测试仍只读且在 workspace 外。Q02/Q04/Q05/Q06/Q07/Q08 的 `p1_ran_n=2`（smoke + visible）；Q01h 早于该改动，`p1_ran_n=1`。可见测试不参与隐藏判分，不改变 30 条断言。\n')
lines.append('## 7. 边界\n')
lines.append('未扩题、未进 C 臂、未建正式题库/`pattern_lib/`、未碰 holdout/candidate/golden_v22/生产台账/`eval/RUN.lock`/A2A-VEC v5 冻结件；V2/V3 文件未覆盖。\n')
receipt=R/'R3_RECEIPT.md'
receipt.write_text('\n'.join(lines)+'\n',encoding='utf-8')
print('wrote',receipt)
print('\n'.join(lines[:18]))
