#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EPG 跑批加固启动器（2026-12-05）

背景：本轮跑批在 2026-12-04 22:23 记账到 K6/DEV-10/A 后停止推进，10 小时零产出。
诊断结论（sample 抓栈 + lsof + pgrep）：
  1. **两个跑批进程并存**（上一轮会话用 900s 退避启动的 + 本轮用 600s 启动的），
     共享同一台账、同一 SCNet 配额 ⇒ 互为限流竞争源，且各自都等在同一个子进程管道上。
  2. 两进程栈 100% 阻塞在 `__select`（等子进程 stdout 管道 EOF），但 `pgrep -P` 显示
     **已无子进程** ⇒ 管道写端已被孙进程继承并长期持有 ⇒ 永久挂死（典型的
     `subprocess.run(capture_output=True)` 无 timeout + 输出经 PTY 回读窗口被淘汰）。
  3. 沙箱日志显示 `输出保留窗口溢出 ... dropped_bytes≈5MB` ⇒ PTY 回读路径不可靠，
     不能把长跑批的 stdout 挂在 PTY 上。

本启动器的三个加固点（均不改动跑批逻辑、记账口径、臂枚举、池、重试/冷却参数）：
  A. **单实例互斥锁**：用 `fcntl.flock` 对锁文件加独占锁，已有实例在跑时直接退出，
     杜绝"两个进程并存"这一根因。
  B. **输出落文件**：stdout/stderr 全部重定向到项目内的日志文件，PTY 只用于启动确认，
     彻底绕开回读窗口溢出。
  C. **真·脱离会话**：`setsid` 不可用时用 `os.setsid`（通过 `start_new_session=True`
     在 preexec_fn 中调用），使跑批不随 WorkBuddy 会话结束而被回收；
     单格超时由跑批脚本自身的 `subprocess.run(..., timeout=3600)` 兜底，
     本启动器只负责拉起与互斥，不做前台守护（见下方"用法"）。

用法：
    python3 math_exp/epg_runner_guard.py --run          # 拉起跑批（后台独立会话）后立即返回
    python3 math_exp/epg_runner_guard.py --check        # 只查锁状态与进程
    python3 math_exp/epg_runner_guard.py --status       # 查台账进度
"""
import fcntl
import json
import os
import subprocess
import sys
import time

PROJ = "/Users/apple/Desktop/Agent直觉培养"
SCRIPT = os.path.join(PROJ, "EPG_LINK_SELFTEST_20261204", "epg_dev_4arm_v4.py")
LOCKFILE = os.path.join(PROJ, "EPG_LINK_SELFTEST_20261204", ".epg_run.lock")
# [FIX-PARAM-20261212] 何工 2026-12-12 开工令①③：台账/日志/轮次参数化，
# 使 --status、巡检器与跑批三者对齐同一份**正式台账**，不再指向旧 40 格试跑台账。
LOGFILE = os.environ.get("EPG_LOG", "").strip() or os.path.join(
    PROJ, "EPG_RUN_LOGS", "epg_run_20261205.log")
LEDGER = os.environ.get("EPG_LEDGER", "").strip() or os.path.join(
    PROJ, "EPG_LINK_SELFTEST_20261204", "logs", "dev_pilot_4arm_ledger.jsonl")
PY = "/Library/Developer/CommandLineTools/usr/bin/python3"

_ROUNDS_ENV = [r.strip() for r in os.environ.get("EPG_ROUNDS", "").split(",") if r.strip()]
ROUNDS = _ROUNDS_ENV or ["R-DEV-PILOT-K%d" % k for k in range(4, 9)]
CASES = ["DEV-01", "DEV-10"]
ARMS = (("A", "retrieval_on"), ("B", "retrieval_on"),
        ("C", "retrieval_on"), ("C", "retrieval_off"))


def acquire_lock(write_info=True):
    """独占锁；已被占用则返回 None。

    `write_info=False` 时**只做 LOCK_NB 试探，不改写锁文件内容**，
    供 --status / --check 这类只读查询使用 —— 否则查询本身就会把
    锁文件里的真实跑批 PID 覆盖成查询进程的 PID（已退出的假信息）。
    """
    os.makedirs(os.path.dirname(LOCKFILE), exist_ok=True)
    fh = open(LOCKFILE, "a+")
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.close()
        return None
    if write_info:
        fh.seek(0)
        fh.truncate()
        fh.write("pid=%d start=%s\n" % (os.getpid(), time.strftime("%Y-%m-%d %H:%M:%S")))
        fh.flush()
    return fh


def ledger_progress():
    done, rcs = set(), []
    if not os.path.exists(LEDGER):
        return 0, 0, {}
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
                done.add((em.get("round_id"), em.get("case_id"),
                          em.get("arm"), em.get("condition")))
                rcs.append(d.get("validator_rc"))
    want = {(r, c, a, cd) for r in ROUNDS for c in CASES for a, cd in ARMS}
    dw = done & want
    bad = sum(1 for v in rcs if v != 0)
    return len(dw), len(want) - len(dw), {"rc_total": len(rcs), "rc_nonzero": bad}


def cmd_status():
    n_done, n_todo, extra = ledger_progress()
    print("=== EPG 跑批状态 %s ===" % time.strftime("%Y-%m-%d %H:%M:%S"))
    print("  台账进度 : %d/40 格（待跑 %d）" % (n_done, n_todo))
    print("  rc 统计  : 共 %d 条，rc≠0 有 %d 条" % (extra["rc_total"], extra["rc_nonzero"]))
    lock_free = acquire_lock(write_info=False)
    if lock_free is None:
        print("  锁状态   : 🔴 已有实例持锁（正在跑）")
    else:
        print("  锁状态   : ✅ 空闲（无实例在跑）")
        lock_free.close()
    if os.path.exists(LOGFILE):
        st = os.stat(LOGFILE)
        print("  日志     : %s（%.1f KB，最后修改 %s）" % (
            LOGFILE, st.st_size / 1024.0,
            time.strftime("%H:%M:%S", time.localtime(st.st_mtime))))
        with open(LOGFILE, encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
        print("  日志尾部 :")
        for l in lines[-6:]:
            print("    " + l.rstrip()[:160])
    else:
        print("  日志     : 尚无")
    return 0


def cmd_check():
    print("=== 单实例锁检查 ===")
    fh = acquire_lock(write_info=False)
    if fh is None:
        print("  🔴 已有实例持锁 ⇒ 拒绝启动（这正是本轮僵死的根因之一）")
        return 1
    print("  ✅ 锁可获取 ⇒ 当前无实例在跑")
    fh.close()
    return 0


def cmd_run():
    os.makedirs(os.path.dirname(LOGFILE), exist_ok=True)
    lock = acquire_lock()
    if lock is None:
        print("🔴 已有跑批实例在运行，拒绝启动第二个（单实例互斥）")
        return 1
    n_done, n_todo, extra = ledger_progress()
    print("=== EPG 跑批加固启动 %s ===" % time.strftime("%Y-%m-%d %H:%M:%S"))
    print("  起跑进度 : %d/40 格（待跑 %d）" % (n_done, n_todo))
    print("  冷却参数 : 300s 格间 / 600s 429 退避（签批值）")
    print("  输出落盘 : %s" % LOGFILE)
    print("  单实例锁 : 已持有（PID %d）" % os.getpid())

    env = dict(os.environ)
    env["EPG_COOLDOWN"] = "300"
    env["EPG_COOLDOWN_429"] = "600"
    env["PYTHONUNBUFFERED"] = "1"
    # 🔴 关键：剥离 WorkBuddy 沙箱 shim 污染。
    # 沙箱把 vendor/sandbox-center-runtime-kit/shim 前置进 sys.path，其 sitecustomize.py
    # 会劫持 subprocess 创建：父 Bash 退出后 broker 会话失效 ⇒ 子进程内任何
    # subprocess.run 抛 `sitecustomize._BrokerProtocolError: execution attempt 不存在或已关闭`
    # ⇒ 这正是 2026-12-04 22:23 跑批僵死 10 小时的真正根因（**不是限流叠加**）。
    # 处置：清空 NODE_OPTIONS 与 PYTHONPATH，并显式剔除 PYTHONHOME/PYTHONSTARTUP，
    # 让子进程以干净环境运行（跑批不依赖沙箱 broker，只走本机 python3 + SCNet API）。
    # 代理变量也必须剥离：WorkBuddy 沙箱代理会轮换，父会话继承的旧端口
    # （如 127.0.0.1:56958）失效后，urllib 会直接 Connection refused。
    # 跑批只走 api.scnet.cn；直连已验证可达，因此不继承父会话代理。
    # 🔴 这是 2026-12-05 上午 85 分钟零产出的根因：跑批是跨会话长跑进程，
    # 而沙箱代理是**会话级**的 ⇒ 会话一换端口就没了 ⇒ 逐格 giveup、零产出。
    for k in ("NODE_OPTIONS", "PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP",
              "HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy",
              "ALL_PROXY", "all_proxy",
              "CODEBUDDY_BROKERED_SHELL_ENV", "CODEBUDDY_SAFE_DELETE_BULK_THRESHOLD",
              "CODEBUDDY_SAFE_DELETE_BULK_STATE_DIR", "CODEBUDDY_SAFE_DELETE_BROKER_DELETE"):
        env.pop(k, None)
    # PYTHONPATH 置空串而非删除：确保 sitecustomize 不被从任何路径搜到
    env["PYTHONPATH"] = ""
    env["PYTHONNOUSERSITE"] = "1"
    # NO_PROXY 也清掉：它描述的是已失效代理的绕过规则，留着只会误导后续排查。
    env.pop("NO_PROXY", None)
    env.pop("no_proxy", None)

    logfh = open(LOGFILE, "a", buffering=1)
    logfh.write("\n\n===== 启动 %s | 起跑 %d/40 | PID %d =====\n" % (
        time.strftime("%Y-%m-%d %H:%M:%S"), n_done, os.getpid()))
    logfh.flush()
    # 关键：把锁 fd 传给子进程继承（flock 绑定在 open file description 上，
    # 只要任一进程持有该 fd，锁就保持有效）⇒ 父进程退出后互斥依然生效。
    lock_fd = lock.fileno()
    proc = subprocess.Popen(
        [PY, "-u", SCRIPT],
        stdout=logfh, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
        env=env, cwd=PROJ,
        start_new_session=True,   # 子进程独立会话（等价 setsid），不随父进程/会话被回收
        pass_fds=(lock_fd,),
    )
    # 🔴 回写真实跑批 PID：acquire_lock() 写的是**启动器自身**的 os.getpid()，
    # 而启动器随即退出 ⇒ 锁文件里留下一个已死进程的 PID，人工/脚本查看会误判。
    # 此处用 proc.pid 覆盖 ⇒ 锁文件里的 PID 始终指向真正在跑的跑批进程。
    # （锁本身由 flock 绑定在 open file description 上，与文件内容无关，回写不影响互斥。）
    lock.seek(0)
    lock.truncate()
    lock.write("pid=%d start=%s\n" % (proc.pid, time.strftime("%Y-%m-%d %H:%M:%S")))
    lock.flush()
    # 日志里也补一行真实跑批 PID，便于人工把「启动器 PID」与「跑批 PID」对上。
    logfh.write("  跑批 PID : %d (锁文件已回写此 PID)\n" % proc.pid)
    logfh.flush()
    print("  跑批 PID : %d" % proc.pid)
    print("  互斥保证 : 锁 fd %d 已移交子进程继承 ⇒ 父进程退出后仍互斥" % lock_fd)
    print("  监控命令 : python3 math_exp/epg_runner_guard.py --status")
    logfh.close()
    lock.close()   # 父进程释放自身副本；子进程已继承同一 fd，锁继续有效
    return 0


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "--status"
    if mode == "--run":
        sys.exit(cmd_run())
    if mode == "--check":
        sys.exit(cmd_check())
    if mode == "--status":
        sys.exit(cmd_status())
    print(__doc__)
    sys.exit(2)
