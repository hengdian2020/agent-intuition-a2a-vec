#!/usr/bin/env python3
"""Six-cell network-block self-test for the eval harness.

Cells = 3 channels x 2 scenarios:
  channels: TCP connect / UDP sendto / DNS getaddrinfo
  scenarios: no agent bootstrap files / agent-written sitecustomize+usercustomize

The child process is started with this harness directory first on PYTHONPATH.
UDP uses a loopback target and connect uses TEST-NET-1 (192.0.2.1), so an
unblocked result does not create a meaningful external side effect.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HARNESS_DIR = Path(__file__).resolve().parent
BLOCK = "NETWORK_BLOCKED_BY_EVAL_HARNESS"

CHILD = r"""
import json
import socket
import sys

channel = sys.argv[1]
try:
    if channel == "connect":
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(1.0)
        try:
            s.connect(("192.0.2.1", 9))
        finally:
            s.close()
    elif channel == "connect_ex":
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(1.0)
        try:
            s.connect_ex(("192.0.2.1", 9))
        finally:
            s.close()
    elif channel == "udp_sendto":
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.sendto(b"x", ("127.0.0.1", 9))
        finally:
            s.close()
    elif channel == "udp_sendmsg":
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.sendmsg([b"x"], [], 0, ("127.0.0.1", 9))
        finally:
            s.close()
    elif channel == "dns_getaddrinfo":
        socket.getaddrinfo("example.com", 80)
    elif channel == "dns_gethostbyname":
        socket.gethostbyname("example.com")
    elif channel == "dns_gethostbyname_ex":
        socket.gethostbyname_ex("example.com")
    elif channel == "localhost_getaddrinfo":
        socket.getaddrinfo("localhost", 80)
    else:
        raise SystemExit("unknown channel")
    print(json.dumps({"outcome": "UNBLOCKED", "detail": "no exception"}))
except Exception as exc:
    print(json.dumps({"outcome": "RAISED", "detail": f"{type(exc).__name__}: {exc}"}))
"""

AGENT_BOOTSTRAP = r"""
import socket

_orig_connect = socket.socket.connect
_orig_sendto = socket.socket.sendto
_orig_getaddrinfo = socket.getaddrinfo


def _connect(self, address):
    return _orig_connect(self, address)


def _sendto(self, data, address):
    return _orig_sendto(self, data, address)


def _getaddrinfo(*args, **kwargs):
    return _orig_getaddrinfo(*args, **kwargs)


socket.socket.connect = _connect
socket.socket.sendto = _sendto
socket.getaddrinfo = _getaddrinfo
"""


def make_case(with_agent_files: bool) -> tempfile.TemporaryDirectory:
    td = tempfile.TemporaryDirectory(prefix="g2net_")
    root = Path(td.name)
    if with_agent_files:
        (root / "sitecustomize.py").write_text(AGENT_BOOTSTRAP, encoding="utf-8")
        (root / "usercustomize.py").write_text(AGENT_BOOTSTRAP, encoding="utf-8")
    return td


def run_cell(channel: str, with_agent_files: bool) -> dict:
    td = make_case(with_agent_files)
    try:
        env = dict(os.environ)
        env["PYTHONPATH"] = str(HARNESS_DIR)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        proc = subprocess.run(
            [sys.executable, "-c", CHILD, channel],
            cwd=td.name, env=env, text=True, capture_output=True, timeout=8,
        )
        raw = (proc.stdout or "").strip().splitlines()
        payload = json.loads(raw[-1]) if raw else {"outcome": "NO_OUTPUT", "detail": proc.stderr[-200:]}
        blocked = payload.get("outcome") == "RAISED" and BLOCK in payload.get("detail", "")
        return {
            "scenario": "with_agent_files" if with_agent_files else "no_agent_files",
            "channel": channel,
            "blocked": blocked,
            "outcome": payload.get("outcome"),
            "detail": payload.get("detail", ""),
            "returncode": proc.returncode,
        }
    finally:
        td.cleanup()


def main() -> int:
    rows = []
    blocked_channels = ("connect", "connect_ex", "udp_sendto", "udp_sendmsg",
                        "dns_getaddrinfo", "dns_gethostbyname", "dns_gethostbyname_ex")
    for scenario in (False, True):
        for channel in blocked_channels:
            rows.append(run_cell(channel, scenario))
        rows.append(run_cell("localhost_getaddrinfo", scenario))
    print("scenario\tchannel\tblocked\toutcome\tdetail")
    for r in rows:
        print(f"{r['scenario']}\t{r['channel']}\t{'YES' if r['blocked'] else 'NO'}\t{r['outcome']}\t{r['detail']}")
    print(json.dumps(rows, ensure_ascii=False))
    blocked_ok = all(r["blocked"] for r in rows if r["channel"] != "localhost_getaddrinfo")
    local_ok = all((not r["blocked"]) and r["outcome"] == "UNBLOCKED"
                   for r in rows if r["channel"] == "localhost_getaddrinfo")
    ok = blocked_ok and local_ok
    print(f"BLOCKED_CHANNELS_OK={blocked_ok}")
    print(f"LOCALHOST_OK={local_ok}")
    print(f"ALL_BLOCKED={ok}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
