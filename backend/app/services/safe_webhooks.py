import ipaddress
import socket
from threading import Lock

import httpx
from httpcore._backends.sync import SyncBackend

from app.core.errors import ValidationError
from app.core.webhook_urls import is_public_ip, parse_webhook_url


def resolve_public_addresses(url: str) -> tuple[str, tuple[str, ...]]:
    try:
        parsed = parse_webhook_url(url)
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc
    hostname = parsed.hostname.rstrip(".").encode("idna").decode("ascii").lower()
    port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
    try:
        literal = ipaddress.ip_address(hostname)
    except ValueError:
        try:
            results = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
        except OSError as exc:
            raise ValidationError("Webhook destination could not be resolved") from exc
        addresses = tuple(dict.fromkeys(result[4][0] for result in results))
    else:
        addresses = (str(literal),)
    if not addresses:
        raise ValidationError("Webhook destination could not be resolved")
    normalized = []
    for item in addresses:
        try:
            address = ipaddress.ip_address(item)
        except ValueError as exc:
            raise ValidationError("Webhook destination resolved to an invalid address") from exc
        if not is_public_ip(address):
            raise ValidationError("Webhook destination resolved to a non-public address")
        normalized.append(str(address))
    return hostname, tuple(normalized)


class PinnedSyncBackend(SyncBackend):
    def __init__(self, hostname: str, addresses: tuple[str, ...]):
        self._hostname = hostname
        self._addresses = addresses
        self._index = 0
        self._lock = Lock()

    def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options=None,
    ):
        if host.rstrip(".").lower() != self._hostname:
            raise OSError("Webhook connection host changed")
        with self._lock:
            address = self._addresses[self._index % len(self._addresses)]
            self._index += 1
        return super().connect_tcp(address, port, timeout, local_address, socket_options)


def post_webhook(url: str, content: bytes, headers: dict[str, str], timeout: float = 10) -> int:
    hostname, addresses = resolve_public_addresses(url)
    transport = httpx.HTTPTransport(trust_env=False)
    transport._pool._network_backend = PinnedSyncBackend(hostname, addresses)
    with httpx.Client(
        transport=transport,
        timeout=timeout,
        follow_redirects=False,
        trust_env=False,
    ) as client:
        with client.stream("POST", url, content=content, headers=headers) as response:
            return response.status_code
