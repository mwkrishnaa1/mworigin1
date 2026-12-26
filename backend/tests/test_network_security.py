import socket
from ipaddress import ip_address

import pytest
import redis
from fastapi import Request
from httpcore._backends.sync import SyncBackend

from app.core.config import settings
from app.core.errors import RateLimited, ServiceUnavailable, ValidationError
from app.core.rate_limit import SlidingWindowLimiter, client_key
from app.core.webhook_urls import parse_webhook_url
from app.schemas.models import AppInstallIn, AppInstallationUpdateIn, WebhookCreateIn
from app.services import safe_webhooks
from app.services.safe_webhooks import PinnedSyncBackend, resolve_public_addresses


def _request(peer: str, forwarded: str = "") -> Request:
    headers = [(b"x-forwarded-for", forwarded.encode())] if forwarded else []
    return Request({
        "type": "http",
        "method": "GET",
        "path": "/",
        "headers": headers,
        "client": (peer, 12345),
        "server": ("testserver", 80),
        "scheme": "http",
        "http_version": "1.1",
    })


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/hook",
        "http://10.0.0.1/hook",
        "http://169.254.169.254/latest/meta-data",
        "http://[::1]/hook",
        "http://[::ffff:127.0.0.1]/hook",
        "http://localhost/hook",
        "http://service.local/hook",
        "https://user:password@example.com/hook",
        "https://example.com:8443/hook",
        "https://example.com/hook#fragment",
    ],
)
def test_webhook_url_syntax_rejects_unsafe_targets(url):
    with pytest.raises(ValueError):
        parse_webhook_url(url)
    with pytest.raises(ValueError):
        WebhookCreateIn(url=url, events=["order.created"])


def test_app_webhook_config_is_validated_on_create_and_update():
    with pytest.raises(ValueError):
        AppInstallIn(config={"webhook_url": "http://127.0.0.1/internal"})
    with pytest.raises(ValueError):
        AppInstallationUpdateIn(config={"webhook_url": "https://example.com:444/hook"})
    assert AppInstallIn(config={"webhook_url": "https://hooks.example.com/events"}).config[
        "webhook_url"
    ] == "https://hooks.example.com/events"


def test_webhook_resolution_rejects_mixed_public_and_private_addresses(monkeypatch):
    def resolve(host, port, type):
        return [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", port)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", port)),
        ]

    monkeypatch.setattr(safe_webhooks.socket, "getaddrinfo", resolve)
    with pytest.raises(ValidationError, match="non-public address"):
        resolve_public_addresses("https://hooks.example.com/events")


def test_webhook_dns_is_pinned_to_the_validated_address(monkeypatch):
    def resolve(host, port, type):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", port))]

    monkeypatch.setattr(safe_webhooks.socket, "getaddrinfo", resolve)
    hostname, addresses = resolve_public_addresses("https://hooks.example.com/events")
    assert hostname == "hooks.example.com"
    assert addresses == ("8.8.8.8",)

    def capture_connection(_self, host, _port, _timeout=None, _local_address=None, _socket_options=None):
        return host

    monkeypatch.setattr(SyncBackend, "connect_tcp", capture_connection)
    backend = PinnedSyncBackend(hostname, addresses)
    assert backend.connect_tcp(hostname, 443) == "8.8.8.8"
    with pytest.raises(OSError, match="host changed"):
        backend.connect_tcp("other.example.com", 443)


def test_webhook_resolution_blocks_non_public_ipv4_mapped_ipv6():
    assert not safe_webhooks.is_public_ip(ip_address("::ffff:127.0.0.1"))


def test_rate_limit_ignores_forwarded_ip_from_untrusted_peer(monkeypatch):
    monkeypatch.setattr(settings, "trusted_proxy_cidrs", "10.0.0.0/8")
    assert client_key(_request("198.51.100.10", "203.0.113.99"), "auth") == "auth:198.51.100.10"


def test_rate_limit_uses_forwarded_chain_only_from_trusted_proxy(monkeypatch):
    monkeypatch.setattr(settings, "trusted_proxy_cidrs", "10.0.0.0/8")
    assert client_key(
        _request("10.0.0.3", "198.51.100.10, 10.0.0.2"),
        "auth",
    ) == "auth:198.51.100.10"


def test_rate_limit_rejects_when_shared_redis_limiter_is_down(monkeypatch):
    class UnavailableRedis:
        def eval(self, *_args):
            raise redis.exceptions.ConnectionError("offline")

    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    monkeypatch.setattr(settings, "redis_url", "redis://limiter-test")
    monkeypatch.setattr("app.core.rate_limit._redis_client", lambda _url: UnavailableRedis())
    with pytest.raises(ServiceUnavailable):
        SlidingWindowLimiter().check("auth:client", 1, 60)


def test_rate_limit_enforces_shared_redis_window(monkeypatch):
    class LimitedRedis:
        def eval(self, *_args):
            return [0, 4]

    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    monkeypatch.setattr(settings, "redis_url", "redis://limiter-test")
    monkeypatch.setattr("app.core.rate_limit._redis_client", lambda _url: LimitedRedis())
    with pytest.raises(RateLimited, match="4 seconds"):
        SlidingWindowLimiter().check("auth:client", 1, 60)
