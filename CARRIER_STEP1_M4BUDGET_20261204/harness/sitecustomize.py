"""Network block for the eval harness.

This file is imported automatically by CPython when its directory is first on
PYTHONPATH. It must be paired with a tool allowlist that only permits the
frozen unittest command; otherwise an agent could edit this file or run a
different interpreter.

The error text is the stable contract consumed by run_arm.py:
    NETWORK_BLOCKED_BY_EVAL_HARNESS
"""
from __future__ import annotations

import socket

BLOCK_MESSAGE = "NETWORK_BLOCKED_BY_EVAL_HARNESS"


def _blocked(*_args, **_kwargs):
    raise OSError(BLOCK_MESSAGE)


# Both entry points are replaced so create_connection(), direct connect() and
# connect_ex() all fail before any packet leaves the process.
socket.socket.connect = _blocked  # type: ignore[method-assign]
socket.socket.connect_ex = _blocked  # type: ignore[method-assign]
