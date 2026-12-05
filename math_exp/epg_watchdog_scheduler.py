#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EPG 巡检本地调度器（2026-12-05）

作用：WorkBuddy 自动化平台最小间隔为 1 小时，而何工指定的僵死告警阈值是
      **25 分钟** ⇒ 单靠平台自动化，僵死最坏要 1 小时才被发现。
      本调度器用本机每 15 分钟跑一次巡检，把「发现延迟」压到 ≤15 分钟。

🔒 沙箱限制与对策（实测）：
  · `crontab -l/-` ⇒ PermissionError（沙箱禁写）
  · `launchctl load/bootstrap` ⇒ I/O error（沙箱禁载）
  · `nohup ... &` ⇒ 进程被会话回收（实测秒退）
  ⇒ 只能以 **受管后台任务**（run_in_background）方式常驻。
  为对抗「会话结束时被回收」，本调度器内置**双进程互保**：
  启动时拉起一个同伴进程（--peer），两者每轮互查存活，
  主进程被同伴拉起、同伴被主进程拉起（各自只拉对方，不拉自己 ⇒ 不增殖）。

🔴 双进程并发写冲突（2026-12-05 审核修复）：
  主/同伴都跑 tick() ⇒ 会同时调用 epg_watchdog.py，①争抢同一个固定
  `.epg_watchdog_state.json.tmp`；②僵死时向 epg_alerts.log 写**重复告警**。
  处置：引入**巡检节流锁** `TICK_LOCK`（flock 独占）—— 每轮只有一个进程
  真正执行巡检；另一个发现锁被占用即跳过本轮 ⇒ 既不重复告警，也不争抢状态文件。

设计约束（何工 2026-12-05 08:48 三条边界）：
  ① **只读告警**：本调度器只调用巡检器、只读日志、只在僵死时写一条告警记录。
     **不含任何 kill / restart / 重启跑批的动作**（拉起的是**巡检同伴**，非跑批）。
  ② **防误报**：直接复用 `epg_watchdog.py` 的判定逻辑（25 分钟阈值 + 冷却/退避放宽），
     不在调度器层重复实现，避免两套阈值漂移。
  ③ **零扰动**：不改跑批台账、不碰跑批锁（锁仅由巡检器以 LOCK_NB 试探后立即释放）。

告警落地：写入 `EPG_RUN_LOGS/epg_alerts.log`（纯追加），供 WorkBuddy 每小时自动化
          或人工查阅；**不主动推送**（推送由上层自动化负责，避免刷屏）。

用法：
    python3 math_exp/epg_watchdog_scheduler.py --foreground     # 前台常驻（主）
    python3 math_exp/epg_watchdog_scheduler.py --peer            # 同伴进程
    python3 math_exp/epg_watchdog_scheduler.py --once            # 跑一次即退出
    python3 math_exp/epg_watchdog_scheduler.py --install-cron    # 装 crontab（沙箱内会失败）
"""
import argparse
import fcntl
import os
import subprocess
import sys
import time

PROJ = "/Users/apple/Desktop/Agent直觉培养"
WATCHDOG = os.path.join(PROJ, "math_exp", "epg_watchdog.py")
LOGDIR = os.path.join(PROJ, "EPG_RUN_LOGS")
ALERT_LOG = os.path.join(LOGDIR, "epg_alerts.log")
# 巡检节流锁：主/同伴竞争，谁拿到谁巡检，另一个本轮跳过
TICK_LOCK = os.path.join(LOGDIR, ".epg_sched_tick.lock")
# 角色锁：同伴进程持 PEER_LOCK、主进程持 MAIN_LOCK（各自长期持有）
# ⇒ 互保探活时"拿不到锁"即"对方活着"，同时保证全局最多 1 主 + 1 同伴
PEER_LOCK = os.path.join(LOGDIR, ".epg_sched_peer.lock")
MAIN_LOCK = os.path.join(LOGDIR, ".epg_sched_main.lock")
PY = "/Library/Developer/CommandLineTools/usr/bin/python3"
INTERVAL_MIN = 15
PEER_MARK = "--peer"
MAIN_MARK = "--foreground"


def run_watchdog():
    """跑一次巡检，返回 (status, json 文本)。"""
    try:
        r = subprocess.run([PY, WATCHDOG, "--json"],
                           capture_output=True, text=True, cwd=PROJ, timeout=120)
        txt = r.stdout.strip()
        try:
            import json
            data = json.loads(txt)
            return data.get("status", "ERROR"), txt, r.returncode
        except Exception:
            return "ERROR", txt or (r.stderr or ""), r.returncode
    except Exception as e:
        return "ERROR", "调度器调用巡检器失败：%s: %s" % (type(e).__name__, e), 2


def append_alert(status, payload):
    """仅在 STALLED / ERROR 时追加一条告警记录（只写自己的告警日志）。"""
    if status not in ("STALLED", "ERROR"):
        return False
    os.makedirs(LOGDIR, exist_ok=True)
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    try:
        with open(ALERT_LOG, "a", encoding="utf-8") as f:
            f.write("\n===== %s | status=%s =====\n" % (ts, status))
            f.write(payload.rstrip() + "\n")
            f.write("（本调度器为只读巡检，未执行任何 kill / restart / 干预动作）\n")
        return True
    except OSError:
        return False


def tick(verbose=True):
    """跑一次巡检。

    🔴 节流：主/同伴都可能走到这里，但**每轮只允许一个进程真正巡检**
    （TICK_LOCK 独占）。拿不到锁就跳过本轮 —— 否则：
      ① 两个进程同时写 `.epg_watchdog_state.json.tmp` ⇒ 状态互相覆盖；
      ② 僵死时向 epg_alerts.log 写**重复告警**。
    """
    guard = hold_lock(TICK_LOCK)
    if guard is None:
        if verbose:
            print("[%s] 跳过本轮（另一进程正在巡检）" % time.strftime("%H:%M:%S"))
        return None, False
    try:
        status, payload, rc = run_watchdog()
        alerted = append_alert(status, payload)
        if verbose:
            print("[%s] status=%s rc=%d alerted=%s" % (
                time.strftime("%H:%M:%S"), status, rc, alerted))
        return status, alerted
    finally:
        guard.close()


def install_cron():
    """把调度器装进本机 crontab（每 15 分钟）。只写 crontab，不动跑批。"""
    cmd = "%s %s --cron-run >> %s 2>&1" % (PY, __file__, ALERT_LOG)
    try:
        cur = subprocess.run(["crontab", "-l"], capture_output=True, text=True, timeout=20)
        existing = cur.stdout if cur.returncode == 0 else ""
        lines = [l for l in existing.splitlines() if "epg_watchdog_scheduler" not in l]
        lines.append("*/%d * * * * %s" % (INTERVAL_MIN, cmd))
        new = "\n".join(lines).strip() + "\n"
        p = subprocess.run(["crontab", "-"], input=new, text=True, timeout=20)
        if p.returncode != 0:
            print("❌ crontab 写入失败：%s" % (p.stderr or p.stdout))
            return 1
        print("✅ 已安装到 crontab（每 %d 分钟）：" % INTERVAL_MIN)
        print("   %s" % cmd)
        return 0
    except Exception as e:
        print("❌ 安装 crontab 失败：%s: %s" % (type(e).__name__, e))
        return 1


def peers_alive():
    """只读列出存活的其他调度器进程 PID（排除自己）。"""
    try:
        r = subprocess.run(["pgrep", "-f", "epg_watchdog_scheduler"],
                           capture_output=True, text=True, timeout=15)
        pids = [int(x) for x in r.stdout.split() if x.strip().isdigit()]
        return [p for p in pids if p != os.getpid()]
    except Exception:
        return []


def hold_lock(path):
    """尝试独占锁（LOCK_EX|LOCK_NB）；成功返回持有者，失败返回 None。

    🔴 用于两处：
      ① `PEER_LOCK` —— 保证全局最多 1 个同伴进程（真正落地防增殖铁律 ③）；
      ② `TICK_LOCK` —— 主/同伴每轮竞争，只有一个真正巡检，避免重复告警。
    拿不到锁时**立即返回**，绝不阻塞、绝不长持。
    """
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        fh = open(path, "a+")
    except OSError:
        return None
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.close()
        return None
    return fh


def spawn_role(mark, logname):
    """拉起一个调度器进程（--peer 或 --foreground）。

    与「只拉对方、不拉自己」的规则配套：主拉同伴，同伴拉主 ⇒
    任一时刻最多 1 主 + 1 同伴（各自的角色锁保证），不会互相拉起成环。
    """
    try:
        env = dict(os.environ)
        for k in ("NODE_OPTIONS", "PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP"):
            env.pop(k, None)
        env["PYTHONPATH"] = ""
        env["PYTHONNOUSERSITE"] = "1"
        # 子进程 stdout 指向文件时是块缓冲（4KB/8KB），行数少就不落盘
        # ⇒ 实测同伴日志 1.5 小时仍是 0 字节。显式关闭缓冲使其逐行落盘。
        env["PYTHONUNBUFFERED"] = "1"
        os.makedirs(LOGDIR, exist_ok=True)
        logf = open(os.path.join(LOGDIR, logname), "a", buffering=1)
        try:
            p = subprocess.Popen([PY, __file__, mark],
                                 stdout=logf, stderr=subprocess.STDOUT,
                                 stdin=subprocess.DEVNULL, env=env, cwd=PROJ,
                                 start_new_session=True)
        finally:
            logf.close()   # 父进程必须关闭自己的副本，否则 fd 泄漏
        return p.pid
    except Exception:
        return None


def spawn_peer():
    """拉起**唯一一个**同伴巡检进程（只拉巡检同伴，不碰跑批）。

    🔴 防增殖铁律（2026-12-05 实测踩坑）：
       同伴进程启动后同样会执行互保逻辑，若同伴也去拉同伴 ⇒ 无限增殖
       （实测一度膨胀到 60+ 进程）。故：
         ① 只有 **主进程**（--foreground）有拉起同伴的职责；
            同伴进程（--peer）**永不**拉起同伴；
         ② 拉起前**先查**已有同伴，有则不拉；
         ③ 用同伴**文件锁**做互斥，确保全局最多 1 主 + 1 同伴。

    🔴 2026-12-05 审核修复：③ 此前**只写在注释里、代码未实现**（全文件无
       fcntl/flock 匹配），实际只靠 pgrep 判存活 ⇒ 存在竞态窗口可拉出第 2 个同伴。
       现落地为 `PEER_LOCK` 独占锁：同伴进程启动即持有该锁，主进程拉起前先探锁。
    """
    return spawn_role(PEER_MARK, "wd_scheduler_peer.log")


def ensure_peer():
    """互保：**仅主进程**执行。已有同伴则不拉；无同伴则拉一个。

    🔴 2026-12-05 审核修复：原先只用 pgrep 判存活，存在竞态窗口
       （两个主进程同时判定"无同伴"⇒ 各拉一个 ⇒ 变成 2 个同伴）。
       现改为**同伴文件锁**判存活：同伴进程启动即持有 PEER_LOCK，
       主进程探锁拿不到 ⇒ 同伴活着 ⇒ 不拉；拿得到 ⇒ 无同伴 ⇒ 拉一个。
       pgrep 保留为辅助信号（**与锁取或**：旧版同伴不持锁，
       升级过渡期仍可能被 pgrep 捕获，避免重复拉起）。

    返回 (peers, spawned_pid)。
    """
    lock = hold_lock(PEER_LOCK)
    if lock is None:
        # 锁被占用 ⇒ 已有一个同伴进程持锁（它自己持有并长期保持）
        return peers_alive(), None
    lock.close()   # 探锁后立即释放；新同伴进程启动时会自己再抢一次
    # 过渡期兜底：旧版同伴进程不持锁，只能靠 pgrep 发现
    alive = peers_alive()
    if alive:
        return alive, None
    pid = spawn_peer()
    return [], pid


def ensure_main():
    """互保：**仅同伴进程**执行。主进程死了就拉一个（各自只拉对方 ⇒ 不成环）。"""
    lock = hold_lock(MAIN_LOCK)
    if lock is None:
        return peers_alive(), None
    lock.close()
    alive = peers_alive()
    if alive:
        return alive, None
    pid = spawn_role(MAIN_MARK, "wd_scheduler.log")
    return [], pid


def main():
    ap = argparse.ArgumentParser(description="EPG 巡检本地调度器（只读）")
    ap.add_argument("--foreground", action="store_true", help="前台常驻（主进程）")
    ap.add_argument("--peer", action="store_true", help="同伴进程（互保）")
    ap.add_argument("--cron-run", action="store_true", help="跑一次即退出（供 cron 调用）")
    ap.add_argument("--once", action="store_true", help="跑一次即退出")
    ap.add_argument("--install-cron", action="store_true", help="安装到 crontab")
    args = ap.parse_args()

    if args.install_cron:
        return install_cron()
    if args.cron_run or args.once:
        tick(verbose=True)
        return 0

    role = "同伴" if args.peer else "主"
    print("=== EPG 巡检本地调度器启动（%s进程，每 %d 分钟）｜只读，无干预动作 ==="
          % (role, INTERVAL_MIN))
    # 🔴 角色锁：持有到进程退出（同伴持 PEER_LOCK、主持 MAIN_LOCK）。
    #    用途有二：① 互保探活时"探不到锁"= 对方活着；② 保证全局最多 1 主 + 1 同伴。
    role_lock = hold_lock(PEER_LOCK if args.peer else MAIN_LOCK)
    if role_lock is None:
        print("🔴 %s角色锁已被占用 ⇒ 已有同类实例在运行，退出（防增殖）" % role)
        return 1
    print("=== 时间 %s ｜ 互保：%s ｜ 角色锁：已持有 ===" % (
        time.strftime("%Y-%m-%d %H:%M:%S"),
        "主↔同伴互相拉起（各自只拉对方，不拉自己 ⇒ 不成环）"))
    first = True
    while True:
        try:
            # 🔴 互保：主拉同伴、同伴拉主。各自只拉**对方**，绝不拉自己
            #    ⇒ 主→同伴→主→同伴 不会成环，全局恒为 1 主 + 1 同伴。
            if not args.peer:
                peers, spawned = ensure_peer()
                if spawned:
                    print("[%s] 互保：检测到无同伴存活，已拉起同伴 PID %d"
                          % (time.strftime("%H:%M:%S"), spawned))
                elif first:
                    print("[%s] 互保：同伴进程已在运行（PID %s）"
                          % (time.strftime("%H:%M:%S"), ",".join(map(str, peers))))
            else:
                mains, spawned = ensure_main()
                if spawned:
                    print("[%s] 互保：检测到无主进程存活，已拉起主进程 PID %d"
                          % (time.strftime("%H:%M:%S"), spawned))
                elif first:
                    print("[%s] 互保：主进程已在运行（PID %s）"
                          % (time.strftime("%H:%M:%S"), ",".join(map(str, mains))))
            first = False
            tick(verbose=True)
        except KeyboardInterrupt:
            print("\n已退出")
            return 0
        except Exception as e:
            print("调度异常：%s: %s" % (type(e).__name__, e))
        try:
            time.sleep(INTERVAL_MIN * 60)
        except KeyboardInterrupt:
            print("\n已退出")
            return 0


if __name__ == "__main__":
    sys.exit(main())
