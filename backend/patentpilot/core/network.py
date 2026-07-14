"""Application-level loopback-only outbound network guard."""

from __future__ import annotations

import ipaddress
import socket
import threading
from typing import Any

_ORIGINAL_GETADDRINFO = socket.getaddrinfo
_ORIGINAL_GETHOSTBYADDR = socket.gethostbyaddr
_ORIGINAL_GETHOSTBYNAME = socket.gethostbyname
_ORIGINAL_GETHOSTBYNAME_EX = socket.gethostbyname_ex
_ORIGINAL_GETNAMEINFO = socket.getnameinfo
_ORIGINAL_CONNECT = socket.socket.connect
_ORIGINAL_CONNECT_EX = socket.socket.connect_ex
_ORIGINAL_SENDTO = socket.socket.sendto
_INSTALL_LOCK = threading.Lock()
_INSTALLED = False
_ALLOWED_EXTERNAL_HOSTS: frozenset[str] = frozenset()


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


def is_allowed_host(host: object) -> bool:
    if is_loopback_host(host):
        return True
    if isinstance(host, bytes):
        try:
            host = host.decode("ascii")
        except UnicodeDecodeError:
            return False
    return isinstance(host, str) and host.strip().lower().rstrip(".") in _ALLOWED_EXTERNAL_HOSTS


def _host_from_address(address: object) -> object:
    if isinstance(address, tuple) and address:
        return address[0]
    return None


def _blocked() -> OutboundNetworkBlocked:
    return OutboundNetworkBlocked("Outbound network access is blocked by PatentPilot.")


def _guarded_getaddrinfo(host: str | bytes | None, *args: Any, **kwargs: Any) -> Any:
    if host is None or not is_allowed_host(host):
        raise _blocked()
    return _ORIGINAL_GETADDRINFO(host, *args, **kwargs)


def _guarded_gethostbyaddr(host: str) -> tuple[str, list[str], list[str]]:
    if not is_allowed_host(host):
        raise _blocked()
    return _ORIGINAL_GETHOSTBYADDR(host)


def _guarded_gethostbyname(host: str) -> str:
    if not is_allowed_host(host):
        raise _blocked()
    return _ORIGINAL_GETHOSTBYNAME(host)


def _guarded_gethostbyname_ex(host: str) -> tuple[str, list[str], list[str]]:
    if not is_allowed_host(host):
        raise _blocked()
    return _ORIGINAL_GETHOSTBYNAME_EX(host)


def _guarded_getnameinfo(sockaddr: tuple[object, ...], flags: int) -> tuple[str, str]:
    if not is_allowed_host(_host_from_address(sockaddr)):
        raise _blocked()
    return _ORIGINAL_GETNAMEINFO(sockaddr, flags)  # type: ignore[arg-type]


def _guarded_connect(instance: socket.socket, address: object) -> None:
    if not is_allowed_host(_host_from_address(address)):
        raise _blocked()
    _ORIGINAL_CONNECT(instance, address)  # type: ignore[arg-type]


def _guarded_connect_ex(instance: socket.socket, address: object) -> int:
    if not is_allowed_host(_host_from_address(address)):
        raise _blocked()
    return _ORIGINAL_CONNECT_EX(instance, address)  # type: ignore[arg-type]


def _guarded_sendto(instance: socket.socket, data: Any, *args: Any) -> int:
    address = args[-1] if args else None
    if not is_allowed_host(_host_from_address(address)):
        raise _blocked()
    return _ORIGINAL_SENDTO(instance, data, *args)


def install_outbound_guard(*, allowed_external_hosts: frozenset[str] = frozenset()) -> None:
    """Install an idempotent process-level guard for DNS, TCP, and UDP calls."""

    global _INSTALLED, _ALLOWED_EXTERNAL_HOSTS
    with _INSTALL_LOCK:
        _ALLOWED_EXTERNAL_HOSTS = frozenset(
            host.strip().lower().rstrip(".") for host in allowed_external_hosts
        )
        if _INSTALLED:
            return
        socket.getaddrinfo = _guarded_getaddrinfo
        socket.gethostbyaddr = _guarded_gethostbyaddr
        socket.gethostbyname = _guarded_gethostbyname
        socket.gethostbyname_ex = _guarded_gethostbyname_ex
        socket.getnameinfo = _guarded_getnameinfo
        socket.socket.connect = _guarded_connect  # type: ignore[method-assign, assignment]
        socket.socket.connect_ex = _guarded_connect_ex  # type: ignore[method-assign, assignment]
        socket.socket.sendto = _guarded_sendto  # type: ignore[method-assign, assignment]
        _INSTALLED = True


def outbound_guard_installed() -> bool:
    return (
        _INSTALLED
        and socket.getaddrinfo is _guarded_getaddrinfo
        and socket.gethostbyaddr is _guarded_gethostbyaddr
        and socket.gethostbyname is _guarded_gethostbyname
        and socket.gethostbyname_ex is _guarded_gethostbyname_ex
        and socket.getnameinfo is _guarded_getnameinfo
        and socket.socket.connect is _guarded_connect
        and socket.socket.connect_ex is _guarded_connect_ex
        and socket.socket.sendto is _guarded_sendto
    )
