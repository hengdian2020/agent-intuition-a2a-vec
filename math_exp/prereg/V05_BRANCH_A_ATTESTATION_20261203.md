# v0.5 行级指认：分支 A + 门禁不引用 `--check-all`

- 日期：2026-12-03
- 指认对象：`isolation_gate.py`（sha256 `077c1e68c3dd4b81b45cf5e785812a97bfceef2da000930e8776ea8d45b7bb49`）
- 生成器：`allowlist_hash.py`（sha256 `cceae286f6a74808705f43b56b8e91005c8cc153124b6b5d10b375b3aac4f892`）
- 结论：**分支 A**。断言 1/3 的隔离判据是 `tree_manifest` 前后快照 + `diff_manifest`；白名单哈希只作快照/排除边界留证，不参与跨时点判据。因此 v2 RETRACTED 不使历史隔离断言失效；B6 仍成立，现有整改足够，无需以 v3 重跑受影响断言。

## 1. 断言 3（用户记忆 + skills 冻结）——分支 A 的核心证据

`isolation_gate.py:46-62` 定义 `tree_manifest`，只收普通文件，逐文件 sha：

```text
    46	def tree_manifest(root: Path, ignore_names: Sequence[str] = ()) -> Dict[str, str]:
    47	    """返回相对路径 -> sha256；只收普通文件，不收目录/符号链接/Named pipe。"""
...
    55	    for p in sorted(root.rglob("*")):
    56	        if p.is_symlink() or not p.is_file():
    57	            continue
    58	        rel = p.relative_to(root).as_posix()
    59	        if p.name in ignored:
    60	            continue
    61	        out[rel] = sha256_file(p)
    62	    return out
```

`isolation_gate.py:65-71` 定义前后快照的差异比较：

```text
    65	def diff_manifest(before: Mapping[str, str], after: Mapping[str, str]) -> Dict[str, List[str]]:
    66	    b, a = set(before), set(after)
    67	    return {
    68	        "added": sorted(a - b),
    69	        "removed": sorted(b - a),
    70	        "changed": sorted(k for k in b & a if before[k] != after[k]),
    71	    }
```

`isolation_gate.py:94-98` 断言 3 直接调用 `diff_manifest`：

```text
    94	def assert_frozen_unchanged(before: Mapping[str, str], after: Mapping[str, str]) -> None:
    95	    """断言 3：用户记忆 + skills 冻结清单开跑前后逐文件 sha 一致。"""
    96	    d = diff_manifest(before, after)
    97	    if any(d.values()):
    98	        raise IsolationError(f"frozen inputs changed: {d}")
```

`isolation_gate.py:323` 的检查入口把 `cfg["frozen_before"]` 与 `cfg["frozen_after"]` 交给断言 3；这两份输入是 `tree_manifest` 的产物，而不是 allowlist 的 `dir_sha256` 跨时点比较：

```text
   323	        ("frozen_unchanged", lambda: assert_frozen_unchanged(cfg["frozen_before"], cfg["frozen_after"])),
```

**分支判定：A。** 断言 3 的判据链为 `tree_manifest(before)` / `tree_manifest(after)` → `diff_manifest` → `IsolationError`；不存在“读取 v2 allowlist 的 dir_sha256，再与运行期值比较”的代码路径。

## 2. 断言 1（会话存储）——同一比较机制

`isolation_gate.py:74-78` 定义断言 1，同样使用 `diff_manifest`：

```text
    74	def assert_session_store_unchanged(before: Mapping[str, str], after: Mapping[str, str]) -> None:
    75	    """断言 1：会话存储运行期无新增、删除、修改。"""
    76	    d = diff_manifest(before, after)
    77	    if any(d.values()):
    78	        raise IsolationError(f"session store changed: {d}")
```

`isolation_gate.py:321` 的调用入口：

```text
   321	        ("session_store_unchanged", lambda: assert_session_store_unchanged(cfg["session_store_before"], cfg["session_store_after"])),
```

这两条断言均未读取 allowlist 的 `dir_sha256`，符合“白名单哈希仅快照留证，隔离判据是 tree_manifest 前后对比”。

## 3. 断言 4（载荷差集）——使用显式传入的 baseline/control/treatment

`isolation_gate.py:107-180` 的 `assert_payload_diff` 使用：

- `public_paths` 做差集排除；
- `control_hashes` / `treatment_hashes` 比较共有文件；
- `baseline_hashes` 与 `public_invariant` 做三方一致断言；
- `require_hashes=True` 强制要求 sha，不允许退回路径列表。

关键边界在 `isolation_gate.py:126-180`；该函数没有任何 `allowlist_hash`、`--check-all`、`PUBLIC_PATH_ALLOWLIST` 字符串或文件读取。白名单内容由调用方以 `public_paths` / `public_invariant` 显式传入，属于配置边界，不是“allowlist 快照与运行期值”的隐式跨时点比较。

## 4. 第 3 项③：无门禁/阈值代码引用 `--check-all` 的 ok:false

### 4.1 `isolation_gate.py` 内零引用

```text
$ grep -nE 'check-all|check_all|allowlist|subprocess|importlib' isolation_gate.py
（无输出）
```

`isolation_gate.py:24-31` 的导入仅 `argparse/hashlib/json/os/sys/tempfile/pathlib/typing`，无 `subprocess`、无 `importlib`、无对生成器的调用：

```text
    24	import argparse
    25	import hashlib
    26	import json
    27	import os
    28	import sys
    29	import tempfile
    30	from pathlib import Path
    31	from typing import Dict, Iterable, List, Mapping, Sequence, Set
```

### 4.2 全仓唯一引用在生成器 CLI 与文档

```text
$ grep -RInE -- '--check-all|check_all' math_exp --include='*.py' --include='*.md' --include='*.json'
math_exp/prereg/allowlist_hash.py:142:    ap.add_argument("--check-all", action="store_true", ...)
math_exp/prereg/allowlist_hash.py:153:    if ns.check or ns.check_all:
math_exp/prereg/allowlist_hash.py:161:            if not ns.check_all and not x.get("invariant_required", True):
math_exp/prereg/allowlist_hash.py:167:        print(json.dumps({"ok": not bad, "mode": "all" if ns.check_all else "invariant", ...}))
math_exp/prereg/PREREG_MAIN_20261203_SEAL_CANDIDATE_v0.4.md:270: ... --check-all ... 不作为封板门
math_exp/prereg/PREREG_MAIN_20261203_SEAL_CANDIDATE_v0.4.md:349: ... --check-all ... 为预期
```

（v0.5 新增的文档引用同样只是说明，不是门禁代码；代码引用仍只在 `allowlist_hash.py` 自身的 argparse/输出分支。）

`allowlist_hash.py:153-167` 是唯一的 `check_all` 逻辑：它只在生成器进程内决定是否跳过 `invariant_required=false` 的路径，并打印 `ok`；没有导入方，也没有被 `isolation_gate.py` 读取：

```text
   153	    if ns.check or ns.check_all:
...
   161	            if not ns.check_all and not x.get("invariant_required", True):
   162	                skipped.append({"path": x["path"], "reason": "invariant_required=false"})
...
   167	        print(json.dumps({"ok": not bad, "mode": "all" if ns.check_all else "invariant", ...}))
```

### 4.3 结论

**没有任何门禁/阈值代码引用 `--check-all` 的 `ok:false` 作判据。** 门禁只允许引用 `--check`（invariant 模式）；`--check-all` 的 `ok:false` 是生成器对 mutable 路径的诊断输出，不是门禁输入。

## 5. SELFTEST 中的实际接线（防止“函数存在但没被这样调用”）

`isolation_gate.py:250-255` 的断言 1 正负例均先调用 `tree_manifest(store)`：

```text
   250	        before = tree_manifest(store)
   251	        after_same = tree_manifest(store)
   252	        case("session_store_unchanged_positive", lambda: assert_session_store_unchanged(before, after_same))
   253	        (store / "new").write_text("new", encoding="utf-8")
   254	        after_new = tree_manifest(store)
   255	        case("session_store_new_file_negative", lambda: assert_session_store_unchanged(before, after_new), expect_error=True)
```

`isolation_gate.py:268-273` 的断言 3 正负例同样先调用 `tree_manifest(frozen)`：

```text
   268	        f1 = tree_manifest(frozen)
   269	        f2 = tree_manifest(frozen)
   270	        case("frozen_unchanged_positive", lambda: assert_frozen_unchanged(f1, f2))
   271	        (frozen / "m").write_text("changed", encoding="utf-8")
   272	        f3 = tree_manifest(frozen)
   273	        case("frozen_changed_negative", lambda: assert_frozen_unchanged(f1, f3), expect_error=True)
```

这两段把“快照生成 → diff_manifest → 断言”的链路完整固定下来；没有 allowlist 哈希参与。

## 6. 复算命令

```bash
cd math_exp/prereg
python3 isolation_gate.py selftest --out /tmp/iso.json   # 18/18
python3 allowlist_hash.py --input PUBLIC_PATH_ALLOWLIST_20261203.json --check
# 期望 ok=true, mode=invariant, mismatches=[]
```

**指认人：SCNet ｜ 结论：BRANCH_A ｜ 需要 Qoder 核 sha 后转档，不由 SCNet 自行转 SEALED。**
