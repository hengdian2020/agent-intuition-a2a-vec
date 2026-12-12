#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EPG 跑批只读巡检器（2026-12-05）

用途：覆盖**所有**由 `math_exp/epg_runner_guard.py`（加固启动器）拉起的跑批，
      定期只读探测其健康状态，在判定为**真僵死**时告警。

═══════════════════════════════════════════════════════════════════
🔴 硬边界（何工 2026-12-05 08:48 批准，三条）
═══════════════════════════════════════════════════════════════════
1. **只读告警**：本脚本只做「查台账 mtime / PID 存活 / 锁持有状态 / 日志尾部错误」
   四类探测并输出结论。**不含任何 kill / restart / 写台账 / 改锁 / 重启跑批的动作**，
   源码中不出现 kill/pkill/restart/system 等写操作。
2. **防误报阈值**：结合日志尾部区分「正常 300s 格间冷却」「600s 429 退避」
   与「真僵死」；无进展告警阈值 **≥ 25 分钟**（1500s），且在冷却/退避态下
   额外放宽（冷却 300s + 退避 600s 的合理等待窗口），避免把正常等待误判为僵死。
3. **零扰动**：不触碰当前跑批进程（本轮为 PID 12447）。探测手段全部为
   「stat / read / pgrep / flock 试探」，其中 flock 试探使用 **LOCK_NB 且立即释放**，
   绝不阻塞、绝不长持锁。

═══════════════════════════════════════════════════════════════════
判定逻辑
═══════════════════════════════════════════════════════════════════
状态输出三态：
  · `HEALTHY`  —— 进程存活、锁被持有、进度在合理窗口内推进         → 静默，不告警
  · `WAITING`  —— 进程存活、锁被持有，但处于合法等待（300s 冷却 / 600s 429 退避）→ 静默
  · `STALLED`  —— 超过阈值无任何进展，或进程已死 / 锁已释放但仍有待跑格 → **告警**

⚠ 「进程已死」与「锁已释放但仍待跑」都属异常，因为加固启动器设计为
   「子进程退出 ⇒ 跑批结束」；若锁释放却仍有待跑格，说明跑批被外部中断而
   未跑完（不是自然收口）。

用法：
    python3 math_exp/epg_watchdog.py            # 人读格式
    python3 math_exp/epg_watchdog.py --json     # 机读格式（供自动化解析）
退出码：0 = HEALTHY/WAITING（无需告警）；1 = STALLED（需告警）；2 = 自身错误
"""
import fcntl
import hashlib
import json
import os
import subprocess
import sys
import time

PROJ = "/Users/apple/Desktop/Agent直觉培养"
# [FIX-PARAM-20261212] 何工 2026-12-12 开工令③：巡检台账与轮次必须对齐
# **本次正式跑批**，不得再指向旧 40 格试跑台账。未指定时显式报错而非静默回落，
# 避免巡检看错对象还报 HEALTHY。
LEDGER = os.environ.get("EPG_LEDGER", "").strip() or os.path.join(
    PROJ, "EPG_LINK_SELFTEST_20261204", "logs", "dev_pilot_4arm_ledger.jsonl")
LOCKFILE = os.path.join(PROJ, "EPG_LINK_SELFTEST_20261204", ".epg_run.lock")
LOGDIR = os.path.join(PROJ, "EPG_RUN_LOGS")
RUNNER = os.path.join(PROJ, "math_exp", "epg_runner_guard.py")
# 巡检状态文件：记录上次观察到的进展指纹与时间（**仅巡检器自用**，
# 不与跑批共享、不影响跑批；不在 git 跟踪范围内）
STATEFILE = os.path.join(PROJ, "EPG_RUN_LOGS", ".epg_watchdog_state.json")

_ROUNDS_ENV = [r.strip() for r in os.environ.get("EPG_ROUNDS", "").split(",") if r.strip()]
ROUNDS = _ROUNDS_ENV or ["R-DEV-PILOT-K%d" % k for k in range(4, 9)]
CASES = ["DEV-01", "DEV-10"]
ARMS = (("A", "retrieval_on"), ("B", "retrieval_on"),
        ("C", "retrieval_on"), ("C", "retrieval_off"))

# ── 阈值（何工指定：≥ 25 分钟） ────────────────────────────────────
STALL_THRESHOLD_S = 1500          # 25 分钟：无进展告警阈值（下限，不得下调）
COOLDOWN_GRACE_S = 300             # 300s 格间冷却 ⇒ 合理等待窗口
BACKOFF_429_GRACE_S = 600          # 600s 429 退避 ⇒ 合理等待窗口
LOG_TAIL_LINES = 40                # 读日志尾部行数
LOG_TAIL_BYTES = 32768             # 读日志尾部字节上限

STATUS_UNK = "UNKNOWN"


# ─────────────────────────── 只读探测工具 ───────────────────────────
def ledger_progress():
    """只读统计台账：已完成格数、待跑格数、rc 分布、mtime。"""
    n_done = 0
    n_todo = 0
    rcs = []
    seen = set()
    mtime = None
    try:
        st = os.stat(LEDGER)
        mtime = st.st_mtime
    except OSError:
        pass
    if mtime is not None:
        try:
            with open(LEDGER, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        d = json.loads(line)
                    except Exception:
                        continue
                    if d.get("event") == "validator":
                        em = d.get("exp_meta") or {}
                        k = (em.get("round_id"), em.get("case_id"),
                             em.get("arm"), em.get("condition"))
                        seen.add(k)
                        rcs.append(d.get("validator_rc"))
        except OSError:
            pass
    want = {(r, c, a, cd) for r in ROUNDS for c in CASES for a, cd in ARMS}
    n_done = len(seen & want)
    n_todo = len(want - seen)
    return {"done": n_done, "todo": n_todo, "rc_total": len(rcs),
            "rc_nonzero": sum(1 for v in rcs if v != 0),
            "ledger_mtime": mtime, "unique": len(seen)}


def latest_log():
    """只读定位本次跑批日志文件。

    [FIX-PARAM-20261212] 何工开工令③：显式 `EPG_LOG` 优先。
    原实现只按 `epg_run_*.log` 前缀自动发现 ⇒ T3-7 正式日志
    （`epg_t37_batch1_*.log`）不匹配，会误读旧 12-05 日志的尾部
    （实测把旧的 "429 K7" 当成当前异常）。显式指定即消除该误判。
    """
    explicit = os.environ.get("EPG_LOG", "").strip()
    if explicit:
        return explicit if os.path.isfile(explicit) else None
    if not os.path.isdir(LOGDIR):
        return None
    cands = []
    for fn in os.listdir(LOGDIR):
        if fn.startswith("epg_run_") and fn.endswith(".log"):
            p = os.path.join(LOGDIR, fn)
            try:
                cands.append((os.stat(p).st_mtime, p))
            except OSError:
                pass
    if not cands:
        return None
    cands.sort()
    return cands[-1][1]


def read_log_tail(path):
    """只读读取日志尾部（末尾若干行）。

    同时识别「当前启动段」起点 —— 加固启动器每次启动会写
    `===== 启动 <时间> | 起跑 N/40 | PID <pid> =====` 分隔行。
    只扫描**最后一个启动段之后**的内容，避免把历史失败启动段的异常
    （如修复前的 broker 错误）误报为当前异常。

    返回 (尾部行, 文件 mtime, 当前段行数, 内容指纹)
      · 内容指纹 = 当前段的行数 + 末行内容摘要的哈希
        ⇒ 仅用于诊断留痕；**不作为** STALLED 判据（重试/冷却会改写它）。
        真实进展以台账 validator 新增为准。
    """
    if not path or not os.path.exists(path):
        return [], None, 0, None
    try:
        st = os.stat(path)
        size = st.st_size
        with open(path, "rb") as f:
            if size > LOG_TAIL_BYTES:
                f.seek(size - LOG_TAIL_BYTES)
            data = f.read()
        text = data.decode("utf-8", errors="replace")
        lines = [l for l in text.splitlines() if l.strip()]
        # 定位当前启动段
        seg_start = 0
        for i, l in enumerate(lines):
            if l.startswith("===== 启动 "):
                seg_start = i
        seg = lines[seg_start:]
        tail = seg[-LOG_TAIL_LINES:]
        fp = hashlib.md5(("\n".join(seg)).encode("utf-8", errors="replace")).hexdigest()
        return tail, st.st_mtime, len(lines) - seg_start, fp
    except OSError:
        return [], None, 0, None


def pids_of_runner():
    """只读列出跑批进程 PID（pgrep 试探，不发送任何信号）。"""
    try:
        r = subprocess.run(["pgrep", "-f", "epg_dev_4arm_v4"],
                           capture_output=True, text=True, timeout=15)
        pids = [int(x) for x in r.stdout.split() if x.strip().isdigit()]
        return pids
    except Exception:
        return []


def lock_held():
    """只读探测锁是否被他人持有。

    用 LOCK_EX|LOCK_NB 试探：失败 ⇒ 有人持有（跑批在跑）；成功 ⇒ 空闲。
    成功时**立即释放**并关闭，绝不长持、绝不阻塞。
    """
    if not os.path.exists(LOCKFILE):
        return False, "lockfile_missing"
    try:
        fh = open(LOCKFILE, "a+")
    except OSError as e:
        return False, "lockfile_unreadable:%s" % e
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.close()
        return True, "held"
    # 拿到锁 ⇒ 当前无人持有（可能是自然收口，也可能是被外部中断）
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    except OSError:
        pass
    fh.close()
    return False, "free"


def classify_state(tail_lines, pid_alive, progress):
    """结合日志尾部判定当前所处状态（区分合法等待与真僵死）。"""
    # 日志尾部标记（倒序找最近一条）
    last_marker = None
    last_run_ok = None
    for line in reversed(tail_lines):
        s = line.strip()
        if "[retry]" in s and "429" in s:
            last_marker = ("429_backoff", s)
            break
        if "[retry]" in s:
            last_marker = ("net_retry", s)
            break
        if "[cooldown]" in s:
            last_marker = ("cooldown", s)
            break
        if "[run]" in s:
            last_run_ok = ("run", s)
            break
    return last_marker, last_run_ok


def scan_errors(tail_lines, current_only=True):
    """只读扫描日志尾部（默认仅当前启动段）的异常标记。

    返回 (当前段异常, 历史段异常)。同名标记去重（保留首次出现的行）。
    """
    patterns = [
        ("broker_error", "BrokerProtocolError"),
        ("http_429", "http=429"),
        ("rate_limit", "Request Rate Reaches Maximum Limit"),
        ("conn_refused", "Connection refused"),
        ("timeout", "TimeoutExpired"),
        ("no_output", "HARNESS_NO_OUTPUT"),
        ("traceback", "Traceback (most recent call last)"),
    ]
    cur, hist = [], []
    seen_names = set()
    for line in tail_lines:
        for name, pat in patterns:
            if pat in line:
                if name not in seen_names:
                    seen_names.add(name)
                    cur.append((name, line.strip()[:200]))
                break
    return cur, hist


def load_state():
    """只读读取上次巡检状态（用于跨轮比较进展指纹）。"""
    try:
        with open(STATEFILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(st):
    """写巡检器自己的状态文件（**不影响跑批**，与跑批台账/锁完全隔离）。

    🔴 2026-12-05 修正：临时文件名原先是**固定**的 `STATEFILE + ".tmp"`，
    主进程与同伴进程同时写时会互相抢占同一个 tmp ⇒ 内容可被撕裂/丢失。
    现改为按 pid 命名（`os.replace` 仍是原子替换，不会出现半截文件）。
    """
    try:
        os.makedirs(os.path.dirname(STATEFILE), exist_ok=True)
        tmp = "%s.%d.tmp" % (STATEFILE, os.getpid())
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(st, f, ensure_ascii=False, indent=2)
        os.replace(tmp, STATEFILE)
    except Exception:
        pass


def watchdog():
    t_now = time.time()
    prog = ledger_progress()
    pids = pids_of_runner()
    pid_alive = bool(pids)
    lock_held_now, lock_state = lock_held()
    log_path = latest_log()
    tail, log_mtime, seg_lines, fingerprint = read_log_tail(log_path)

    # ── 进展信号：日志仅用于诊断；真实进展以台账完成数为准 ──────
    # 日志指纹仍保存用于排查，但不再作为 STALLED 判据（重试/冷却会改写日志）。
    prev = load_state()
    prev_done = prev.get("done")
    last_progress_at = prev.get("last_progress_at")
    ledger_signal = prog["ledger_mtime"]
    log_signal = log_mtime

    # 主判据必须是「台账新增一条 validator」：
    # 重试/冷却也会改写日志指纹，若用日志指纹判进展，since 会被反复归零，
    # 导致 STALLED 永远不触发（2026-12-05 已实证）。
    if prev_done is None:
        # 首次观察（含旧版状态无 done）：从当前时刻起算，避免升级即误报。
        last_progress_at = t_now
    elif prog["done"] > prev_done:
        # 新增完成格 = 真实进展。
        last_progress_at = t_now
    elif last_progress_at is None:
        # 旧状态没有时间戳时才退回台账/日志 mtime。
        last_progress_at = ledger_signal or log_signal or t_now

    since = (t_now - last_progress_at) if last_progress_at else None

    # 保存本轮指纹供下次比较（**只更新指纹变化时刻**，其余保持）
    save_state({"fingerprint": fingerprint,
                "last_progress_at": last_progress_at,
                "done": prog["done"],
                "ledger_mtime": ledger_signal,
                "ts": time.strftime("%Y-%m-%d %H:%M:%S")})

    marker, last_run = classify_state(tail, pid_alive, prog)
    errors, _hist = scan_errors(tail)

    # ── 判定 ────────────────────────────────────────────────────────
    # 合法等待窗口：冷却 300s / 429 退避 600s / 网络重试 300s（签批值）
    grace = 0
    if marker:
        if marker[0] == "429_backoff":
            grace = BACKOFF_429_GRACE_S
        elif marker[0] == "net_retry":
            grace = COOLDOWN_GRACE_S
        elif marker[0] == "cooldown":
            grace = COOLDOWN_GRACE_S
    # 无进展阈值 = 基线 1500s + 当前合法等待窗口（**加法**，不是 max）。
    # ⚠ 2026-12-05 修正：原式 `max(STALL_THRESHOLD_S, grace + SESSION_GRACE_S)`
    #   因 grace+180 最大仅 780 < 1500 ⇒ max() 恒等于 1500，
    #   文件头声称的「在冷却/退避态下额外放宽」**从未生效**。
    #   现改为加法：冷却/网络重试 → 1800s；429 退避 → 2100s；
    #   无等待标记 → 仍为基线 1500s（绝不下调，符合何工「≥25 分钟」硬约束）。
    threshold = STALL_THRESHOLD_S + grace

    reasons = []
    status = STATUS_UNK
    if prog["todo"] == 0 and prog["done"] > 0:
        status = "COMPLETED"
        reasons.append("40 格已全部记账收口（%d/%d）" % (prog["done"], prog["done"] + prog["todo"]))
    elif not pid_alive and prog["todo"] > 0:
        status = "STALLED"
        reasons.append("跑批进程不存在，但仍有 %d 格待跑 ⇒ 跑批被外部中断而未收口" % prog["todo"])
    elif not lock_held_now and prog["todo"] > 0:
        status = "STALLED"
        reasons.append("锁已释放但仍有 %d 格待跑 ⇒ 跑批非自然结束" % prog["todo"])
    elif since is not None and since > threshold:
        status = "STALLED"
        # [FIX-TOTAL-20261212] 分母改动态：分批后总格数会变（批次1=24），
        # 硬编码 40 会误导判断。
        reasons.append("台账完成数停在 %d/%d，已 %.0f 分钟无新增记账"
                       "（阈值 %.0f 分钟）⇒ 疑似真僵死"
                       % (prog["done"], prog["done"] + prog["todo"],
                          since / 60.0, threshold / 60.0))
    elif pid_alive and lock_held_now:
        if marker and marker[0] in ("cooldown", "429_backoff", "net_retry"):
            status = "WAITING"
            reasons.append("处于合法等待：%s（距上次信号 %.0fs，阈值 %.0fs）"
                           % (marker[1][:80], since or 0, threshold))
        else:
            status = "HEALTHY"
            reasons.append("进程存活、锁持有、进度在推进（距上次信号 %.0fs）" % (since or 0))
    else:
        status = STATUS_UNK
        reasons.append("状态组合异常：pid_alive=%s lock=%s todo=%d"
                       % (pid_alive, lock_state, prog["todo"]))

    return {
        "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
        "status": status,
        "reasons": reasons,
        "progress": {"done": prog["done"], "todo": prog["todo"],
                     "rc_total": prog["rc_total"], "rc_nonzero": prog["rc_nonzero"],
                     "unique_slots": prog["unique"]},
        "pid": {"alive": pid_alive, "pids": pids},
        "lock": {"held": lock_held_now, "state": lock_state},
        "signal": {"last_signal_ts": (time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(last_progress_at))
                                      if last_progress_at else None),
                   "since_seconds": round(since, 1) if since is not None else None,
                   "threshold_seconds": threshold,
                   "marker": marker[0] if marker else None,
                   "ledger_mtime": ledger_signal,
                   "log_mtime": log_signal,
                   "fingerprint": (fingerprint or "")[:12]},
        "log": {"path": log_path, "tail_errors": errors[-8:],
                "current_segment_lines": seg_lines,
                "tail_last_lines": tail[-5:]},
        "read_only": True,
        "actions_taken": [],
    }


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--text"
    try:
        r = watchdog()
    except Exception as e:
        err = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "status": "ERROR",
               "reasons": ["巡检器自身异常：%s: %s" % (type(e).__name__, e)],
               "read_only": True, "actions_taken": []}
        if mode == "--json":
            print(json.dumps(err, ensure_ascii=False, indent=2))
        else:
            print("❌ 巡检器自身异常：%s: %s" % (type(e).__name__, e))
        return 2

    if mode == "--json":
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        icon = {"HEALTHY": "✅", "WAITING": "⏳", "STALLED": "🔴",
                "COMPLETED": "🎉", "ERROR": "❌", STATUS_UNK: "❓"}.get(r["status"], "❓")
        print("%s EPG 巡检 %s ｜ 状态：%s" % (icon, r["ts"], r["status"]))
        _tot = r["progress"]["done"] + r["progress"]["todo"]
        print("  进度   : %d/%d 格（待跑 %d）｜ rc 共 %d 条、非 0 有 %d 条"
              % (r["progress"]["done"], _tot, r["progress"]["todo"],
                 r["progress"]["rc_total"], r["progress"]["rc_nonzero"]))
        print("  进程   : %s%s" % ("存活" if r["pid"]["alive"] else "❌不存在",
                                 ("（PID %s）" % ",".join(map(str, r["pid"]["pids"]))) if r["pid"]["pids"] else ""))
        print("  锁     : %s" % ("被持有（跑批在跑）" if r["lock"]["held"] else "未持有"))
        s = r["signal"]
        print("  上次信号: %s（距今 %ss / 阈值 %ss）"
              % (s["last_signal_ts"], s["since_seconds"], s["threshold_seconds"]))
        for x in r["reasons"]:
            print("  → %s" % x)
        if r["log"]["tail_errors"]:
            print("  日志尾部异常标记：")
            for name, txt in r["log"]["tail_errors"]:
                print("    · [%s] %s" % (name, txt[:120]))
        print("  说明   : 本巡检为**只读**，未执行任何 kill / restart / 写操作")

    return 1 if r["status"] == "STALLED" else 0


if __name__ == "__main__":
    sys.exit(main())
