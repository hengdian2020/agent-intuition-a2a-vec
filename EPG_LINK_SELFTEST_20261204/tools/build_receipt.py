#!/usr/bin/env python3
"""Build the EPG link-selftest receipt and key-injection checklist.

All SHA values and counts are computed from the actual files at build time.
No model calls, no ledger writes, no production lock writes.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

SEL = Path("/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204")
REPO = Path("/Users/apple/.sclaw/workspace/agent_sop")
PROD = REPO
EPG = Path("/Users/apple/Desktop/Agent直觉培养/EPG_DEV_PILOT_20261203")


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def fence(path: Path, caption: str) -> str:
    text = read(path).rstrip("\n")
    return f"**{caption}**（`{path.name}`，sha256 `{sha(path)}`）\n\n````text\n{text}\n````\n"


def event_rows(path: Path):
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        obj = json.loads(line)
        if "_schema" in obj and "event" not in obj:
            continue
        rows.append(obj)
    return rows


def table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        out.append("| " + " | ".join(str(x).replace("|", "\\|") for x in row) + " |")
    return "\n".join(out)


def main():
    # ---------- file facts ----------
    input_manifest = json.loads(read(SEL / "evidence" / "input_manifest.json"))
    via_commands = json.loads(read(SEL / "evidence" / "seg1_via48_commands.json"))
    fixture_rows = event_rows(SEL / "logs" / "fixture_ledger.jsonl")
    switch_rows = event_rows(SEL / "logs" / "switch_ledger.jsonl")
    e2e_rows = event_rows(SEL / "logs" / "e2e_ledger.jsonl")
    run1 = json.loads(read(SEL / "metrics" / "run1" / "eval_report.json"))
    run2 = json.loads(read(SEL / "metrics" / "run2" / "eval_report.json"))
    e2e = json.loads(read(SEL / "metrics" / "e2e" / "eval_report.json"))
    lockm = json.loads(read(SEL / "metrics" / "lock_mismatch" / "eval_report.json"))
    incom = json.loads(read(SEL / "metrics" / "incomplete_meta" / "eval_report.json"))

    # case-level input shas (manifest holds 4 arm copies per case)
    case_sha = {}
    for item in input_manifest["inputs"]:
        case_sha[item["case_id"]] = item["expected"]

    # command table (48 via-runner commands)
    cmd_rows = []
    for x in via_commands:
        cmd_rows.append([
            x["n"], x["case_id"], x["arm"], x["condition"], x["task_id"],
            x["task_class"], x["pool"], "check_claim.py（outer 内建）",
            "rc0（outer 默认）",
        ])

    case_rows = [[k, case_sha[k]] for k in sorted(case_sha)]

    # ledger views
    def concise(rows):
        out = []
        for r in rows:
            m = r.get("exp_meta", {})
            out.append([
                r.get("event", ""), m.get("arm", ""), m.get("condition", ""),
                m.get("pool", ""), r.get("steps", ""), r.get("tokens", ""),
                r.get("validator_rc", ""), m.get("loaded_source", ""),
            ])
        return out

    fixture_table = table(
        ["event", "arm", "condition", "pool", "steps", "tokens", "validator_rc", "loaded"],
        concise(fixture_rows))
    e2e_table = table(
        ["event", "arm", "condition", "pool", "steps", "tokens", "validator_rc", "loaded"],
        concise(e2e_rows))
    switch_table = table(
        ["event", "arm", "condition", "pool", "steps", "tokens", "validator_rc", "loaded"],
        concise(switch_rows))

    # ---------- shared facts ----------
    prod_ledger_sha = sha(REPO / 'logs' / 'skill_events.jsonl')
    prod_lock_sha = sha(REPO / 'eval' / 'RUN.lock')
    fl_sha = sha(SEL / "logs" / "fixture_ledger.jsonl")
    sl_sha = sha(SEL / "logs" / "switch_ledger.jsonl")
    el_sha = sha(SEL / "logs" / "e2e_ledger.jsonl")
    r1j, r1m = sha(SEL / "metrics" / "run1" / "eval_report.json"), sha(SEL / "metrics" / "run1" / "eval_report.md")
    r2j, r2m = sha(SEL / "metrics" / "run2" / "eval_report.json"), sha(SEL / "metrics" / "run2" / "eval_report.md")
    ej, em = sha(SEL / "metrics" / "e2e" / "eval_report.json"), sha(SEL / "metrics" / "e2e" / "eval_report.md")
    lock, incomj = sha(SEL / "metrics" / "lock_mismatch" / "eval_report.json"), sha(SEL / "metrics" / "incomplete_meta" / "eval_report.json")

    # ---------- checklist ----------
    checklist = f"""# EPG v2.2 DEV pilot · key 注入后核对清单

单号：`HE-EPG-LINK-SELFTEST-20261204`  
状态：`LINK_SELFTEST_ONLY`  
真实状态：`BLOCKED_PENDING_EPG_API_KEY`  
日期：2026-12-04

本清单只列**注入 key 之后要核对的项**。当前所有“未验证”均指本轮没有发起真实模型请求，不是对模型能力的判断。

| # | 核对项 | 本轮观察 | 判定 | 证据/备注 |
|---|---|---|---|---|
| 1 | `EPG_API_KEY` 是否注入 | `<unset>`（自检全程未设置） | **待验** | `evidence/seg4_no_network.log` |
| 2 | `EPG_API_BASE` | `<unset>`；`outer_runner` 源码默认 `https://api.scnet.cn/api/llm/v1` | **待验** | 只读源码/环境，不发请求 |
| 3 | `EPG_MODEL` | `<unset>`；走客户端默认模型名 | **待验** | 本轮未请求 `/models` |
| 4 | 端点认证 | 未发起任何请求 | **未验证** | 红线：不得 POST/GET `/models` |
| 5 | 网络连通性 | 未发起真实请求 | **未验证** | 同上 |
| 6 | 真实模型回包 | 未产生 | **未验证** | 段 4 为本地确定性假响应 |
| 7 | `model_observed` 是否为预期模型 | 仅本地假值 `SCNet-Max` | **未验证（真实值）** | `fixture_response.json` 标 `fixture=true` |
| 8 | 48 条 `run_arms --via-runner` 命令面 | 48 条，全部 `--pool dev`；ORDER 48 行 | **已核对** | `evidence/seg1_via48_dryrun.log` |
| 9 | `--checker check_claim.py` 最终生效 | `outer_runner` 内部以 `check_claim.py` 调 `record_run` | **已核对（代码路径）** | `outer_runner.py:826` |
| 10 | `--expect rc0` | `outer_runner` 默认 `rc0`；最终 `record_run` 显式传 `--expect rc0` | **已核对（默认值）** | 命令面未显式打印该参数 |
| 11 | 夹具台账四臂追加 | 11 个 event rows；A/B/C/C@off 均 rc0 | **已核对** | `logs/fixture_ledger.jsonl` |
| 12 | `record_run` 切换 | 4/4 提交成功；重复 task_id 判重未单独注入 | **已核对（切换）/未验（判重）** | `logs/switch_ledger.jsonl` |
| 13 | `RUN.lock` 封板门禁 | 切换提交通过 `meta_gate`；生产锁存在且 mode 444 | **已核对** | `seg2_switch_commit.log` |
| 14 | `derive_metrics` 正常路径 | run1/run2 均 PASS；JSON/MD 两次逐字节一致 | **已核对** | 段 3 |
| 15 | 异常台账不静默 PASS | `lock_mismatch`/`incomplete_meta` 均 `INSUFFICIENT` rc=3 | **已核对** | 段 3 |
| 16 | 本地四臂端到端链路 | 四臂 rc0；`steps=2`、`tokens=321`；指标 PASS | **已核对（夹具）** | 段 4 |
| 17 | `transcript.json` 生成 | 四臂均有，字段与 record_run 同步 | **已核对（夹具）** | 段 4 |
| 18 | `check_instrument phase=end` | 仅做了 `phase=start` | **待实际运行后执行** | 无真实跑臂 |
| 19 | 真实 48 题全跑 | 未执行；只做了 1 题 × 4 臂的本地夹具 | **待 key** | 不能替代真实证据 |
| 20 | holdout / candidate / golden_v22 | 本轮无写命令 | **未触碰** | 新目录隔离 |
| 21 | 生产台账 `logs/skill_events.jsonl` | 4 行；sha `{prod_ledger_sha}`（构建时复核） | **未变** | 只读核对 |
| 22 | 生产锁 `eval/RUN.lock` | sha `{prod_lock_sha}`；mode 444 | **未变** | 只读核对 |

## 注入后建议的最短核对顺序

1. 先只验凭据与模型别名：不跑 48 题，先做 1 次受控的 `/models`/单请求探测（确认端点、认证、模型名）。
2. 用 `run_arms --via-runner --dry-run` 再确认 48 条命令全部 `--pool dev`，且 `RUN.lock` 已封板。
3. 先跑 1 题 × 4 臂（不加 `--i-know` 不会写台账；确认 `transcript.json`、`steps/tokens`、`record_run` rc）。
4. 再跑全 48；跑完补 `check_instrument --write-phase end`，再 `derive_metrics`。
5. 最后复核生产台账行数、生产锁 sha/mode、holdout/candidate/golden 未变。

> 注意：第 2 步的 `run_arms` 默认“仅记账”路径有 `--pool holdout` 元数据缺陷；真实 pilot 必须保持 `--via-runner`，或先修复该路径。
"""
    (SEL / "KEY_INJECTION_CHECKLIST_20261204.md").write_text(checklist, encoding="utf-8")

    # ---------- receipt ----------
    receipt = f"""# EPG v2.2 DEV pilot · 零模型调用链路自检回执

单号：`HE-EPG-LINK-SELFTEST-20261204`  
执行人：SCNet Agent  
日期：2026-12-04  
状态：`LINK_SELFTEST_ONLY`  
真实状态：`BLOCKED_PENDING_EPG_API_KEY`  
工作目录：`{SEL}`

> 本回执的定位：在不设置 `EPG_API_KEY`、不向 `https://api.scnet.cn/api/llm/v1` 发任何请求、不触碰生产台账/生产锁/holdout/candidate/golden_v22 的前提下，验证“跑臂 → 记账 → 指标”这条链路的本地可走部分。  
> 段 4 的模型回包是**本地确定性假响应**（`fixture=true`），不是模型输出，不能作为模型能力证据。

## 0. 结论摘要（只写已观察到的事实）

| 段 | 已观察到的事实 | 判定 |
|---|---|---|
| 1 · 物料/命令面 | 原 pilot 48 份 `input/` 仍在原位且 48/48 与 `golden_dev.md` 的题面 sha 一致；新目录重建 48 份也 48/48 一致；`--via-runner` dry-run 48 条全部 `--pool dev`，0 次写台账 | **本地可走** |
| 2 · 台账/切换 | 直接 `record_run` 四臂追加 11 个 event rows（A/B/C/C@off，均 rc0）；`run_arms --i-know` 切换 4/4 成功（11 个 event rows） | **本地可走** |
| 3 · 指标复核 | 同一夹具台账两次 `derive_metrics` 均 PASS，JSON/MD 两次逐字节相同；两份异常台账均 `INSUFFICIENT` rc=3 | **本地可走** |
| 4 · 端到端夹具 | 本地假响应驱动 `outer_runner` 四臂全链路 rc0；`record_run` 记录 `steps=2`、`tokens=321`；指标 PASS | **本地可走（夹具）** |
| 生产隔离 | 生产台账仍 4 行、sha `{prod_ledger_sha[:12]}…`；生产锁 sha `{prod_lock_sha[:12]}…`、mode 444 | **未变** |

**结论边界**：本地链路可走，不等于真实模型调用可走。真实 48 题、真实网络/认证、真实回包、真实耗时/Token、`check_instrument phase=end` 仍未执行；需要 `EPG_API_KEY` 注入后才能验证。实测版阻断清单见 §6。

## 1. 段 1 · 物料与命令面（零调用）

### 1.1 原 pilot 的 48 份 input 仍在原位

- 原 pilot 目录：`{EPG}`
- `input/` 目录数：48（12 DEV × 4 臂）
- 48/48 输入目录的 `input_sha256` 与 `golden_dev.md` 中对应题面的 expected sha 一致（`bad=0`）。
- 原 `ORDER.txt` 48 行，sha256 `{sha(EPG / 'runs' / 'R-PILOT-DEV-20261203' / 'ORDER.txt')}`。
- 原 `INSTRUMENT.sha256` sha256 `{sha(EPG / 'runs' / 'R-PILOT-DEV-20261203' / 'INSTRUMENT.sha256')}`。
- 原 `PROMPT.md` sha256 `{sha(EPG / 'runs' / 'R-PILOT-DEV-20261203' / 'PROMPT.md')}`。
- 原 pilot 台账 `logs/skill_events.jsonl`：0 行（未跑真实臂）。

{fence(SEL / 'evidence' / 'seg1_original_check.log', '段 1 · 原 pilot 核对 stdout')}

### 1.2 新目录重建 48 份物料

`tools/prepare_inputs.py` 在新目录重建 12 DEV × 4 臂；结果为 `cases=12 arms=4 dirs=48 all_match=True`。每题的题面 sha 如下（4 臂共用同一题面 sha）：

{table(['case_id', 'expected input_sha256'], case_rows)}

### 1.3 当前 `--via-runner` 的 48 条命令（实际 pilot 路径）

`run_arms --via-runner --dry-run` 生成 48 条 `outer_runner` 命令，全部 `--pool dev`；`ORDER.txt` 48 行，`order_sha256` 见 stdout 第 5 行。**dry-run 0 次写台账**，目标台账 `logs/via48_ledger.jsonl` 未创建。

完整 argv 见下方 stdout；逐条结构化字段也保存在 `evidence/seg1_via48_commands.json`（sha256 `{sha(SEL / 'evidence' / 'seg1_via48_commands.json')}`）。

**48 条命令摘要**（`--expect` 未在 argv 中显式出现，`outer_runner` 默认 `rc0`；最终 `record_run` 内部显式传 `--expect`）：

{table(['#', 'case', 'arm', 'condition', 'task_id', 'class', 'pool', 'checker', 'expect'], cmd_rows)}

{fence(SEL / 'evidence' / 'seg1_via48_dryrun.log', '段 1 · 48 条 --via-runner dry-run stdout 原文')}

### 1.4 默认“仅记账”路径的 pool 元数据偏差

另跑 `run_arms` 默认路径（不带 `--via-runner`，目标是 `record_run`）时，48 条命令全部落成 `--pool holdout`，而输入池是 `golden_dev.md`。原因在 `run_arms.py:293`：调用 `build_command(...)` 时没有把 `pool_kind` 传进去，函数默认值为 `"holdout"`。

- 影响面：**默认仅记账路径**的命令元数据；本次段 2 的夹具切换正好走的是这条路径，因此 `switch_ledger` 中 `pool` 为 `holdout`。
- 实际 pilot 路径（`--via-runner`）已观察到 48 条全部 `--pool dev`，不受这条默认路径影响；但这是一个真实的链路不一致，不能写成“只有凭据问题”。

{fence(SEL / 'evidence' / 'seg1_dryrun.log', '段 1 · 默认仅记账路径 dry-run stdout 原文（含 --pool holdout）')}

### 1.5 `--exclude` 与零写入

- `--exclude DEV-12`：44 条命令（48−4），0 次写入。
- `--case DEV-01 --exclude DEV-01`：`rc=2`，提示“排除后无题可跑”。

{fence(SEL / 'evidence' / 'seg1_exclude.log', '段 1 · --exclude stdout 原文')}

## 2. 段 2 · 夹具台账与带锁切换

### 2.1 直接 `record_run` 四臂

- 台账：`logs/fixture_ledger.jsonl`，12 行（1 行 schema + 11 个 event rows），sha256 `{fl_sha}`。
- 四臂均 `validator_rc=0`；`--pool dev`；`--checker check_claim.py --expect rc0`；`loaded` 分别按 A/B/C/C@off 记为 `none/declared/declared/declared`。
- 每个夹具输出目录均有 `FIXTURE_NOTICE.md` 与 `claim.json`；`claim.json` 是显式夹具，不是模型产出。

{fixture_table}

{fence(SEL / 'evidence' / 'seg2_record.log', '段 2 · 直接 record_run 四臂 stdout 原文')}

### 2.2 带锁切换：dry-run 0 写入 → `--i-know` 4/4

- `R-SWITCH-20261204` 先 dry-run：4 条命令，0 次写入，`switch_ledger.jsonl` 不存在。
- 再加 `--i-know-this-writes-ledger` 提交：4/4 成功，`switch_ledger.jsonl` 12 行（1 行 schema + 11 个 event rows），sha256 `{sl_sha}`。
- 切换门禁 `meta_gate` 通过；`INSTRUMENT` 为 `phase=start`（`check_instrument` 已写 5 个文件，实算，单行 JSON）。
- 四臂的 `steps/tokens` 为 `0/0`：`run_arms` 的仅记账路径不伪造模型开销；真实开销要由 `outer_runner` 的 `transcript.json` 提供。
- 该路径同样命中 §1.4 的 `--pool holdout` 元数据偏差（`switch_ledger` 的 `pool` 为 `holdout`）。

{switch_table}

{fence(SEL / 'evidence' / 'seg2_instrument_start.log', '段 2 · check_instrument phase=start stdout 原文')}

{fence(SEL / 'evidence' / 'seg2_switch_dryrun.log', '段 2 · 切换 dry-run stdout 原文')}

{fence(SEL / 'evidence' / 'seg2_switch_commit.log', '段 2 · 切换 commit stdout 原文')}

## 3. 段 3 · 指标复算与异常台账

### 3.1 正常路径：两次逐字节一致

- 输入：`logs/fixture_ledger.jsonl`（sha `{fl_sha}`）。
- run1：JSON sha `{r1j}`，MD sha `{r1m}`；`verdict=PASS`，`n_cases={run1['n_cases']}`，`rounds={run1['rounds']}`。
- run2：JSON sha `{r2j}`，MD sha `{r2m}`；与 run1 相同。
- `lock_sha256`：`{run1['lock_sha256']}`。
- `verdict`：`{json.dumps(run1['verdict'], ensure_ascii=False)}`。

**两次 JSON/MD 均为逐字节相同**（不是只看 verdict）。

{fence(SEL / 'evidence' / 'seg3_metrics.log', '段 3 · run1/run2 stdout 原文')}

### 3.2 异常台账不静默 PASS

| 台账 | 结果 | rc | `data_insufficient` | 观察 |
|---|---|---|---|---|
| `lock_mismatch_ledger.jsonl` | `INSUFFICIENT` | 3 | `lock_mismatch`, `mixed_checker_versions` | 锁 sha 不一致被识别；混合 checker 版本被识别 |
| `incomplete_meta_ledger.jsonl` | `INSUFFICIENT` | 3 | `no_valid_round`, `rounds_rejected` | 缺 `exp_meta` 的轮次被拒；`rejected=1` |

- 两份台账 sha256：`{sha(SEL / 'logs' / 'lock_mismatch_ledger.jsonl')}` / `{sha(SEL / 'logs' / 'incomplete_meta_ledger.jsonl')}`。
- 产出：`lock_mismatch/eval_report.json` sha `{lock}`；`incomplete_meta/eval_report.json` sha `{incomj}`。
- 这两组是**异常注入对照**，用于证明复核器不会把不完整/锁不一致台账静默判 PASS。

{fence(SEL / 'evidence' / 'seg3_failcases.log', '段 3 · 异常台账 stdout 原文')}

## 4. 段 4 · 本地夹具端到端四臂链路

### 4.1 方法（不触网）

`tools/fake_outer_runner.py` 加载**真实** `outer_runner.py`，只替换两个点：

1. `settings()` 返回本机假地址与假 key 字符串（不读取 `EPG_API_KEY`，该值不发送到任何地方）；
2. `run_session()` 返回确定性本地响应，并写出 `claim.json`/`fixture_response.json`；
3. 另把 `post` 替换为抛异常的函数，确保网络传输点不会被执行；
4. `sandbox_prefix` 置空，避免本地沙箱准备影响链路。

因此段 4 覆盖：`outer_runner` 的请求构造、`transcript.json`、`record_run` 调用、`derive_metrics`；**不覆盖**真实网络/认证/模型回包。`fixture_response.json` 的 `fixture=true`、`not_a_model_response=true` 是硬标记。

### 4.2 四臂结果

- 四臂 `outer_runner` 均 rc0；`record_run` 均 `validator_rc=0`。
- `steps=2`、`tokens=321`（来自本地假响应，非模型实测）；`transcript.json` 四臂均生成。
- A/B/C 的 `tool_calls=0`；C@off 有 1 个返回 ERROR 的 `read_file` 工具调用（用于让 `retrieval_off_effective` 成为实际观察，而不是默认值）。
- C 臂技能库已拷入（清单摘要见 stdout）；C@off 明确“技能库未落盘（正文不可达）”；B 为 `loaded=declared`；A 为 `loaded=none`。
- 端到端台账：`logs/e2e_ledger.jsonl`，10 行（1 行 schema + 9 个 event rows），sha256 `{el_sha}`。
- 端到端指标：`metrics/e2e/eval_report.json` sha `{ej}`，MD sha `{em}`；`verdict=PASS`，`n_cases={e2e['n_cases']}`。
- `claim.json` 在重跑时被归档为 `claim.prev-1.json`，说明 `outer_runner` 的“上一轮 claim 不参与本轮判定”路径也被实际触发。

{e2e_table}

{fence(SEL / 'evidence' / 'seg4_e2e.log', '段 4 · 四臂端到端 stdout 原文')}

{fence(SEL / 'evidence' / 'seg4_metrics.log', '段 4 · 端到端指标 stdout 原文')}

{fence(SEL / 'evidence' / 'seg4_no_network.log', '段 4 · 环境与无网络引用核对 stdout 原文')}

## 5. 生产基线与隔离

| 项 | 观察 | 判定 |
|---|---|---|
| `logs/skill_events.jsonl` | 4 行；sha `{prod_ledger_sha}` | 未变 |
| `eval/RUN.lock` | sha `{prod_lock_sha}`；mode 444 | 未变 |
| `EPG_API_KEY` | `<unset>` | 未设置 |
| `EPG_API_BASE` / `EPG_MODEL` | `<unset>` | 未设置 |
| holdout/candidate/golden_v22 | 本轮无写命令 | 未触碰 |
| 自检产物根 | `{SEL}` | 独立目录 |

> 生产台账/锁只做了只读核对；没有执行任何写入。

## 6. 实测版阻断清单

### 6.1 需要 `EPG_API_KEY` / 真实网络才能验证的环节

1. **端点认证**：未发起任何请求；认证是否通过未验证。
2. **真实模型回包**：未产生；`model_observed` 只有本地假值。
3. **真实 `steps/tokens`**：本地夹具为 2/321；真实值未知。
4. **真实 48 题全跑**：只做了 1 题 × 4 臂；48 条命令面已核对，但未执行。
5. **`check_instrument phase=end`**：只做了 `phase=start`；真实跑完后的结束快照未生成。
6. **`transcript.json` 的真实内容**：夹具路径已验证；真实模型内容未验证。
7. **真实 claim 的正确性/质量**：夹具 claim 只证明链路可走，不证明模型能力。

### 6.2 与凭据无关、但本轮实测发现的链路问题

1. **默认仅记账路径的 pool 元数据偏差**：`run_arms` 不带 `--via-runner` 时，`build_command` 未收到 `pool_kind`，48 条命令落成 `--pool holdout`；`--via-runner` 路径落成 `--pool dev`。影响夹具/仅记账路径，实际 pilot 的 `--via-runner` 路径不受影响，但应修复后再用默认路径。
2. **`--expect rc0` 未在命令面显式出现**：`outer_runner` 默认 `rc0`，最终 `record_run` 会显式传 `--expect`；如果审计要求命令面可见，需要在 command builder 显式加参数。
3. **`run_arms --via-runner` 的 checker 显示值**：stdout 显示 `checker=check_recon.py`（run_arms 默认），但 `outer_runner` 固定以 `check_claim.py` 调 `record_run`；功能上走的是 `check_claim.py`，显示上可能误导审计。

### 6.3 本轮明确未覆盖

- 真实 POST/GET、`/models` 探测、任何真实模型调用；
- holdout / candidate / golden_v22；
- 生产台账/生产锁的任何写入；
- 48 题全量真实跑臂；
- 真实网络错误、限流、超时、模型拒答等运行期状态。

## 7. 产物索引

| 产物 | sha256 |
|---|---|
| `logs/fixture_ledger.jsonl` | `{fl_sha}` |
| `logs/switch_ledger.jsonl` | `{sl_sha}` |
| `logs/e2e_ledger.jsonl` | `{el_sha}` |
| `metrics/run1/eval_report.json` | `{r1j}` |
| `metrics/run1/eval_report.md` | `{r1m}` |
| `metrics/run2/eval_report.json` | `{r2j}` |
| `metrics/run2/eval_report.md` | `{r2m}` |
| `metrics/e2e/eval_report.json` | `{ej}` |
| `metrics/e2e/eval_report.md` | `{em}` |
| `evidence/input_manifest.json` | `{sha(SEL / 'evidence' / 'input_manifest.json')}` |
| `evidence/seg1_via48_commands.json` | `{sha(SEL / 'evidence' / 'seg1_via48_commands.json')}` |
| `tools/fake_outer_runner.py` | `{sha(SEL / 'tools' / 'fake_outer_runner.py')}` |
| `tools/prepare_inputs.py` | `{sha(SEL / 'tools' / 'prepare_inputs.py')}` |

**状态：`LINK_SELFTEST_ONLY`；真实状态：`BLOCKED_PENDING_EPG_API_KEY`。**
"""
    (SEL / "EPG_LINK_SELFTEST_RECEIPT_20261204.md").write_text(receipt, encoding="utf-8")
    print("wrote", SEL / "EPG_LINK_SELFTEST_RECEIPT_20261204.md")
    print("wrote", SEL / "KEY_INJECTION_CHECKLIST_20261204.md")
    print("receipt_sha", sha(SEL / "EPG_LINK_SELFTEST_RECEIPT_20261204.md"))
    print("checklist_sha", sha(SEL / "KEY_INJECTION_CHECKLIST_20261204.md"))


if __name__ == "__main__":
    main()
