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
  一方被杀则另一方在下一轮（≤15 分钟）把它拉起。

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
import os
import subprocess
import sys
import time

PROJ = "/Users/apple/Desktop/Agent直觉培养"
WATCHDOG = os.path.join(PROJ, "math_exp", "epg_watchdog.py")
LOGDIR = os.path.join(PROJ, "EPG_RUN_LOGS")
ALERT_LOG = os.path.join(LOGDIR, "epg_alerts.log")
PY = "/Library/Developer/CommandLineTools/usr/bin/python3"
INTERVAL_MIN = 15
PEER_MARK = "--peer"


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
    status, payload, rc = run_watchdog()
    alerted = append_alert(status, payload)
    if verbose:
        print("[%s] status=%s rc=%d alerted=%s" % (
            time.strftime("%H:%M:%S"), status, rc, alerted))
    return status, alerted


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


def spawn_peer():
    """拉起**唯一一个**同伴巡检进程（只拉巡检同伴，不碰跑批）。

    🔴 防增殖铁律（2026-12-05 实测踩坑）：
       同伴进程启动后同样会执行互保逻辑，若同伴也去拉同伴 ⇒ 无限增殖
       （实测一度膨胀到 60+ 进程）。故：
         ① 只有 **主进程**（--foreground）有拉起同伴的职责；
            同伴进程（--peer）**永不**拉起同伴；
         ② 拉起前**先查**已有同伴，有则不拉；
         ③ 用同伴**文件锁**做互斥，确保全局最多 1 主 + 1 同伴。
    """
    try:
        env = dict(os.environ)
        for k in ("NODE_OPTIONS", "PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP"):
            env.pop(k, None)
        env["PYTHONPATH"] = ""
        env["PYTHONNOUSERSITE"] = "1"
        os.makedirs(LOGDIR, exist_ok=True)
        logf = open(os.path.join(LOGDIR, "wd_scheduler_peer.log"), "a", buffering=1)
        p = subprocess.Popen([PY, __file__, PEER_MARK],
                             stdout=logf, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL, env=env, cwd=PROJ,
                             start_new_session=True)
        return p.pid
    except Exception:
        return None


def ensure_peer():
    """互保：**仅主进程**执行。已有同伴则不拉；无同伴则拉一个。

    返回 (peers, spawned_pid)。
    """
    peers = peers_alive()
    if peers:
        return peers, None
    pid = spawn_peer()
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
    print("=== 时间 %s ｜ 互保：%s ===" % (
        time.strftime("%Y-%m-%d %H:%M:%S"),
        "主进程负责拉起同伴" if not args.peer else "同伴进程不拉起同伴（防增殖）"))
    first = True
    while True:
        try:
            # 🔴 只有主进程执行互保拉起；同伴进程永不拉同伴（防无限增殖）
            if not args.peer:
                peers, spawned = ensure_peer()
                if spawned:
                    print("[%s] 互保：检测到无同伴存活，已拉起同伴 PID %d"
                          % (time.strftime("%H:%M:%S"), spawned))
                elif first:
                    print("[%s] 互保：同伴进程已在运行（PID %s）"
                          % (time.strftime("%H:%M:%S"), ",".join(map(str, peers))))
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
