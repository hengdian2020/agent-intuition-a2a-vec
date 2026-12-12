#!/usr/bin/env python3
"""EPG DEV 试跑扩展 v4：4 臂（v4 正式口径）× 2 题 × k 轮 —— **逐格直调 outer_runner**。

═══ v4 相对 v3 的改动 ═══
v3 用 run_arms 逐 case 打包跑，但 run_arms 会把该 case 的**全部 4 臂**都跑一遍
⇒ 已记账的臂会被重复消耗配额（还会推高 429 风险）。
v4 改为**直调 outer_runner 单格**：--arm 单值 ⇒ 一次只跑一格，配额精确可控。

═══ 为什么直调 outer_runner 是安全的（已核对源码）═══
  - outer_runner 自带记账：末尾调 record_run 写台账（含 steps/tokens/model_observed）；
  - task_id 算法与 run_arms 完全一致：sha256("round|case|arm|condition")[:12]
    （outer_runner.py L191-193 与 run_arms.py L55-57 同式）；
  - record_run 按 task_id 判重（已有 validator 事件则拒写，rc≠0）⇒ 不会双记；
  - outer_runner rc=3（API 失败）时**不记账**⇒ 失败格重跑干净。

═══ 限流与重试（依据 v2/v3 实测）═══
  - 实测：v2 中 180s 冷却后仍 429（http=429 Request Rate Reaches Maximum Limit）；
    失败臂在窗口内持续消耗配额（429 本身也是请求）。
  - 策略：格间冷却 300s；429 → 冷却 600s 后重试（最多 3 次）；
    网络类失败（SSL EOF / 读超时）→ 冷却后重试（最多 2 次）。
  - 断点续跑：台账已有 (round, case, arm, condition) 的格一律跳过。

口径（何工 2026-12-04 裁定 + 第五波 v2 修订第 2 条）：
  - 池＝dev 池（--pool dev），holdout 计数必须为 0
  - 凭据仅经进程环境变量注入，不落盘、不回显
  - 独立台账（append-only），绝不写生产台账 logs/skill_events.jsonl
"""
from __future__ import annotations

import glob
import json
import os
import re
import subprocess
import sys
import time

S = "/Users/apple/.sclaw/workspace/agent_sop"
PY = "/Library/Developer/CommandLineTools/usr/bin/python3"
E = "/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204"
# [FIX-PARAM-20261212] 何工 2026-12-12 开工令①：台账与分批参数化。
#   EPG_LEDGER  指定本次跑批台账；未指定时回落旧试跑台账（仅为向后兼容，
#               正式 T3-7 **必须**显式指定，严禁写旧 40 格试跑台账）。
#   EPG_ROUNDS  逗号分隔轮次，支持分批（第一批 K4–K6，第二批 K7–K8）。
LEDGER = os.environ.get("EPG_LEDGER", "").strip() or os.path.join(
    E, "logs", "dev_pilot_4arm_ledger.jsonl")
PROD = os.path.join(S, "logs", "skill_events.jsonl")
LOCK = os.path.join(S, "eval", "RUN.lock")
_ROUNDS_ENV = [r.strip() for r in os.environ.get("EPG_ROUNDS", "").split(",") if r.strip()]
ROUNDS = _ROUNDS_ENV or ["R-DEV-PILOT-K%d" % k for k in range(4, 9)]
CASES = ["DEV-01", "DEV-10"]
ARMS = (("A", "retrieval_on"), ("B", "retrieval_on"),
        ("C", "retrieval_on"), ("C", "retrieval_off"))
SEED = 20261204
COOLDOWN = int(os.environ.get("EPG_COOLDOWN", "300"))
COOLDOWN_429 = int(os.environ.get("EPG_COOLDOWN_429", "600"))
MAX_RETRY_NET = 2
MAX_RETRY_429 = 3
POOL = os.path.join(S, "eval", "golden_dev.md")
RUNS = os.path.join(S, "eval", "runs")
# 池表里的 task_class：DEV-01=monthly_close，DEV-10=recon_audit（与 run_arms 的 pool_lib 同源）
CLASS_OF = {"DEV-01": "monthly_close", "DEV-10": "recon_audit"}


def credential() -> str:
    for p in glob.glob("/Users/apple/.sclaw/agent/scnet-credentials/*.json"):
        try:
            d = json.load(open(p, encoding="utf-8"))
            k = (d.get("scnet") or {}).get("key", "")
            if k:
                return k
        except Exception:
            continue
    raise SystemExit("未找到可用的 SCNet 客户端凭据")


def sha(p: str) -> str:
    import hashlib
    try:
        return hashlib.sha256(open(p, "rb").read()).hexdigest()
    except Exception:
        return "<absent>"


def nlines(p: str) -> int:
    try:
        return sum(1 for _ in open(p, encoding="utf-8"))
    except Exception:
        return 0


def done_keys() -> set:
    out = set()
    if not os.path.isfile(LEDGER):
        return out
    for line in open(LEDGER, encoding="utf-8"):
        if '"event"' not in line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("event") != "validator":
            continue
        em = r.get("exp_meta") or {}
        out.add((em.get("round_id"), em.get("case_id"), em.get("arm"), em.get("condition")))
    return out


def main() -> int:
    env = dict(os.environ)
    env.update({
        "EPG_API_KEY": credential(),
        "EPG_API_BASE": "https://api.scnet.cn/api/llm/v1",
        "EPG_MODEL": "SCNet-Max",
    })
    # 不继承父会话的沙箱代理：代理端口会轮换，失效端口会让 outer_runner
    # 在第一次 HTTP 请求时直接 Connection refused。跑批只访问 api.scnet.cn。
    # NO_PROXY 也清掉：它描述的是已失效代理的绕过规则，留着只会误导后续排查。
    #
    # [FIX-ENV-STRIP-20261212] 何工 2026-12-12 裁定③：剥离清单补齐至与
    # math_exp/epg_runner_guard.py 一致。新增 PYTHONPATH/PYTHONHOME/
    # PYTHONSTARTUP 与 CODEBUDDY_* —— 沙箱 shim 经 PYTHONPATH 劫持
    # subprocess，父会话结束后 broker 失效会让子进程永久挂死。
    for k in ("NODE_OPTIONS", "PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP",
              "HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy",
              "ALL_PROXY", "all_proxy",
              "CODEBUDDY_BROKERED_SHELL_ENV",
              "CODEBUDDY_SAFE_DELETE_BULK_THRESHOLD",
              "CODEBUDDY_SAFE_DELETE_BULK_STATE_DIR",
              "CODEBUDDY_SAFE_DELETE_BROKER_DELETE",
              "NO_PROXY", "no_proxy"):
        env.pop(k, None)
    # PYTHONPATH 置空串而非删除：确保 sitecustomize 不被从任何路径搜到。
    # 注意：这只保护本进程传给子进程的 env；启动器**自身**也要在不带
    # PYTHONPATH 的环境里拉起（见工单 §启动方式），否则 shim 已在 import 时生效。
    env["PYTHONPATH"] = ""
    env["PYTHONNOUSERSITE"] = "1"

    print("=== 起跑前基线 ===")
    print("  生产台账 : %d 行 / sha %s" % (nlines(PROD), sha(PROD)))
    print("  RUN.lock : sha %s" % sha(LOCK)[:32])
    print("  试跑台账 : %d 行 / sha %s" % (nlines(LEDGER), sha(LEDGER)[:16]))
    print("  冷却 %ds（429 后 %ds）" % (COOLDOWN, COOLDOWN_429), flush=True)

    have = done_keys()
    n_ok = n_giveup = 0
    t_start = time.time()

    for rd in ROUNDS:
        rdir = os.path.join(RUNS, rd)
        if not os.path.isdir(rdir):
            print("[skip] %s 无轮目录" % rd, flush=True)
            continue

        r = subprocess.run([PY, os.path.join(S, "eval/validators/check_instrument.py"),
                            "--round-dir", rdir, "--repo", S, "--write-phase", "start"],
                           capture_output=True, text=True, env=env, timeout=600)
        print("[phase=start] %s rc=%d" % (rd, r.returncode), flush=True)

        for case in CASES:
            for arm, cond in ARMS:
                if (rd, case, arm, cond) in have:
                    print("  [skip] %s/%s/%s:%s 已记账" % (rd, case, arm, "on" if cond == "retrieval_on" else "off"), flush=True)
                    continue

                # [FIX-ARM-LABEL-20261204] 短标签：显式带 condition，
                # 避免两个 C 臂在日志中显示为同一条 ".../C"（何工 2026-12-04
                # 21:55 指出人工扫日志容易看重）。台账 task_id 仍按原
                # ARM_MAP 传参，不变。
                short_cond = "on" if cond == "retrieval_on" else "off"
                label = "%s:%s" % (arm, short_cond)
                arg_label = arm if cond == "retrieval_on" else "%s@%s" % (arm, cond)
                cmd = [PY, os.path.join(S, "eval/validators/outer_runner.py"),
                       "--round", rd, "--case", case, "--arm", arg_label,
                       "--pool", "dev", "--class", CLASS_OF[case],
                       "--execute", "--ledger", LEDGER, "--repo", S]
                if arm == "B":
                    cmd += ["--inject-mode", "B"]
                elif arm == "C":
                    cmd += ["--inject-mode", "C"]
                    if cond == "retrieval_off":
                        cmd += ["--retrieval", "off"]

                net_try = 0
                r429_try = 0
                while True:
                    t0 = time.time()
                    try:
                        p = subprocess.run(cmd, capture_output=True, text=True,
                                           env=env, timeout=3600)
                        out = (p.stdout or "") + (p.stderr or "")
                        rc = p.returncode
                    except subprocess.TimeoutExpired:
                        out, rc = "TIMEOUT", 124
                    dt = time.time() - t0
                    # [FIX-429-DETECT-20261204] 定向匹配限流特征，避免裸 "429"
                    # 子串误伤（实测误报例：tokens=10429 / task_id=T-429abc /
                    # stdout_bytes=14290 会被原判定误认为限流；何工 2026-12-04
                    # 21:55 实证该误报无害：rc=0 分支先行短路，未误触发退避、
                    # 记账 rc/steps/tokens 完整）。
                    # 真实 429 形态（本轮 K6/DEV-01/C@retrieval_off 实测，rc=3）：
                    #   API 失败：第 2 轮失败：http=429 {"error":{"message":
                    #   "Request Rate Reaches Maximum Limit (request_id: ...
                    is429 = bool(re.search(r"http[ =]?429", out, re.I)) or \
                        ("Request Rate Reaches Maximum Limit" in out)
                    # rc!=0 且输出含裸 "429" ⇒ 可疑但未确证：不触发退避，仅标注，
                    # 避免静默丢失限流线索。
                    suspect429 = (not is429) and (rc != 0) and ("429" in out)
                    if suspect429:
                        print("    [warn] 输出含裸 '429' 但无 http=429 特征（rc=%d）"
                              "，按非限流处理" % rc, flush=True)
                    step_line = [l for l in out.splitlines() if "steps=" in l and "tokens=" in l]
                    detail = step_line[-1].strip()[:120] if step_line else (
                        out.strip().splitlines()[-1][:120] if out.strip() else "")
                    print("  [run] %s/%s/%s rc=%d 用时=%.0fs 429=%s | %s"
                          % (rd, case, label, rc, dt, is429, detail), flush=True)

                    if rc == 0:
                        n_ok += 1
                        have = done_keys()
                        break
                    if is429:
                        r429_try += 1
                        if r429_try > MAX_RETRY_429:
                            print("    [giveup] 429 重试 %d 次仍失败" % r429_try, flush=True)
                            n_giveup += 1
                            break
                        print("    [retry] 429 → 冷却 %ds 后重试（%d/%d）"
                              % (COOLDOWN_429, r429_try, MAX_RETRY_429), flush=True)
                        time.sleep(COOLDOWN_429)
                    else:
                        net_try += 1
                        if net_try > MAX_RETRY_NET:
                            print("    [giveup] 网络失败重试 %d 次仍失败" % net_try, flush=True)
                            n_giveup += 1
                            break
                        cd = COOLDOWN * net_try
                        print("    [retry] 网络失败 → 冷却 %ds 后重试（%d/%d）"
                              % (cd, net_try, MAX_RETRY_NET), flush=True)
                        time.sleep(cd)

                # 格间冷却
                # [FIX-LAST-20261212] 何工开工令①：原判断只比 arm 不比 cond，
                # 两个 C 臂（retrieval_on / retrieval_off）会被误判成同一格 ⇒
                # 收尾格多等一次冷却。改成整元组比较。
                last = (rd == ROUNDS[-1] and case == CASES[-1]
                        and (arm, cond) == ARMS[-1])
                if not last:
                    print("  [cooldown] %ds …" % COOLDOWN, flush=True)
                    time.sleep(COOLDOWN)

    print("\n=== 收尾核对 ===")
    print("  总耗时 %.0fs / 成功 %d 格 / 放弃 %d 格" % (time.time() - t_start, n_ok, n_giveup))
    print("  生产台账 : %d 行 / sha %s" % (nlines(PROD), sha(PROD)))
    print("  RUN.lock : sha %s" % sha(LOCK)[:32])
    print("  试跑台账 : %d 行 / sha %s" % (nlines(LEDGER), sha(LEDGER)[:16]))
    have = done_keys()
    want = {(rd, c, a, cd) for rd in ROUNDS for c in CASES for a, cd in ARMS}
    missing = sorted(want - have)
    print("  目标格 %d / 已记账 %d / 缺 %d" % (len(want), len(have & want), len(missing)))
    for m in missing:
        print("    缺:", m)
    return 0


if __name__ == "__main__":
    sys.exit(main())
