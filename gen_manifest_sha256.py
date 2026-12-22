#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T0-2 · 全项目 sha 基线清单生成器

用途
----
在 T0-1（项目根纳入 git）之上，提供**比 git 更细**的基线凭据：
  · git 追踪的是**内容**；本清单额外记录 **mode 位**（权限），
    `eval/RUN.lock` 必须为 444（只读）——这一条 git 不保证、sha 也不保证。
  · 本清单是**跨机器可复算**的凭据：任何一方拿到文件树都能独立重算并比对。

覆盖范围（项目计划书 T0-2 指定 + 审计方补充）
--------------------------------------------
  1. `a2a_vec/`                 —— A 线源码包（84/84 测试基线）
  2. `A2A-VEC/`                 —— 收口件与快照（HG-4/C2/Qoder 信任根链）
  3. `agent_sop/eval/`          —— EPG 生产装置（在 `~/.sclaw/workspace/`，以符号路径记录）
  4. `RE_SKELETON_20261204/`    —— 换骨架线全部证据
  5. 补充：`a2a_vec/` 与 `RE_SKELETON_20261204/` 之外的**根级交付件**（`*.md`）

清单格式
--------
`<sha256>  <mode_octal>  <size_bytes>  <相对路径>`

用法
----
  python3 gen_manifest_sha256.py                # 生成清单
  python3 gen_manifest_sha256.py --verify FILE  # 独立复算并比对（验收用）
  python3 gen_manifest_sha256.py --scope ...    # 只算指定范围
"""
import argparse
import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT_NAME = "MANIFEST_SHA256_20261204.txt"
PORTABLE_OUT_NAME = "RELEASE_MANIFEST_SHA256.txt"

# EPG 生产仓不在项目根内（在 ~/.sclaw/workspace/agent_sop），单独登记绝对路径
AGENT_SOP = os.path.abspath(os.path.expanduser(os.environ.get("AGENT_SOP", "~/.sclaw/workspace/agent_sop")))

# 排除项：构建缓存、临时产物、macOS 元数据
SKIP_DIR_NAMES = {"__pycache__", ".git", ".lake", ".DS_Store", "node_modules"}
SKIP_SUFFIX = (".pyc", ".pyo", ".so", ".DS_Store", ".stream")


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _mode_octal(path):
    """返回权限的八进制字符串（如 444 / 644 / 755）。"""
    return oct(stat.S_IMODE(os.lstat(path).st_mode))[2:].zfill(3)


def collect(root, label, skip_prefixes=()):
    """遍历 root，返回 (相对显示路径, 绝对路径) 列表。

    root 既可以是目录，也可以是**单个文件**（根级 *.md 交付件走这条路径）。
    """
    out = []
    if os.path.isfile(root):
        disp = os.path.relpath(root, ROOT) if root.startswith(ROOT + os.sep) else root
        if not any(disp.startswith(p) for p in skip_prefixes):
            out.append((disp, root))
        return out
    if not os.path.isdir(root):
        return out
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIR_NAMES)
        for fn in sorted(filenames):
            if fn.endswith(SKIP_SUFFIX) or fn == ".DS_Store":
                continue
            ap = os.path.join(dirpath, fn)
            disp = os.path.relpath(ap, ROOT) if ap.startswith(ROOT + os.sep) else ap
            if any(disp.startswith(p) for p in skip_prefixes):
                continue
            out.append((disp, ap))
    return out


def build(scopes):
    rows = []
    seen = set()
    for label, root, skips in scopes:
        for disp, ap in collect(root, label, skips):
            if disp in seen:
                continue
            seen.add(disp)
            rows.append((disp, ap))
    rows.sort(key=lambda r: r[0])
    return rows


def write_manifest(rows, out_path):
    lines = []
    for disp, ap in rows:
        lines.append("%s  %s  %d  %s"
                     % (_sha256(ap), _mode_octal(ap), os.path.getsize(ap), disp))
    header = [
        "# 全项目 sha256 基线清单（T0-2，2026-12-04）",
        "#",
        "# 格式：<sha256>  <mode_octal>  <size_bytes>  <相对路径>",
        "#",
        "# 范围：a2a_vec/ · A2A-VEC/ · ~/.sclaw/workspace/agent_sop/eval/ · "
        "RE_SKELETON_20261204/ · 根级交付件(*.md)",
        "# 排除：__pycache__ · .git · .lake · *.pyc · *.stream · .DS_Store",
        "#",
        "# 独立复算：python3 gen_manifest_sha256.py --verify %s" % os.path.basename(out_path),
        "#",
        "# ⚠ 硬约束：agent_sop/eval/RUN.lock 的 mode 必须是 444（只读）。",
        "#",
        "# 文件总数：%d" % len(rows),
        "",
    ]
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(header + lines) + "\n")
    return len(rows)


def _target(name):
    old = Path("/Users/apple/.sclaw/workspace/agent_sop")
    base, external = Path(ROOT).resolve(), Path(AGENT_SOP).resolve()
    p = Path(name)
    if p.is_relative_to(old):
        p = external / p.relative_to(old)
    if not p.is_absolute():
        p = base / p
    if ".." in p.parts or p.is_symlink() or p.resolve() != p or not (
            p.is_relative_to(base) or p.is_relative_to(external)):
        raise ValueError("路径越界或链接")
    return p


def verify(manifest_path):
    """Fail on every malformed/duplicate row, missing file, or metadata difference."""
    seen, errors, expected = set(), [], None
    for n, line in enumerate(Path(manifest_path).read_text(encoding="utf-8").splitlines(), 1):
        try:
            if line.startswith("# 文件总数："):
                if expected is not None:
                    raise ValueError("重复总数")
                expected = int(line.split("：", 1)[1])
            if not line or line.startswith("#"):
                continue
            digest, mode, size, name = line.split("  ", 3)
            if not re.fullmatch("[0-9a-f]{64}", digest) or not re.fullmatch("[0-7]{3,4}", mode) or not size.isdecimal():
                raise ValueError("字段格式错误")
            p = _target(name)
            if p in seen:
                raise ValueError("重复条目")
            seen.add(p)
            if not p.is_file():
                raise ValueError("缺少文件")
            before = p.stat()
            if p.name == "RUN.lock" and p.parent.name == "eval" and mode != "444":
                raise ValueError("RUN.lock 要求 444")
            if _mode_octal(p) != mode or before.st_size != int(size) or _sha256(p) != digest:
                raise ValueError("权限、大小或哈希不符")
            after = p.stat()
            if not os.path.samestat(before, after) or before.st_ctime_ns != after.st_ctime_ns:
                raise ValueError("读取中发生变化")
        except (ValueError, OSError, RuntimeError) as exc:
            errors.append("第 %d 行 %s  %s" % (n, exc, line[70:]))
    if not seen or (expected is not None and expected != len(seen)):
        errors.append("清单为空或声明数量不符")
    print("清单条目：%d，异常：%d" % (len(seen), len(errors)))
    for message in errors[:12]:
        print(message)
    print("\n=== 复算结论：%s ===" % ("100% 一致" if not errors else "存在差异"))
    return int(bool(errors))


def write_portable_manifest(out_path):
    """生成跨主机可移植清单：仅包含 git 跟踪的相对路径（不含绝对路径、未跟踪 work/ 与易漂移的 444 mode）。"""
    out_rel = os.path.relpath(os.path.abspath(out_path), ROOT).replace(os.sep, "/")
    skip_rel = {OUT_NAME, PORTABLE_OUT_NAME, out_rel}
    raw = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    rel_paths = sorted(
        p for p in raw.decode("utf-8").split("\0")
        if p and p not in skip_rel
    )
    lines = []
    for rel in rel_paths:
        ap = os.path.join(ROOT, rel)
        if not os.path.isfile(ap) or os.path.islink(ap):
            continue
        lines.append("%s  %d  %s" % (_sha256(ap), os.path.getsize(ap), rel))
    header = [
        "# 可移植发布基线清单（仅 git 跟踪相对路径，跨主机 100% 可复算）",
        "#",
        "# 格式：<sha256>  <size_bytes>  <相对路径>",
        "# 独立复算：python3 -B gen_manifest_sha256.py --verify-portable %s" % os.path.basename(out_path),
        "#",
        "# 文件总数：%d" % len(lines),
        "",
    ]
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(header + lines) + "\n")
    return len(lines)


def verify_portable(manifest_path):
    """Fail-closed 验证可移植清单：仅允许仓库内相对路径，校验精确文件数、大小与 SHA-256。"""
    base = Path(ROOT).resolve()
    seen, errors, expected = set(), [], None
    for n, line in enumerate(Path(manifest_path).read_text(encoding="utf-8").splitlines(), 1):
        try:
            if line.startswith("# 文件总数："):
                if expected is not None:
                    raise ValueError("重复总数")
                expected = int(line.split("：", 1)[1])
            if not line or line.startswith("#"):
                continue
            digest, size, name = line.split("  ", 2)
            if not re.fullmatch("[0-9a-f]{64}", digest) or not size.isdecimal():
                raise ValueError("字段格式错误")
            rel = Path(name)
            if rel.is_absolute() or ".." in rel.parts:
                raise ValueError("禁止绝对路径或路径穿越")
            p = base / rel
            if p.is_symlink() or p.resolve() != p or not p.is_relative_to(base):
                raise ValueError("路径越界或符号链接")
            if p in seen:
                raise ValueError("重复条目")
            seen.add(p)
            if not p.is_file():
                raise ValueError("缺少文件")
            before = p.stat()
            if before.st_size != int(size) or _sha256(p) != digest:
                raise ValueError("大小或哈希不符")
            after = p.stat()
            if not os.path.samestat(before, after) or before.st_ctime_ns != after.st_ctime_ns:
                raise ValueError("读取中发生变化")
        except (ValueError, OSError, RuntimeError) as exc:
            errors.append("第 %d 行 %s  %s" % (n, exc, line[66:]))
    if not seen or expected is None or expected != len(seen):
        errors.append("清单为空或声明数量不符（expected=%r actual=%d）" % (expected, len(seen)))
    print("可移植清单条目：%d，异常：%d" % (len(seen), len(errors)))
    for message in errors[:12]:
        print(message)
    print("\n=== 可移植复算结论：%s ===" % ("100% 一致" if not errors else "存在差异"))
    return int(bool(errors))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", metavar="FILE", help="复算并比对指定清单（本机全量口径）")
    ap.add_argument("--portable", action="store_true", help="生成仅含 git 跟踪相对路径的可移植发布清单")
    ap.add_argument("--verify-portable", metavar="FILE", help="复算并比对可移植发布清单（跨主机/CI 验收）")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    if args.verify:
        return verify(args.verify)
    if args.verify_portable:
        return verify_portable(args.verify_portable)
    if args.portable:
        out_p = args.out or os.path.join(ROOT, PORTABLE_OUT_NAME)
        n = write_portable_manifest(out_p)
        print("已生成可移植清单：%s（%d 条）" % (out_p, n))
        print("大小：%.1f KB" % (os.path.getsize(out_p) / 1024.0))
        return 0

    out_path = args.out or os.path.join(ROOT, OUT_NAME)

    scopes = [
        ("a2a_vec", os.path.join(ROOT, "a2a_vec"), ()),
        ("A2A-VEC", os.path.join(ROOT, "A2A-VEC"), ()),
        ("agent_sop/eval", os.path.join(AGENT_SOP, "eval"), ()),
        ("RE_SKELETON", os.path.join(ROOT, "RE_SKELETON_20261204"), ()),
    ]
    # 根级交付件（*.md）—— T0-2 指定范围之外，审计方补充：它们同样是交付件
    for fn in sorted(os.listdir(ROOT)):
        if fn.endswith(".md") and os.path.isfile(os.path.join(ROOT, fn)):
            scopes.append(("root-md", os.path.join(ROOT, fn), ()))

    # [EPG-TOOLS-20261215] 跑批控制面纳入基线
    # 依据：何工 2026-12-14 15:20「批准增设 epg-tools scope，放在第二批收口并
    # 完成 40 格验收后再实施」；T3-7 40 格收口验收 2026-12-14 已通过，现实施。
    # 范围约束（照批准）：仅跑批控制/巡检/合并/E1 直算核心脚本（约 10 个），
    # **逐文件白名单**（不整目录扫 math_exp/ —— 其下 lean/mathlib4 体积 7.5G）；
    # **严禁纳入 EPG_RUN_LOGS/**（运行产物，已 .gitignore 整体忽略）。
    _epg_tools = (
        "EPG_LINK_SELFTEST_20261204/epg_dev_4arm_v4.py",
        "math_exp/epg_runner_guard.py",
        "math_exp/epg_watchdog.py",
        "math_exp/epg_watchdog_scheduler.py",
        "math_exp/fix_epg_429_detect.py",
        "math_exp/e1_flip_rate.py",
        "math_exp/e1_split_from_ledgers.py",
        "math_exp/t37_merge_40.py",
    )
    for rel in _epg_tools:
        scopes.append(("epg-tools", os.path.join(ROOT, rel), ()))

    rows = build(scopes)
    n = write_manifest(rows, out_path)
    print("已生成：%s（%d 条）" % (out_path, n))
    print("大小：%.1f KB" % (os.path.getsize(out_path) / 1024.0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
