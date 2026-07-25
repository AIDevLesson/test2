from __future__ import annotations

import socket

import pytest
from fastapi.testclient import TestClient
from patentpilot.core.config import RuntimeSettings
from patentpilot.core.network import (
    OutboundNetworkBlocked,
    is_loopback_host,
    outbound_guard_installed,
)
from patentpilot.main import create_app

EXPECTED_RUNTIME = {
    "status": "ready",
    "jurisdiction": "KR",
    "document_language": "ko",
    "ui_language": "ko",
    "ai_provider": "mock",
    "external_ai_enabled": False,
    "outbound_network_enabled": False,
    "application_outbound_guard_enabled": True,
    "prior_art_status": "not_searched",
}


def test_health_and_runtime_are_exact_and_not_cached() -> None:
    app = create_app(RuntimeSettings(env="test"))

    with TestClient(app, base_url="http://127.0.0.1") as client:
        health = client.get("/api/v1/health")
        runtime = client.get("/api/v1/runtime")

    assert health.status_code == 200
    assert health.json() == {"status": "ok"}
    assert runtime.status_code == 200
    assert runtime.json() == EXPECTED_RUNTIME
    assert runtime.headers["cache-control"] == "no-store"
    assert runtime.headers["x-content-type-options"] == "nosniff"
    assert runtime.headers["referrer-policy"] == "no-referrer"
    assert "default-src 'self'" in runtime.headers["content-security-policy"]


def test_untrusted_host_is_rejected() -> None:
    app = create_app(RuntimeSettings(env="test"))

    with TestClient(app, base_url="http://127.0.0.1") as client:
        response = client.get("/api/v1/health", headers={"Host": "example.invalid"})

    assert response.status_code == 400


@pytest.mark.parametrize("host", ["localhost", "127.0.0.1", "::1", b"localhost"])
def test_loopback_host_detection(host: str | bytes) -> None:
    assert is_loopback_host(host)


@pytest.mark.parametrize("host", ["example.com", "198.51.100.1", "2001:db8::1", ""])
def test_non_loopback_host_detection(host: str) -> None:
    assert not is_loopback_host(host)


def test_outbound_dns_is_blocked_after_startup() -> None:
    app = create_app(RuntimeSettings(env="test"))

    with TestClient(app, base_url="http://127.0.0.1"):
        assert outbound_guard_installed()
        with pytest.raises(OutboundNetworkBlocked):
            socket.getaddrinfo("example.com", 443)
        with pytest.raises(OutboundNetworkBlocked):
            socket.gethostbyname("example.com")
        with pytest.raises(OutboundNetworkBlocked):
            socket.gethostbyname_ex("example.com")
        with pytest.raises(OutboundNetworkBlocked):
            socket.gethostbyaddr("198.51.100.1")
        with pytest.raises(OutboundNetworkBlocked):
            socket.getnameinfo(("198.51.100.1", 443), 0)


@pytest.mark.parametrize(
    ("family", "address"),
    [
        (socket.AF_INET, ("198.51.100.1", 443)),
        (socket.AF_INET6, ("2001:db8::1", 443, 0, 0)),
    ],
)
def test_outbound_tcp_connect_is_blocked(
    family: socket.AddressFamily, address: tuple[object, ...]
) -> None:
    app = create_app(RuntimeSettings(env="test"))

    with TestClient(app, base_url="http://127.0.0.1"), socket.socket(family) as client_socket:
        with pytest.raises(OutboundNetworkBlocked):
            client_socket.connect(address)
        with pytest.raises(OutboundNetworkBlocked):
            client_socket.connect_ex(address)


@pytest.mark.parametrize(
    ("family", "address"),
    [
        (socket.AF_INET, ("198.51.100.1", 53)),
        (socket.AF_INET6, ("2001:db8::1", 53, 0, 0)),
    ],
)
def test_outbound_udp_sendto_is_blocked(
    family: socket.AddressFamily, address: tuple[object, ...]
) -> None:
    app = create_app(RuntimeSettings(env="test"))

    with (
        TestClient(app, base_url="http://127.0.0.1"),
        socket.socket(family, socket.SOCK_DGRAM) as client_socket,
    ):
        with pytest.raises(OutboundNetworkBlocked):
            client_socket.sendto(b"synthetic", address)


def test_loopback_udp_sendto_remains_available() -> None:
    app = create_app(RuntimeSettings(env="test"))

    with (
        TestClient(app, base_url="http://127.0.0.1"),
        socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as server,
        socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client_socket,
    ):
        server.bind(("127.0.0.1", 0))
        server.settimeout(1)
        client_socket.sendto(b"synthetic", server.getsockname())
        assert server.recvfrom(32)[0] == b"synthetic"
