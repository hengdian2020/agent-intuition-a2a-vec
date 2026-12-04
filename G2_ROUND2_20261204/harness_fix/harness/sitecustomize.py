"""Network block for the eval harness.

This file is imported automatically by CPython when its directory is first on
PYTHONPATH. It must be paired with a tool allowlist that only permits the
frozen unittest command; otherwise an agent could edit this file or run a
different interpreter.

The error text is the stable contract consumed by run_arm.py:
    NETWORK_BLOCKED_BY_EVAL_HARNESS

Covered channels:
  * TCP/UDP connect() and connect_ex()
  * UDP sendto() / sendmsg() (no prior connect needed)
  * DNS getaddrinfo() / gethostbyname() / gethostbyname_ex()
Localhost and loopback/unspecified IPs remain resolvable so local test
fixtures do not turn into network-policy failures. External names/IPs raise
the stable block error.
"""
from __future__ import annotations

import ipaddress
import socket

BLOCK_MESSAGE = "NETWORK_BLOCKED_BY_EVAL_HARNESS"

_real_getaddrinfo = socket.getaddrinfo
_real_gethostbyname = socket.gethostbyname
_real_gethostbyname_ex = socket.gethostbyname_ex

_LOCAL_NAMES = frozenset({
    "localhost",
    "localhost.localdomain",
    "ip6-localhost",
    "ip6-loopback",
})


def _blocked(*_args, **_kwargs):
    raise OSError(BLOCK_MESSAGE)


def _is_local_host(host) -> bool:
    """Allow only loopback / unspecified / *.localhost targets."""
    if host is None:
        return True
    if isinstance(host, bytes):
        try:
            host = host.decode("ascii")
        except UnicodeDecodeError:
            return False
    name = str(host).strip().lower().rstrip(".")
    if not name:
        return True
    if name in _LOCAL_NAMES or name.endswith(".localhost"):
        return True
    try:
        ip = ipaddress.ip_address(name)
    except ValueError:
        return False
    return ip.is_loopback or ip.is_unspecified


def _blocked_getaddrinfo(host, *args, **kwargs):
    if _is_local_host(host):
        return _real_getaddrinfo(host, *args, **kwargs)
    raise OSError(BLOCK_MESSAGE)


def _blocked_gethostbyname(host):
    if _is_local_host(host):
        return _real_gethostbyname(host)
    raise OSError(BLOCK_MESSAGE)


def _blocked_gethostbyname_ex(host):
    if _is_local_host(host):
        return _real_gethostbyname_ex(host)
    raise OSError(BLOCK_MESSAGE)


# Socket entry points. sendto()/sendmsg() cover UDP without connect().
socket.socket.connect = _blocked  # type: ignore[method-assign]
socket.socket.connect_ex = _blocked  # type: ignore[method-assign]
socket.socket.sendto = _blocked  # type: ignore[method-assign]
socket.socket.sendmsg = _blocked  # type: ignore[method-assign]

# DNS entry points. Localhost/loopback/unspecified are allowed.
socket.getaddrinfo = _blocked_getaddrinfo  # type: ignore[assignment]
socket.gethostbyname = _blocked_gethostbyname  # type: ignore[assignment]
socket.gethostbyname_ex = _blocked_gethostbyname_ex  # type: ignore[assignment]
