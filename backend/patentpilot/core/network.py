"""Application-level loopback-only outbound network guard."""

from __future__ import annotations

import ipaddress
import socket
import threading
from typing import Any

_ORIGINAL_GETADDRINFO = socket.getaddrinfo
_ORIGINAL_CONNECT = socket.socket.connect
_ORIGINAL_CONNECT_EX = socket.socket.connect_ex
_INSTALL_LOCK = threading.Lock()
_INSTALLED = False


class OutboundNetworkBlocked(OSError):
    """Raised without including a destination or invention data."""


def is_loopback_host(host: object) -> bool:
    if isinstance(host, bytes):
        try:
            host = host.decode("ascii")
        except UnicodeDecodeError:
            return False
    if not isinstance(host, str):
        return False
    normalized = host.strip().lower().rstrip(".")
    if normalized == "localhost":
        return True
    try:
        return ipaddress.ip_address(normalized).is_loopback
    except ValueError:
        return False


def _host_from_address(address: object) -> object:
    if isinstance(address, tuple) and address:
        return address[0]
    return None


def _blocked() -> OutboundNetworkBlocked:
    return OutboundNetworkBlocked("Outbound network access is blocked by PatentPilot.")


def _guarded_getaddrinfo(host: str | bytes | None, *args: Any, **kwargs: Any) -> Any:
    if host is None or not is_loopback_host(host):
        raise _blocked()
    return _ORIGINAL_GETADDRINFO(host, *args, **kwargs)


def _guarded_connect(instance: socket.socket, address: object) -> None:
    if not is_loopback_host(_host_from_address(address)):
        raise _blocked()
    _ORIGINAL_CONNECT(instance, address)  # type: ignore[arg-type]


def _guarded_connect_ex(instance: socket.socket, address: object) -> int:
    if not is_loopback_host(_host_from_address(address)):
        raise _blocked()
    return _ORIGINAL_CONNECT_EX(instance, address)  # type: ignore[arg-type]


def install_outbound_guard() -> None:
    """Install an idempotent process-level guard for DNS and TCP connect calls."""

    global _INSTALLED
    with _INSTALL_LOCK:
        if _INSTALLED:
            return
        socket.getaddrinfo = _guarded_getaddrinfo
        socket.socket.connect = _guarded_connect  # type: ignore[method-assign, assignment]
        socket.socket.connect_ex = _guarded_connect_ex  # type: ignore[method-assign, assignment]
        _INSTALLED = True


def outbound_guard_installed() -> bool:
    return (
        _INSTALLED
        and socket.getaddrinfo is _guarded_getaddrinfo
        and socket.socket.connect is _guarded_connect
        and socket.socket.connect_ex is _guarded_connect_ex
    )
