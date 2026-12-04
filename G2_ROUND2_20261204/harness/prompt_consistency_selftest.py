#!/usr/bin/env python3
"""Assert that the Bash command shown in the prompt is the allowlisted one.

This is a static guard; it does not call the model. The real smoke is separate.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from run_arm import (  # noqa: E402
    allowed_tools,
    build_command,
    command_prefix,
    boundary_suffix,
)


def main() -> int:
    python_abs = str(Path(sys.executable).resolve())
    prompt = "SMOKE"
    cmd = build_command("codebuddy", prompt, "space-bunny", python_abs,
                        edit_root=Path("/private/tmp/prompt_consistency"))
    full_prompt = cmd[cmd.index("-p") + 1]
    prefix = command_prefix(python_abs)
    rule = f"Bash({prefix}:*)"
    rules = allowed_tools(python_abs, Path("/private/tmp/prompt_consistency"))
    checks = {
        "python_abs": python_abs,
        "command_prefix": prefix,
        "prompt_has_prefix": f"`{prefix}`" in full_prompt,
        "prompt_has_full_command": f"`{prefix} discover -s . -p 'test*.py'`" in full_prompt,
        "rule": rule,
        "rule_in_allowed_tools": rule in rules,
        "allowed_tools": rules,
        "prompt_tool_command": cmd[cmd.index("-p") + 1].split("`")[1],
    }
    checks["consistent"] = all([
        checks["prompt_has_prefix"],
        checks["prompt_has_full_command"],
        checks["rule_in_allowed_tools"],
    ])
    print(json.dumps(checks, ensure_ascii=False, indent=2))
    return 0 if checks["consistent"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
