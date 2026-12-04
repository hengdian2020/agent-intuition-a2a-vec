#!/usr/bin/env python3
"""
总控调度与验真脚本（Python 3.9.6 纯标准库）
严格贯彻四方分权与反自证约束：
1. --verify-ssot: 校验 SSOT_MANIFEST.sha256 单一事实源完整性
2. --verify-m1a: 独立重跑 a2a_vec/tests/run_tests.py 并扫描 E15 禁用依赖
3. --dispatch-qoder: 打包只读快照后调用 qoderclicn，通道返回空时严格挂起（绝不代填）
4. --dispatch-scnet: 剥离 NODE_OPTIONS + --confirm-network --confirm-write + delivery_token
5. --dispatch-workbuddy: 调用 WorkBuddy 外层 runner，隔离校验器写权限
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tri_agent_mcp import (
    SessionManager,
    discover_tri_agents,
    find_qoder_cli,
    run_cli_command,
    scnet_chat_prompt,
)

MANIFEST_PATH = os.path.join(ROOT, "orchestration", "SSOT_MANIFEST.sha256")
QODER_AUDIT_PKG = os.path.join(ROOT, "orchestration", "qoder_audit_pkg_m1a")


def verify_ssot() -> int:
    if not os.path.isfile(MANIFEST_PATH):
        print(f"[FAIL] 缺少单一事实源清单: {MANIFEST_PATH}")
        return 2
    mismatches = []
    checked = 0
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            expected_sha, filepath = line.split(None, 1)
            if not os.path.isfile(filepath):
                mismatches.append((filepath, "MISSING"))
                continue
            actual_sha = hashlib.sha256(open(filepath, "rb").read()).hexdigest()
            checked += 1
            if actual_sha != expected_sha:
                mismatches.append((filepath, f"expected={expected_sha[:12]} actual={actual_sha[:12]}"))
    if mismatches:
        print("[FAIL] SSOT 哈希不一致:")
        for fp, reason in mismatches:
            print(f"  - {fp}: {reason}")
        return 3
    print(f"[PASS] SSOT 单一事实源校验通过（{checked}/{checked} 文件哈希一致）")
    return 0


def verify_m1a() -> int:
    test_script = os.path.join(ROOT, "a2a_vec", "tests", "run_tests.py")
    proc = subprocess.run([sys.executable, "-B", test_script], cwd=ROOT, capture_output=True, text=True)
    sys.stdout.write(proc.stdout)
    sys.stderr.write(proc.stderr)
    if proc.returncode != 0:
        print(f"[FAIL] M1a 测试未通过 (rc={proc.returncode})")
        return proc.returncode
    print("[PASS] M1a 全量单测与 G1-G4 负例门禁实测通过")
    return 0


def dispatch_qoder(prompt_text: str) -> int:
    cli_path = find_qoder_cli()
    res = run_cli_command(
        cli_path=cli_path,
        args=["-p", prompt_text],
        cwd=QODER_AUDIT_PKG,
        timeout=240,
    )
    out = (res.get("stdout") or "").strip()
    if res["exit_code"] != 0 or not out:
        print("[HOLD] Qoder 通道返回空或异常，严格挂起放行（绝不代填或默认通过）")
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 4
    print(out)
    return 0


def dispatch_scnet(prompt_text: str, session_id: str = "") -> int:
    res = scnet_chat_prompt(
        message=prompt_text,
        session_id=session_id or None,
        confirm_network=True,
        confirm_write=True,
        cwd=ROOT,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["exit_code"] == 0 else 1


def dispatch_workbuddy(prompt_text: str, session_id: str = "") -> int:
    mgr = SessionManager()
    try:
        res = mgr.chat(
            message=prompt_text,
            session_id=session_id or None,
            cwd=ROOT,
            add_dirs=[ROOT],
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0 if not res.get("is_error") else 1
    finally:
        mgr.close_all()


def main() -> None:
    parser = argparse.ArgumentParser(description="EPG/A2A-VEC 三方总控调度器")
    parser.add_argument("--discover", action="store_true", help="探测三方无头 CLI")
    parser.add_argument("--verify-ssot", action="store_true", help="校验 SSOT_MANIFEST.sha256")
    parser.add_argument("--verify-m1a", action="store_true", help="独立重跑 M1a 测试套件")
    parser.add_argument("--dispatch-qoder", help="向 Qoder 发送只读盲审指令")
    parser.add_argument("--dispatch-scnet", help="向 SCNet 发送编码工单")
    parser.add_argument("--dispatch-workbuddy", help="向 WorkBuddy 发送外层执行令")
    parser.add_argument("--session-id", default="", help="可选会话 ID")
    args = parser.parse_args()

    if args.discover:
        print(json.dumps(discover_tri_agents(), ensure_ascii=False, indent=2))
        sys.exit(0)
    if args.verify_ssot:
        sys.exit(verify_ssot())
    if args.verify_m1a:
        sys.exit(verify_m1a())
    if args.dispatch_qoder:
        sys.exit(dispatch_qoder(args.dispatch_qoder))
    if args.dispatch_scnet:
        sys.exit(dispatch_scnet(args.dispatch_scnet, args.session_id))
    if args.dispatch_workbuddy:
        sys.exit(dispatch_workbuddy(args.dispatch_workbuddy, args.session_id))
    parser.print_help()


if __name__ == "__main__":
    main()
