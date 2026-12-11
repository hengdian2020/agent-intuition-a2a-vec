#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""C4 五个封板对象 sha256 实算器（不手填）。

用途
----
为 `ERR-20261210-004` 提供可复算的五哈希来源。脚本只做字节读取与
sha256 计算，不读取任何证明体、不写任何文件、不调用网络。

用法
----
    python3 A2A-VEC/scripts/compute_five_hashes.py

输出（stdout，UTF-8）：
    five_hash_v1
    <sha256>  <相对路径>
    ...（共 5 行）

退出码：0=全部命中；2=有文件缺失/不可读。
"""
from __future__ import annotations

import hashlib
import os
import sys

FILES = (
    "a2a_vec/m3/metrics.py",
    "a2a_vec/m3/shadow_audit.py",
    "a2a_vec/m3/integrity.py",
    "a2a_vec/m3/M3_TASK_CARD.md",
    "a2a_vec/tests/test_m3.py",
)

FORMAT = "five_hash_v1"


def project_root() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.dirname(os.path.dirname(here))


def sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    root = project_root()
    lines = [FORMAT]
    missing = []
    for relative in FILES:
        absolute = os.path.join(root, relative)
        if not os.path.isfile(absolute):
            missing.append(relative)
            continue
        lines.append("%s  %s" % (sha256_file(absolute), relative))
    if missing:
        for relative in missing:
            sys.stderr.write("MISSING %s\n" % relative)
        return 2
    sys.stdout.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
