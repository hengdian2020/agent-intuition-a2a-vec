#!/usr/bin/env python3
"""Assert prompt command == Bash allowlist prefix for a real run_manifest."""
from __future__ import annotations

import json
import sys
from pathlib import Path


def find_result(node):
    if isinstance(node, dict):
        if node.get("type") == "result":
            return node
        for value in node.values():
            got = find_result(value)
            if got is not None:
                return got
    elif isinstance(node, list):
        for value in node:
            got = find_result(value)
            if got is not None:
                return got
    return None


def main() -> int:
    manifest_path = Path(sys.argv[1])
    m = json.loads(manifest_path.read_text(encoding="utf-8"))
    python_abs = m["python_abs"]
    command = f"{python_abs} -m unittest"
    rule = f"Bash({command}:*)"
    prompt = m["argv"][m["argv"].index("-p") + 1]
    result = find_result(json.loads((manifest_path.parent / "stdout.json").read_text(encoding="utf-8"))) or {}
    text = result.get("result") or ""
    checks = {
        "python_abs": python_abs,
        "command": command,
        "prompt_has_command": f"`{command}`" in prompt,
        "prompt_has_full_command": f"`{command} discover -s . -p 'test*.py'`" in prompt,
        "rule": rule,
        "rule_in_tool_allowlist": rule in m.get("tool_allowlist", []),
        "prompt_tool_command_matches": m.get("prompt_tool_command") == command,
        "prompt_tool_rule_matches": m.get("prompt_tool_rule") == rule,
        "is_error": result.get("is_error"),
        "permission_denials": result.get("permission_denials"),
        "smoke_ran_test": "Ran 1 test" in text and "OK" in text,
    }
    checks["same_prefix"] = all([
        checks["prompt_has_command"],
        checks["prompt_has_full_command"],
        checks["rule_in_tool_allowlist"],
        checks["prompt_tool_command_matches"],
        checks["prompt_tool_rule_matches"],
    ])
    checks["smoke_ok"] = checks["is_error"] is False and checks["permission_denials"] == [] and checks["smoke_ran_test"]
    checks["PASS"] = checks["same_prefix"] and checks["smoke_ok"]
    print(json.dumps(checks, ensure_ascii=False, indent=2))
    return 0 if checks["PASS"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
