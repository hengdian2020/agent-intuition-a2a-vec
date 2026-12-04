#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""EPG 跑批脚本的 429 判定修正（待跑批结束后应用）。

问题
----
`/tmp/epg_dev_4arm_v4.py` 用**整段输出的子串匹配**判定 429：

    is429 = "429" in out

这会把任何恰好含 "429" 字样的**正常输出**误判为限流。2026-12-04 21:47
本轮实测已命中一例：某格输出 `[outer_runner] steps=4 tokens=10429
model='SCNet-Max'`，因 `10429` 含 "429" 被判为 429，而该格 `rc=0` 实为成功。

误报面（已逐条实测确认）：

| 正常输出 | 是否误判 |
|:--|:--:|
| `tokens=10429` | ✅ 误判 |
| `tokens=4290` | ✅ 误判 |
| `task_id=T-429abc` | ✅ 误判 |
| `stdout_bytes=14290` | ✅ 误判 |
| `tokens=32915` | ❌ 正确（不含 429） |

影响面（**有限**）
----------------
- **不影响记账**：记账依据是 `rc` 与 `validator` 事件，与 `is429` 无关。
- **影响可观测性**：误报会让日志显示 `429=True`，并可能诱导**误判为需要
  退避重试**（实际脚本中 `rc == 0` 时直接记成功并继续，故当前未造成重试）。
- **风险路径**：若某格 `rc != 0` 且输出恰好含 "429"（例如 `tokens=4291`、
  退出码含 429），会被错误地走 429 退避分支，浪费 600s 冷却并延迟整轮。

修正
----
改为**定向匹配**限流特征，且**排除数字误伤**：

1. 命中 `http=429` 或 `HTTP 429` → 判定为 429（上游 API 的实际返回形态，
   见《M4预算重算》§三之二 实测证据：`http=429 Request Rate Reaches Maximum Limit`）；
2. 命中 `Request Rate Reaches Maximum Limit`（限流特征串）→ 判定为 429；
3. 其余情况（含裸 "429"）→ **不**判定为 429。

同时保留一个**兜底**：若 `rc != 0` 且输出含 "429"，记为 `http_429_suspect`
（可疑但未确证），不触发退避，仅在日志标注，避免静默丢失限流线索。

用法
----
    python3 math_exp/fix_epg_429_detect.py --apply
    python3 math_exp/fix_epg_429_detect.py --check     # 只校验不修改

不变式
------
- **只改 `is429` 一行的判定逻辑与新增一个 suspect 变量**，不触碰重试次数、
  冷却时长、记账路径、池选择、臂枚举等任何已签批行为；
- 原脚本备份留在 `/tmp/epg_dev_4arm_v4.py.bak_20261204`；
- 应用后须回归：`--check` 通过 ＋ 负例用例逐条符合预期。
"""
from __future__ import annotations

import argparse
import re
import sys

TARGET = "/tmp/epg_dev_4arm_v4.py"
BACKUP = "/tmp/epg_dev_4arm_v4.py.bak_20261204"

OLD_LINE = '                    is429 = "429" in out'
NEW_BLOCK = '''                    # [FIX-429-DETECT-20261204] 定向匹配限流特征，避免裸 "429"
                    # 子串误伤（实测误报例：tokens=10429 / task_id=T-429abc /
                    # stdout_bytes=14290 会被原判定误认为限流）。
                    # 真实限流形态见《M4预算重算》§三之二：
                    #   http=429 Request Rate Reaches Maximum Limit
                    is429 = bool(re.search(r"http[ =]?429", out, re.I)) or \\
                        ("Request Rate Reaches Maximum Limit" in out)
                    # rc!=0 且输出含裸 "429" ⇒ 可疑但未确证：不触发退避，仅标注，
                    # 避免静默丢失限流线索。
                    suspect429 = (not is429) and (rc != 0) and ("429" in out)
                    if suspect429:
                        print("    [warn] 输出含裸 '429' 但非限流特征（rc=%d）"
                              "，按非 429 处理" % rc, flush=True)'''

FIXED_IMPORT = "import re\n"

# 用于 --check 的自检用例
SELF_TEST = [
    # (输出片段, 是否应判 429)
    ("[outer_runner] steps=4 tokens=10429 model='SCNet-Max'", False),
    ("[outer_runner] steps=4 tokens=4290", False),
    ("task_id=T-429abc", False),
    ("stdout_bytes=14290", False),
    ("tokens=32915", False),
    ("http=429 Request Rate Reaches Maximum Limit", True),
    ("HTTP 429 Too Many Requests", True),
    ("Request Rate Reaches Maximum Limit", True),
]


def is_429(text: str) -> bool:
    """与写入脚本的判定逻辑保持一致（自检用）。"""
    return bool(re.search(r"http[ =]?429", text, re.I)) or \
        ("Request Rate Reaches Maximum Limit" in text)


def check_patch(path: str) -> bool:
    with open(path, encoding="utf-8") as f:
        src = f.read()
    ok = True
    if OLD_LINE in src:
        print(f"  ❌ 仍是原始子串匹配（{OLD_LINE.strip()}）")
        ok = False
    elif "FIX-429-DETECT-20261204" in src:
        print("  ✅ 已含定向匹配修复")
    else:
        print("  ❌ 未找到修复标记 FIX-429-DETECT-20261204")
        ok = False
    if "import re" in src:
        print("  ✅ re 已导入")
    else:
        print("  ❌ 缺少 import re")
        ok = False
    return ok


def self_test() -> bool:
    print("\n=== 429 判定自检用例 ===")
    ok = True
    for text, expect in SELF_TEST:
        got = is_429(text)
        good = (got == expect)
        ok = ok and good
        tag = "应判 429" if expect else "不应判 429"
        print(f"  {'✅' if good else '❌'} {tag}: {text[:52]}")
    return ok


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="应用到目标脚本")
    ap.add_argument("--check", action="store_true", help="只校验不修改")
    args = ap.parse_args()

    print("=== 429 判定自检（修复后逻辑） ===")
    if not self_test():
        print("\n❌ 自检未通过，拒绝应用")
        return 1

    if args.check:
        print("\n=== 目标脚本现状 ===")
        return 0 if check_patch(TARGET) else 1

    if not args.apply:
        print("\n（未指定 --apply，不做任何修改）")
        return 0

    with open(TARGET, encoding="utf-8") as f:
        src = f.read()
    if "FIX-429-DETECT-20261204" in src:
        print("\nℹ 已应用过，跳过")
        return 0
    if OLD_LINE not in src:
        print(f"\n❌ 未找到待修行：{OLD_LINE.strip()}")
        return 1
    if "import re" not in src:
        src = src.replace("import os\n", "import os\nimport re\n", 1)
    src = src.replace(OLD_LINE, NEW_BLOCK, 1)
    with open(TARGET, "w", encoding="utf-8") as f:
        f.write(src)
    print("\n✅ 已应用")
    return 0 if check_patch(TARGET) else 1


if __name__ == "__main__":
    raise SystemExit(main())
