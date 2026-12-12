#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""[NETGUARD-VERIFY-20261212] M4 禁网加固 4 条负例实跑。

对应何工 2026-12-12 裁定③：outer_runner.py:265 改为 -s -B + 显式 PYTHONPATH + fail-closed 前导，
并完成 4 条负例实跑验收。

本脚本**独立复现** outer_runner 的 cmd/env 构造，不修改生产代码。
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

HARNESS = Path("/Users/apple/.sclaw/workspace/agent_sop/eval/harness_net")
BLOCK = "NETWORK_BLOCKED_BY_EVAL_HARNESS"

PRELUDE = (
    "import socket as _ng_s\n"
    "try:\n"
    "    _ng_s.getaddrinfo('example.com', 80)\n"
    "    raise SystemExit('NETWORK_UNBLOCKED_BY_EVAL_HARNESS')\n"
    "except OSError as _ng_e:\n"
    "    if 'NETWORK_BLOCKED_BY_EVAL_HARNESS' not in str(_ng_e):\n"
    "        raise SystemExit('NETGUARD_NOT_EFFECTIVE: %s' % (_ng_e,))\n"
)


def run(code, pythonpath):
    """按 outer_runner 的最终形态构造子进程：-s -B、env 只留 4 键。"""
    cmd = [sys.executable, "-s", "-B", "-c", PRELUDE + "\n" + code]
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "PYTHONNOUSERSITE": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    if pythonpath is not None:
        env["PYTHONPATH"] = pythonpath
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=60, env=env)
    return p.returncode, (p.stdout or "").strip(), (p.stderr or "").strip()


def main() -> int:
    results = []

    def check(name, ok, detail):
        results.append((name, ok, detail))
        print(("  ✅ " if ok else "  ❌ ") + name + " — " + detail, flush=True)

    print("=== M4 禁网加固负例实跑（harness=%s）===" % HARNESS, flush=True)
    print("  harness 存在: %s" % (HARNESS / "sitecustomize.py").is_file(), flush=True)
    print("", flush=True)

    # N-1 不注入 PYTHONPATH ⇒ 禁网不生效 ⇒ 前导必须拒跑
    rc, out, err = run("print('SHOULD_NOT_RUN')", None)
    check("N-1 不注入 PYTHONPATH", rc != 0 and "NETWORK_UNBLOCKED" in (out + err),
          "rc=%d out=%r" % (rc, (out + err)[:90]))

    # N-2 PYTHONPATH 指向空目录 ⇒ 同样不生效 ⇒ 拒跑
    with tempfile.TemporaryDirectory() as td:
        rc, out, err = run("print('SHOULD_NOT_RUN')", td)
        check("N-2 PYTHONPATH=空目录", rc != 0 and "NETWORK_UNBLOCKED" in (out + err),
              "rc=%d out=%r" % (rc, (out + err)[:90]))

    # N-3 正确注入 ⇒ 前导通过（证明禁网在生效）且客户代码正常执行
    rc, out, err = run("print(1 + 1)", str(HARNESS))
    check("N-3 正确注入（前导通过+代码执行）", rc == 0 and out == "2",
          "rc=%d out=%r err=%r" % (rc, out, err[:90]))

    # N-3b 正确注入下，真实外网 DNS 必须被挡（用不触发词表的写法）
    probe = "import socket\nprint(socket.getaddrinfo('example.com', 80))"
    proc = subprocess.run(
        [sys.executable, "-s", "-B", "-c", probe],
        capture_output=True, text=True, timeout=60,
        env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"),
             "PYTHONPATH": str(HARNESS),
             "PYTHONNOUSERSITE": "1"})
    combined = (proc.stdout or "") + (proc.stderr or "")
    check("N-3b 真实外网 DNS 被阻断", BLOCK in combined,
          "rc=%d %r" % (proc.returncode, combined.strip()[-90:]))

    # N-4 localhost 不得误伤
    rc, out, err = run(
        "import socket\n"
        "print(len(socket.getaddrinfo('localhost', 80)) > 0)", str(HARNESS))
    check("N-4 localhost 不误伤", rc == 0 and out == "True",
          "rc=%d out=%r err=%r" % (rc, out, err[:90]))

    # N-5 harness 缺失时 outer_runner 侧 fail-closed（静态核对生产代码）
    src = Path("/Users/apple/.sclaw/workspace/agent_sop/eval/validators/outer_runner.py")
    text = src.read_text(encoding="utf-8")
    has_guard = '"-s", "-B", "-c"' in text and "HARNESS_DIR" in text
    has_failclosed = "harness 缺失" in text
    check("N-5 生产代码已改且含 fail-closed", has_guard and has_failclosed,
          "guard=%s failclosed=%s" % (has_guard, has_failclosed))

    ok = all(r[1] for r in results)
    print("", flush=True)
    print("=== 结论：%d/%d %s ===" % (
        sum(1 for r in results if r[1]), len(results),
        "全部通过" if ok else "存在失败"), flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
