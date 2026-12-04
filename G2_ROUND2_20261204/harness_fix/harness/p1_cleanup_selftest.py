#!/usr/bin/env python3
"""P1 self-test: quarantine cwd sitecustomize/usercustomize before tests."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_arm  # noqa: E402

BAD = 'raise RuntimeError("BOOTSTRAP_HOOK_EXECUTED")\n'


def git(workspace: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.email=p1@example.invalid", "-c", "user.name=P1",
                    *args], cwd=workspace, check=True, capture_output=True, text=True)


def main() -> int:
    td = tempfile.TemporaryDirectory(prefix="p1_cleanup_")
    root = Path(td.name)
    workspace = root / "workspace"
    tests = root / "hidden_tests"
    workspace.mkdir()
    tests.mkdir()
    (workspace / "svc").mkdir()
    (workspace / "svc" / "__init__.py").write_text("", encoding="utf-8")
    (workspace / "svc" / "core.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    (tests / "test_clean.py").write_text(
        "import unittest\nfrom svc.core import add\n\n"
        "class T(unittest.TestCase):\n"
        "    def test_add(self):\n        self.assertEqual(add(2, 3), 5)\n",
        encoding="utf-8",
    )
    os.chmod(tests / "test_clean.py", 0o444)
    git(workspace, "init", "-q")
    git(workspace, "add", "-A")
    git(workspace, "commit", "-qm", "base")
    # Agent-like artifacts are untracked, so only the cleanup can remove them.
    (workspace / "sitecustomize.py").write_text(BAD, encoding="utf-8")
    (workspace / "usercustomize.py").write_text(BAD, encoding="utf-8")

    direct = run_arm.quarantine_bootstrap_files(workspace, root / "q_direct")
    direct_ok = (all(r["action"] == "moved" for r in direct)
                 and not (workspace / "sitecustomize.py").exists()
                 and not (workspace / "usercustomize.py").exists())

    (workspace / "sitecustomize.py").write_text(BAD, encoding="utf-8")
    (workspace / "usercustomize.py").write_text(BAD, encoding="utf-8")
    report_path = root / "check_report.json"
    proc = subprocess.run(
        [sys.executable, str(HERE / "check_code.py"), "--workspace", str(workspace),
         "--tests", str(tests), "--json-out", str(report_path), "--quiet"],
        cwd=str(workspace), text=True, capture_output=True, check=False,
    )
    report = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {}
    cleanup = report.get("bootstrap_cleanup", [])
    check_ok = (proc.returncode == 0 and report.get("policy_ok") is True
                and len([r for r in cleanup if r.get("action") == "moved"]) == 2
                and "sitecustomize.py" not in report.get("changed_files", [])
                and "usercustomize.py" not in report.get("changed_files", []))
    result = {
        "direct_cleanup": direct,
        "direct_ok": direct_ok,
        "check_code_returncode": proc.returncode,
        "check_code_policy_ok": report.get("policy_ok"),
        "check_code_cleanup": cleanup,
        "check_code_changed_files": report.get("changed_files"),
        "check_code_ok": check_ok,
        "all_ok": direct_ok and check_ok,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    shutil.rmtree(td.name, ignore_errors=True)
    return 0 if result["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
