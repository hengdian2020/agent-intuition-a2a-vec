#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""EPG 跑批脚本修正集（429 定向判定 ＋ C 臂 condition 标签），跑批收口后应用。

背景
----
`/tmp/epg_dev_4arm_v4.py`（及归档版 `EPG_LINK_SELFTEST_20261204/epg_dev_4arm_v4.py`）
在本轮跑批中暴露两处可观测性缺陷。**二者均不影响记账正确性**（记账依据 `rc`
与 `validator` 事件，与这两处无关），但会让人工扫日志产生误读。

缺陷 1｜429 判定用裸子串匹配 ⇒ 误报
------------------------------------
    is429 = "429" in out

对**整段输出**做子串匹配，会把任何含 "429" 字样的正常输出误判为限流。

实测误报面（审计方逐条验证）：

| 正常输出 | 旧判定 | 说明 |
|:--|:--:|:--|
| `steps=4 tokens=10429` | 误判 429 | 2026-12-04 21:47 本轮实测命中（K6/DEV-01/B，rc=0 实为成功） |
| `tokens=4290` | 误判 429 | 同类 |
| `task_id=T-429abc` | 误判 429 | 同类 |
| `stdout_bytes=14290` | 误判 429 | 同类 |
| `tokens=32915` | 正确 | 不含 "429" |

**何工 2026-12-04 21:55 实证**：误报无害 —— K6/DEV-01/B 的时间戳间隔为 315s
（≈300s 格间冷却）而非 600s，**未误触发退避**；记账 rc=0、steps/tokens 完整。
根因是脚本中 `if rc == 0: n_ok += 1; continue` 先行短路，误报分支根本不会到达。

**真实 429 样本**（本轮 K6/DEV-01/C@retrieval_off 实测，rc=3）：
    API 失败：第 2 轮失败：http=429 {"error":{"message":"Request Rate Reaches
    Maximum Limit (request_id: 57534642758c

⇒ 修正为**定向匹配**限流特征（`http=429` / `HTTP 429` / `Request Rate Reaches
Maximum Limit`），并保留 `suspect429` 兜底：rc≠0 且输出含裸 "429" ⇒ 仅在日志
标注、**不触发退避**（既不误报为限流，也不静默丢失限流线索）。

**本轮完整对照证据（真假 429 各一例，同轮内）**：

| 格 | 情形 | 实际行为 |
|:--|:--|:--|
| K6/DEV-01/B | 输出含 `tokens=10429`（**假 429**） | **未退避**（间隔 315s ≈ 300s 冷却）；记账 rc=0/steps=4/tokens=10429 完整 |
| K6/DEV-01/C@retrieval_off | 真实限流 `http=429`（rc=3） | **正确触发 600s 退避**，连续 2 次退避后**成功**（rc=0，19s，11,151 tokens） |

⇒ 误报无害的机制：`if rc == 0: n_ok += 1; continue` 先行短路 ⇒ 假 429 落在成功
分支，**根本不会到达**退避分支；真 429 落在 `rc != 0` 分支 ⇒ 正常进入退避。
⇒ 同时验证签批条款「429 最多重试 3 次」在真实限流下工作正常，且限流格最终
仍能成功记账（不丢格）。

缺陷 2｜日志未区分两个 C 臂
---------------------------
每道题打印两条 `.../C`（实际分别对应 `C@retrieval_on` 与 `C@retrieval_off`），
**底层 task_id 与台账能区分，但人工扫日志容易看重**。虽 `label` 变量对
`retrieval_off` 已拼成 `C@retrieval_off`，但 `print` 的 `%s` 位用了 `arm`
（见 skip 行）而非 `label`，且 run 行的 `C@retrieval_off` 形式与 `C` 混排。

⇒ 统一改为**短标签** `C:on` / `C:off`（以及 `A:on` / `B:on`），一眼可辨。

用法
----
    python3 math_exp/fix_epg_429_detect.py --check     # 只校验不修改
    python3 math_exp/fix_epg_429_detect.py --apply      # 应用到 /tmp 脚本
    python3 math_exp/fix_epg_429_detect.py --apply --archived   # 应用到归档件

不变式（改动边界）
------------------
**只改三处**，不触碰任何已签批行为：
1. `is429` 判定逻辑（1 行 → 定向匹配 + suspect 兜底）；
2. `[skip]` 打印行：`%s` 位由 `arm` 改为短标签；
3. `[run]` 打印行：`label` 改为短标签。

**不改**：重试次数（429 ≤3 / 网络 ≤2）、冷却时长（300s / 600s）、记账路径、
`--pool dev` / `--class` / `--inject-mode` / `--retrieval` 等实参、臂枚举、
`done_keys()` 断点续跑逻辑、收尾核对逻辑。

原文备份：`/tmp/epg_dev_4arm_v4.py.bak_20261204`。
"""
from __future__ import annotations

import argparse
import re
import sys

TARGETS = {
    "tmp": "/tmp/epg_dev_4arm_v4.py",
    "archived": "/Users/apple/Desktop/Agent直觉培养/EPG_LINK_SELFTEST_20261204/epg_dev_4arm_v4.py",
}

# ── 待修行 1：429 判定 ────────────────────────────────────────────────
OLD_IS429 = '                    is429 = "429" in out'
NEW_IS429 = '''                    # [FIX-429-DETECT-20261204] 定向匹配限流特征，避免裸 "429"
                    # 子串误伤（实测误报例：tokens=10429 / task_id=T-429abc /
                    # stdout_bytes=14290 会被原判定误认为限流；何工 2026-12-04
                    # 21:55 实证该误报无害：rc=0 分支先行短路，未误触发退避、
                    # 记账 rc/steps/tokens 完整）。
                    # 真实 429 形态（本轮 K6/DEV-01/C@retrieval_off 实测，rc=3）：
                    #   API 失败：第 2 轮失败：http=429 {"error":{"message":
                    #   "Request Rate Reaches Maximum Limit (request_id: ...
                    is429 = bool(re.search(r"http[ =]?429", out, re.I)) or \\
                        ("Request Rate Reaches Maximum Limit" in out)
                    # rc!=0 且输出含裸 "429" ⇒ 可疑但未确证：不触发退避，仅标注，
                    # 避免静默丢失限流线索。
                    suspect429 = (not is429) and (rc != 0) and ("429" in out)
                    if suspect429:
                        print("    [warn] 输出含裸 '429' 但无 http=429 特征（rc=%d）"
                              "，按非限流处理" % rc, flush=True)'''

# ── 待修行 2：短标签（区分 C:on / C:off）──────────────────────────────
OLD_LABEL = '                label = arm if cond == "retrieval_on" else "%s@%s" % (arm, cond)'
NEW_LABEL = '''                # [FIX-ARM-LABEL-20261204] 短标签：显式带 condition，
                # 避免两个 C 臂在日志中显示为同一条 ".../C"（何工 2026-12-04
                # 21:55 指出人工扫日志容易看重）。台账 task_id 仍按原
                # ARM_MAP 传参，不变。
                short_cond = "on" if cond == "retrieval_on" else "off"
                label = "%s:%s" % (arm, short_cond)
                arg_label = arm if cond == "retrieval_on" else "%s@%s" % (arm, cond)'''

OLD_SKIP = '                    print("  [skip] %s/%s/%s 已记账" % (rd, case, arm), flush=True)'
NEW_SKIP = '                    print("  [skip] %s/%s/%s:%s 已记账" % (rd, case, arm, "on" if cond == "retrieval_on" else "off"), flush=True)'

OLD_ARM_ARG = '                       "--round", rd, "--case", case, "--arm", label,'
NEW_ARM_ARG = '                       "--round", rd, "--case", case, "--arm", arg_label,'

# ── 自检用例 ──────────────────────────────────────────────────────────
SELF_TEST_429 = [
    # (输出片段, 是否应判 429, 来源)
    ('[outer_runner] steps=4 tokens=10429 model=\'SCNet-Max\'', False, "实测误报例 K6/DEV-01/B"),
    ("[outer_runner] steps=4 tokens=4290", False, "构造误报"),
    ("task_id=T-429abc", False, "构造误报"),
    ("stdout_bytes=14290", False, "构造误报"),
    ("[outer_runner] steps=5 tokens=32915", False, "正常输出"),
    ("steps=5 tokens=13105 model='SCNet-Max'", False, "实测正常输出 K6/DEV-01/C"),
    ('API 失败：第 2 轮失败：http=429 {"error":{"message":"Request Rate Reaches Maximum Limit (request_id: 57534642758c', True, "实测真429 K6/DEV-01/C@retrieval_off"),
    ("HTTP 429 Too Many Requests", True, "构造真429"),
    ("Request Rate Reaches Maximum Limit", True, "构造真429"),
]


def is_429(text: str) -> bool:
    """与写入脚本的判定逻辑保持一致（自检用）。"""
    return bool(re.search(r"http[ =]?429", text, re.I)) or \
        ("Request Rate Reaches Maximum Limit" in text)


def self_test_429() -> bool:
    print("=== 429 判定自检（含本轮真实样本）===")
    ok = True
    for text, expect, src in SELF_TEST_429:
        got = is_429(text)
        good = (got == expect)
        ok = ok and good
        tag = "应判 429" if expect else "不应判 429"
        print(f"  {'✅' if good else '❌'} {tag:<12} [{src}] {text[:44]}")
    return ok


def self_test_label() -> bool:
    print("\n=== C 臂标签自检（区分 C:on / C:off）===")
    ok = True
    cases = [("A", "retrieval_on", "A:on"), ("B", "retrieval_on", "B:on"),
             ("C", "retrieval_on", "C:on"), ("C", "retrieval_off", "C:off")]
    seen = set()
    for arm, cond, expect in cases:
        short = "on" if cond == "retrieval_on" else "off"
        got = "%s:%s" % (arm, short)
        good = (got == expect)
        ok = ok and good
        print(f"  {'✅' if good else '❌'} {arm:<2} {cond:<15} → {got}")
        seen.add(got)
    # 关键断言：两个 C 臂的标签必须不同
    distinct = ("C:on" in seen) and ("C:off" in seen)
    ok = ok and distinct
    print(f"  {'✅' if distinct else '❌'} 两个 C 臂标签互不相同 ⇒ 日志可区分")
    return ok


def check_patch(path: str) -> bool:
    with open(path, encoding="utf-8") as f:
        src = f.read()
    ok = True
    for name, old, marker in [
        ("429 判定", OLD_IS429, "FIX-429-DETECT-20261204"),
        ("短标签", OLD_LABEL, "FIX-ARM-LABEL-20261204"),
        ("skip 行", OLD_SKIP, "FIX-ARM-LABEL-20261204"),
        ("arm 实参", OLD_ARM_ARG, "FIX-ARM-LABEL-20261204"),
    ]:
        if marker in src and old not in src:
            print(f"  ✅ {name}：已修复")
        elif old in src:
            print(f"  ❌ {name}：仍是原始写法")
            ok = False
        else:
            print(f"  ❌ {name}：未找到修复标记 {marker}")
            ok = False
    if "import re" in src:
        print("  ✅ re 已导入")
    else:
        print("  ❌ 缺少 import re")
        ok = False
    return ok


def apply_patch(path: str) -> bool:
    if not os.path.exists(path):
        print(f"  ⚠ 文件不存在，跳过：{path}")
        return False
    with open(path, encoding="utf-8") as f:
        src = f.read()
    if "FIX-429-DETECT-20261204" in src:
        print("  ℹ 已应用过，跳过")
        return check_patch(path)
    changed = []
    for old, new in [(OLD_IS429, NEW_IS429), (OLD_LABEL, NEW_LABEL),
                     (OLD_SKIP, NEW_SKIP), (OLD_ARM_ARG, NEW_ARM_ARG)]:
        if old in src:
            src = src.replace(old, new, 1)
            changed.append(True)
        else:
            changed.append(False)
    if "import re" not in src:
        if "import os\n" in src:
            src = src.replace("import os\n", "import os\nimport re\n", 1)
        else:
            print("  ⚠ 未找到 import os 锚点，需手工加 import re")
    with open(path, "w", encoding="utf-8") as f:
        f.write(src)
    n = sum(1 for c in changed if c)
    print(f"  ✅ 已应用 {n}/4 处改动 → {path}")
    return check_patch(path)


import os  # noqa: E402  （放在此处以保持文件顶部说明整洁）


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="应用补丁")
    ap.add_argument("--check", action="store_true", help="只校验不修改")
    ap.add_argument("--archived", action="store_true", help="目标为归档件")
    args = ap.parse_args()

    print("=== 429 判定自检 ===")
    if not self_test_429():
        print("\n❌ 自检未通过，拒绝应用")
        return 1
    if not self_test_label():
        print("\n❌ 自检未通过，拒绝应用")
        return 1

    target = TARGETS["archived"] if args.archived else TARGETS["tmp"]

    if args.check:
        print(f"\n=== 现状检查：{target} ===")
        return 0 if check_patch(target) else 1

    if not args.apply:
        print("\n（未指定 --apply，不做任何修改）")
        return 0

    print(f"\n=== 应用补丁 → {target} ===")
    return 0 if apply_patch(target) else 1


if __name__ == "__main__":
    raise SystemExit(main())
