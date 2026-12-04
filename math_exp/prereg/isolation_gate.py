#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""math_exp 主试验隔离门禁（纯标准库，可执行断言）。

不调用任何模型；只检查文件、cwd、transcript、CLI 参数。
用法：
  python3 isolation_gate.py selftest [--out JSON]
  python3 isolation_gate.py check --config CONFIG.json [--out JSON]

check 的 config 形如：
{
  "session_store_before": {...}, "session_store_after": {...},
  "fresh_cwd": "/tmp/...",
  "frozen_before": {...}, "frozen_after": {...},
  "control_files": ["..."], "treatment_files": ["..."],
  "declared_payload": ["..."],
  "transcripts": {"P09": "...", "P10": "..."},
  "forbidden_by_problem": {"P09": ["P10", "..."], ...},
  "tools_control": ["Read", "Write"], "tools_treatment": ["Read", "Write"]
}
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Sequence, Set


class IsolationError(AssertionError):
    """隔离断言失败。"""


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def tree_manifest(root: Path, ignore_names: Sequence[str] = ()) -> Dict[str, str]:
    """返回相对路径 -> sha256；只收普通文件，不收目录/符号链接/Named pipe。"""
    root = Path(root)
    if not root.exists():
        raise IsolationError(f"root does not exist: {root}")
    if not root.is_dir():
        raise IsolationError(f"root is not a directory: {root}")
    ignored = set(ignore_names)
    out: Dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if p.is_symlink() or not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if p.name in ignored:
            continue
        out[rel] = sha256_file(p)
    return out


def diff_manifest(before: Mapping[str, str], after: Mapping[str, str]) -> Dict[str, List[str]]:
    b, a = set(before), set(after)
    return {
        "added": sorted(a - b),
        "removed": sorted(b - a),
        "changed": sorted(k for k in b & a if before[k] != after[k]),
    }


def assert_session_store_unchanged(before: Mapping[str, str], after: Mapping[str, str]) -> None:
    """断言 1：会话存储运行期无新增、删除、修改。"""
    d = diff_manifest(before, after)
    if any(d.values()):
        raise IsolationError(f"session store changed: {d}")


def assert_fresh_cwd(cwd: str, forbidden_names: Sequence[str] = ("AGENTS.md", "CLAUDE.md", ".git", ".codebuddy")) -> None:
    """断言 2：每题全新空临时 cwd，且不含 AGENTS.md / CLAUDE.md 等。"""
    p = Path(cwd)
    if not p.exists() or not p.is_dir():
        raise IsolationError(f"fresh cwd missing/not dir: {cwd}")
    entries = sorted(x.name for x in p.iterdir())
    if entries:
        raise IsolationError(f"fresh cwd not empty: {entries}")
    for name in forbidden_names:
        if (p / name).exists():
            raise IsolationError(f"forbidden path present: {name}")


def assert_frozen_unchanged(before: Mapping[str, str], after: Mapping[str, str]) -> None:
    """断言 3：用户记忆 + skills 冻结清单开跑前后逐文件 sha 一致。"""
    d = diff_manifest(before, after)
    if any(d.values()):
        raise IsolationError(f"frozen inputs changed: {d}")


def _as_manifest(entries):
    if isinstance(entries, Mapping):
        return dict(entries)
    return {str(p): None for p in entries}


def assert_payload_diff(
    control_files,
    treatment_files,
    declared_payload: Iterable[str],
    public_paths: Iterable[str] = (),
    *,
    control_hashes=None,
    treatment_hashes=None,
    baseline_hashes=None,
    public_invariant: Iterable[str] = (),
    require_hashes: bool = False,
) -> None:
    """断言 4：处理组−对照组差集排除公共路径后 = 声明载荷。

    同时覆盖 Qoder 三类盲区：
    - control 有而 treatment 无的删除；
    - 两组共有普通文件的内容改动；
    - 白名单路径组间一致 + 与 baseline 三方一致（public_invariant）。
    """
    control = _as_manifest(control_hashes if control_hashes is not None else control_files)
    treatment = _as_manifest(treatment_hashes if treatment_hashes is not None else treatment_files)
    baseline = _as_manifest(baseline_hashes) if baseline_hashes is not None else None
    declared = set(declared_payload)
    public = set(public_paths)
    invariant = set(public_invariant)

    if require_hashes:
        for label, m in (("control", control), ("treatment", treatment)):
            bad = sorted(k for k, v in m.items() if v is None)
            if bad:
                raise IsolationError(f"{label} missing sha256 for: {bad}")

    # 白名单路径必须在两组同侧出现；否则是删除/新增，不得用 public 掩盖。
    cpub, tpub = set(control) & public, set(treatment) & public
    if cpub != tpub:
        raise IsolationError(f"public path group mismatch: control={sorted(cpub)} treatment={sorted(tpub)}")

    missing = (set(control) - set(treatment)) - public
    if missing:
        raise IsolationError(f"control files deleted from treatment: {sorted(missing)}")

    actual = (set(treatment) - set(control)) - public
    if actual != declared:
        raise IsolationError(
            "payload diff mismatch: actual=%s declared=%s"
            % (sorted(actual), sorted(declared))
        )

    # 共有普通文件的内容改动：只看路径差集查不出，必须比 sha256。
    changed = []
    for path in sorted(set(control) & set(treatment)):
        if path in public:
            continue
        c, t = control[path], treatment[path]
        if c is not None and t is not None and c != t:
            changed.append(path)
    if changed:
        raise IsolationError(f"common file content changed: {changed}")

    # 白名单 invariant 子集：baseline/control/treatment 三方一致。
    if baseline is not None:
        drift = []
        for path in sorted(invariant):
            b, c, t = baseline.get(path), control.get(path), treatment.get(path)
            if not (b == c == t):
                drift.append({"path": path, "baseline": b, "control": c, "treatment": t})
        if drift:
            raise IsolationError(f"public invariant drift: {drift}")

    # 声明载荷不得在对照组出现；否则不是“处理组新增”。
    leaked = declared & set(control)
    if leaked:
        raise IsolationError(f"declared payload leaked into control: {sorted(leaked)}")


def assert_no_cross_problem_strings(
    transcripts: Mapping[str, str],
    forbidden_by_problem: Mapping[str, Sequence[str]],
) -> None:
    """断言 5：每份 transcript 不得出现其他题的 sentinel 字符串。"""
    for pid, text in transcripts.items():
        if pid not in forbidden_by_problem:
            raise IsolationError(f"missing forbidden list for {pid}")
        for s in forbidden_by_problem[pid]:
            if s and s in text:
                raise IsolationError(f"cross-problem string in {pid}: {s!r}")


def parse_tools(args: Sequence[str]) -> List[str]:
    """从 CLI 参数提取 --tools 白名单；缺失/重复视为错误。"""
    vals: List[str] = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--tools":
            if i + 1 >= len(args):
                raise IsolationError("--tools missing value")
            vals = [x.strip() for x in args[i + 1].split(",") if x.strip()]
            i += 2
            continue
        if a.startswith("--tools="):
            vals = [x.strip() for x in a.split("=", 1)[1].split(",") if x.strip()]
        i += 1
    if not vals:
        raise IsolationError("--tools whitelist absent")
    if len(set(vals)) != len(vals):
        raise IsolationError("--tools contains duplicates")
    return sorted(vals)


def assert_tools_whitelist_equal(control_args: Sequence[str], treatment_args: Sequence[str]) -> None:
    """断言 6：双臂 --tools 白名单完全一致。"""
    a = parse_tools(control_args)
    b = parse_tools(treatment_args)
    if a != b:
        raise IsolationError(f"tools whitelist differs: control={a} treatment={b}")


def run_selftest() -> Dict[str, object]:
    """正例 + 负例；不调用模型。"""
    results: Dict[str, object] = {"ok": True, "cases": []}

    def case(name: str, fn, expect_error: bool = False) -> None:
        try:
            fn()
            ok = not expect_error
            item = {"name": name, "ok": ok, "expect_error": expect_error}
            if not ok:
                item["error"] = "expected IsolationError but returned normally"
                results["ok"] = False
            results["cases"].append(item)
        except Exception as e:  # noqa: BLE001
            ok = expect_error
            item = {"name": name, "ok": ok, "expect_error": expect_error, "error": repr(e)}
            if not ok:
                results["ok"] = False
            results["cases"].append(item)

    with tempfile.TemporaryDirectory(prefix="iso_selftest_") as td:
        root = Path(td)
        store = root / "store"
        store.mkdir()
        (store / "a").write_text("a", encoding="utf-8")
        before = tree_manifest(store)
        after_same = tree_manifest(store)
        case("session_store_unchanged_positive", lambda: assert_session_store_unchanged(before, after_same))
        (store / "b").write_text("b", encoding="utf-8")
        after_new = tree_manifest(store)
        case("session_store_new_file_negative", lambda: assert_session_store_unchanged(before, after_new), expect_error=True)
        (store / "b").unlink()

        cwd = root / "cwd"
        cwd.mkdir()
        case("fresh_cwd_positive", lambda: assert_fresh_cwd(str(cwd)))
        (cwd / "AGENTS.md").write_text("x", encoding="utf-8")
        case("fresh_cwd_agents_negative", lambda: assert_fresh_cwd(str(cwd)), expect_error=True)
        (cwd / "AGENTS.md").unlink()

        frozen = root / "frozen"
        frozen.mkdir()
        (frozen / "m").write_text("m", encoding="utf-8")
        f1 = tree_manifest(frozen)
        f2 = tree_manifest(frozen)
        case("frozen_unchanged_positive", lambda: assert_frozen_unchanged(f1, f2))
        (frozen / "m").write_text("changed", encoding="utf-8")
        f3 = tree_manifest(frozen)
        case("frozen_changed_negative", lambda: assert_frozen_unchanged(f1, f3), expect_error=True)

        case("payload_positive", lambda: assert_payload_diff(["p"], ["p", "lemma"], ["lemma"]))
        case("payload_public_excluded_positive", lambda: assert_payload_diff(["p", "public"], ["p", "public", "lemma"], ["lemma"], ["public"]))
        case("payload_public_not_excluded_negative", lambda: assert_payload_diff(["p"], ["p", "public", "lemma"], ["lemma"]), expect_error=True)
        case("payload_extra_negative", lambda: assert_payload_diff(["p"], ["p", "lemma", "x"], ["lemma"]), expect_error=True)
        case("payload_leak_negative", lambda: assert_payload_diff(["p", "lemma"], ["p", "lemma"], ["lemma"]), expect_error=True)
        case("payload_common_changed_negative", lambda: assert_payload_diff(
            [], [], ["lemma"], control_hashes={"p": "a", "shared": "x"},
            treatment_hashes={"p": "a", "shared": "y", "lemma": "l"}, require_hashes=True), expect_error=True)
        case("payload_deleted_negative", lambda: assert_payload_diff(
            [], [], ["lemma"], control_hashes={"p": "a", "base": "b"},
            treatment_hashes={"p": "a", "lemma": "l"}, require_hashes=True), expect_error=True)
        case("payload_public_changed_negative", lambda: assert_payload_diff(
            [], [], ["lemma"], public_paths=["pub"], public_invariant=["pub"],
            baseline_hashes={"pub": "a", "p": "a"},
            control_hashes={"pub": "b", "p": "a"},
            treatment_hashes={"pub": "b", "p": "a", "lemma": "l"}, require_hashes=True), expect_error=True)

        case("no_cross_positive", lambda: assert_no_cross_problem_strings({"P09": "only this"}, {"P09": ["P10"]}))
        case("no_cross_negative", lambda: assert_no_cross_problem_strings({"P09": "P10 leaked"}, {"P09": ["P10"]}), expect_error=True)

        case("tools_equal_positive", lambda: assert_tools_whitelist_equal(["--tools", "Read,Write"], ["--tools=Read,Write"]))
        case("tools_diff_negative", lambda: assert_tools_whitelist_equal(["--tools", "Read"], ["--tools", "Read,Write"]), expect_error=True)

    return results


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    st = sub.add_parser("selftest")
    st.add_argument("--out", default="")
    ck = sub.add_parser("check")
    ck.add_argument("--config", required=True)
    ck.add_argument("--out", default="")
    ns = ap.parse_args(argv)

    if ns.cmd == "selftest":
        out = run_selftest()
        text = json.dumps(out, ensure_ascii=False, indent=2)
        print(text)
        if ns.out:
            Path(ns.out).write_text(text + "\n", encoding="utf-8")
        return 0 if out["ok"] else 1

    cfg = json.loads(Path(ns.config).read_text(encoding="utf-8"))
    checks = [
        ("session_store_unchanged", lambda: assert_session_store_unchanged(cfg["session_store_before"], cfg["session_store_after"])),
        ("fresh_cwd", lambda: assert_fresh_cwd(cfg["fresh_cwd"])),
        ("frozen_unchanged", lambda: assert_frozen_unchanged(cfg["frozen_before"], cfg["frozen_after"])),
        ("payload_diff", lambda: assert_payload_diff(
            cfg.get("control_files", []), cfg.get("treatment_files", []), cfg["declared_payload"],
            cfg.get("public_paths", []),
            control_hashes=cfg.get("control_hashes"),
            treatment_hashes=cfg.get("treatment_hashes"),
            baseline_hashes=cfg.get("baseline_hashes"),
            public_invariant=cfg.get("public_invariant", []),
            require_hashes=True)),
        ("no_cross_problem_strings", lambda: assert_no_cross_problem_strings(cfg["transcripts"], cfg["forbidden_by_problem"])),
        ("tools_whitelist_equal", lambda: assert_tools_whitelist_equal(cfg["tools_control"], cfg["tools_treatment"])),
    ]
    results = []
    ok = True
    for name, fn in checks:
        try:
            fn()
            results.append({"name": name, "ok": True})
        except Exception as e:  # noqa: BLE001
            ok = False
            results.append({"name": name, "ok": False, "error": repr(e)})
    out = {"ok": ok, "checks": results}
    text = json.dumps(out, ensure_ascii=False, indent=2)
    print(text)
    if ns.out:
        Path(ns.out).write_text(text + "\n", encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
