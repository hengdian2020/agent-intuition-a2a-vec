#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""M4 正式跑批硬前置的回归测试：--output-format stream-json。

对应裁定：何工 2026-12-04 21:28「批准将 --output-format stream-json
写死为 M4 正式跑批硬前置」。

被测对象：RE_SKELETON_20261204/R3/harness/run_arm.py 的
          REQUIRED_OUTPUT_FORMAT 常量 与 assert_output_format() 断言。

运行：python3 RE_SKELETON_20261204/R3/harness/test_stream_json_precond.py
      （独立进程，不依赖 pytest；不调用 codebuddy、不发起任何模型调用）
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HARNESS = Path(__file__).resolve().parent


def _load():
    spec = importlib.util.spec_from_file_location("run_arm", HARNESS / "run_arm.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    m = _load()
    failures = []

    def check(name, cond, detail=""):
        if cond:
            print(f"  ✅ {name}")
        else:
            print(f"  ❌ {name} {detail}")
            failures.append(name)

    print("【1】常量与默认命令")
    check("REQUIRED_OUTPUT_FORMAT == 'stream-json'",
          m.REQUIRED_OUTPUT_FORMAT == "stream-json",
          f"实际={getattr(m, 'REQUIRED_OUTPUT_FORMAT', None)!r}")
    check("assert_output_format 存在且可调用", callable(getattr(m, "assert_output_format", None)))

    print("\n【2】负例：非 stream-json 必须被拒绝（fail-closed）")
    cases = [
        ("格式改回 json", ["codebuddy", "-p", "x", "--output-format", "json"], "OUTPUT_FORMAT_FORBIDDEN"),
        ("缺 --output-format", ["codebuddy", "-p", "x"], "OUTPUT_FORMAT_MISSING"),
        ("--output-format 后缺值", ["codebuddy", "--output-format"], "OUTPUT_FORMAT_MISSING"),
        ("格式为 text", ["codebuddy", "--output-format", "text"], "OUTPUT_FORMAT_FORBIDDEN"),
    ]
    for name, cmd, expect in cases:
        try:
            m.assert_output_format(cmd)
            check(name, False, "⇒ 未拦截（危险）")
        except SystemExit as e:
            check(name, expect in str(e), f"⇒ 拒绝码不符，实际={str(e)[:80]!r}")

    print("\n【3】正例：stream-json 必须通过（不得误伤）")
    for name, cmd in [
        ("标准形态", ["codebuddy", "--output-format", "stream-json"]),
        ("含其他参数", ["codebuddy", "-p", "x", "--model", "space-bunny",
                        "--output-format", "stream-json", "--max-turns", "24"]),
    ]:
        try:
            m.assert_output_format(cmd)
            check(name, True)
        except SystemExit as e:
            check(name, False, f"⇒ 被误拒：{str(e)[:80]}")

    print("\n【4】build_command() 产出的命令必须自带 stream-json")
    cmd = m.build_command("codebuddy", "prompt text", "space-bunny", sys.executable)
    i = cmd.index("--output-format") if "--output-format" in cmd else -1
    check("build_command 含 --output-format", i >= 0)
    check("build_command 的格式为 stream-json",
          i >= 0 and cmd[i + 1] == "stream-json",
          f"实际={cmd[i+1] if i >= 0 else None!r}")

    print("\n【5】回归防线：build_command 不得被改回非流式")
    # 若有人把 build_command 里的格式改掉，assert_output_format 仍会兜底拦截；
    # 此处直接验证兜底路径确实会抛错（模拟 build_command 返回 json 的情形）。
    try:
        m.assert_output_format(["codebuddy", "--output-format", "json"])
        check("兜底拦截生效", False, "⇒ 未拦截")
    except SystemExit:
        check("兜底拦截生效", True)

    print()
    if failures:
        print(f"❌ 失败 {len(failures)} 项：{failures}")
        return 1
    print("✅ 全部通过（8/8）：stream-json 硬前置生效且 fail-closed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
