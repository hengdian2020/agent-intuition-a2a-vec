#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""路径混淆持续检测（配合 PATHS.md 使用）。

检测三件事：
  ① `a2a_vec/`（源码包）与 `A2A-VEC/`（文档仓）是否仍并存；
  ② 是否出现「裸快照路径」引用（A2A-VEC/snapshot/...，缺版本目录）；
  ③ 主目录 `a2a_vec/` 与 v5 快照是否仍零差异（防 P0-1 漂移复发）。

退出码：0 = 通过；1 = 发现漂移。
用法：在项目根执行  python3 check_path_confusion.py
"""
import os
import re
import sys
import filecmp

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "a2a_vec")
DOC = os.path.join(ROOT, "A2A-VEC")
SNAP = os.path.join(DOC, "m4_audit_snapshot_20261204_v5", "snapshot", "a2a_vec")

# 忽略项：构建缓存、二进制、日志、锁文件
IGNORE_SUFFIX = (".pyc", ".log", ".lock", ".DS_Store")
IGNORE_DIRS = {"__pycache__", ".git"}


def _rel_files(base):
    """返回 base 下所有相对路径（过滤忽略项）。"""
    out = []
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if d not in IGNORE_DIRS]
        for fn in filenames:
            if fn.endswith(IGNORE_SUFFIX):
                continue
            out.append(os.path.relpath(os.path.join(dirpath, fn), base))
    return sorted(out)


def check_both_exist():
    ok = True
    if not os.path.isdir(SRC):
        print("  ❌ 源码包 a2a_vec/ 不存在")
        ok = False
    if not os.path.isdir(DOC):
        print("  ❌ 文档仓 A2A-VEC/ 不存在")
        ok = False
    if ok:
        print("  ✔ 两个目录均存在（源码包 + 文档仓）")
    return ok


def check_bare_snapshot_refs():
    """扫描文本引用，找 'A2A-VEC/snapshot/' 这类缺版本目录的裸路径。"""
    bad = []
    pat = re.compile(r"A2A-VEC/snapshot/")
    # 本检测脚本自身与 PATHS.md 含「示例形态」的裸路径字面量 ⇒ 排除，避免自指误报。
    self_name = os.path.basename(__file__)
    skip_files = {self_name, "PATHS.md"}
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames
                       if d not in IGNORE_DIRS and d not in ("archive", "math_exp")]
        for fn in filenames:
            if not fn.endswith((".md", ".py", ".sh", ".txt")):
                continue
            if fn in skip_files:
                continue
            p = os.path.join(dirpath, fn)
            try:
                with open(p, encoding="utf-8", errors="ignore") as fh:
                    for i, line in enumerate(fh, 1):
                        if pat.search(line):
                            bad.append("%s:%d" % (os.path.relpath(p, ROOT), i))
            except OSError:
                continue
    if bad:
        print("  ❌ 发现裸快照路径引用（缺版本目录）%d 处：" % len(bad))
        for b in bad[:10]:
            print("       ", b)
        return False
    print("  ✔ 无裸快照路径引用")
    return True


def check_src_matches_snapshot():
    """主目录 vs v5 快照：应零差异（除日志/锁文件）。"""
    if not os.path.isdir(SNAP):
        print("  ⚠ v5 快照目录不存在，跳过比对")
        return True
    src_files = set(_rel_files(SRC))
    snap_files = set(_rel_files(SNAP))
    only_src = sorted(src_files - snap_files)
    only_snap = sorted(snap_files - src_files)
    diff = []
    for rel in sorted(src_files & snap_files):
        a, b = os.path.join(SRC, rel), os.path.join(SNAP, rel)
        if not filecmp.cmp(a, b, shallow=False):
            diff.append(rel)
    ok = not (only_src or only_snap or diff)
    if ok:
        print("  ✔ 主目录与 v5 快照零差异（%d 文件）" % len(src_files))
        return True
    if only_src:
        print("  ⚠ 仅主目录有（%d）：%s" % (len(only_src), ", ".join(only_src[:6])))
    if only_snap:
        print("  ❌ 仅快照有、主目录缺（%d）：%s"
              % (len(only_snap), ", ".join(only_snap[:6])))
    if diff:
        print("  ❌ 内容不一致（%d）：%s" % (len(diff), ", ".join(diff[:6])))
    return ok


def main():
    print("=== 路径混淆检测（P2-8 / P0-1 复发防护）===")
    print("项目根：%s\n" % ROOT)
    print("[1] 双目录并存")
    r1 = check_both_exist()
    print("\n[2] 裸快照路径引用")
    r2 = check_bare_snapshot_refs()
    print("\n[3] 主目录 vs v5 快照零差异")
    r3 = check_src_matches_snapshot()
    allok = r1 and r2 and r3
    print("\n=== 结论：%s ===" % ("通过" if allok else "发现漂移"))
    return 0 if allok else 1


if __name__ == "__main__":
    sys.exit(main())
