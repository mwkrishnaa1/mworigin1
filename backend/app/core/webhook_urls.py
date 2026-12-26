import ipaddress
import re
from urllib.parse import SplitResult, urlsplit


_HOST_LABEL = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")


def parse_webhook_url(value: str) -> SplitResult:
    if not value or value != value.strip() or any(ord(char) < 32 for char in value):
        raise ValueError("Webhook URL is invalid")
    try:
        parsed = urlsplit(value)
        host = parsed.hostname
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Webhook URL is invalid") from exc
    if (
        parsed.scheme.lower() not in {"http", "https"}
        or not parsed.netloc
        or not host
        or parsed.username is not None
        or parsed.password is not None
        or parsed.fragment
        or "\\" in parsed.netloc
        or "%" in host
    ):
        raise ValueError("Webhook URL is invalid")
    try:
        hostname = host.rstrip(".").encode("idna").decode("ascii").lower()
    except UnicodeError as exc:
        raise ValueError("Webhook URL host is invalid") from exc
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        if (
            hostname == "localhost"
            or hostname.endswith((".localhost", ".local"))
            or len(hostname) > 253
            or any(not _HOST_LABEL.fullmatch(label) for label in hostname.split("."))
        ):
            raise ValueError("Webhook URL host is not allowed")
    else:
        if not is_public_ip(address):
            raise ValueError("Webhook URL host is not allowed")
    default_port = 443 if parsed.scheme.lower() == "https" else 80
    if port is not None and port != default_port:
        raise ValueError("Webhook URLs must use the standard HTTP or HTTPS port")
    return parsed


def is_public_ip(address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped
    return (
        address.is_global
        and not address.is_private
        and not address.is_loopback
        and not address.is_link_local
        and not address.is_multicast
        and not address.is_reserved
        and not address.is_unspecified
    )
