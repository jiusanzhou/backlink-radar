"""Small, bounded HTTP GET transport for unattended public-site probes."""

from __future__ import annotations

import gzip
import http.client
import io
import ipaddress
import socket
import ssl
from urllib.parse import urljoin, urlsplit

TIMEOUT = 12
MAX_REDIRECTS = 5
MAX_WIRE_BYTES = 1_000_000
MAX_TEXT_BYTES = 1_000_000


class UnsafeTarget(ValueError):
    pass


def _parts(url: str):
    parsed = urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise UnsafeTarget("expected an HTTP(S) URL with a hostname")
    if parsed.username is not None or parsed.password is not None:
        raise UnsafeTarget("credentials in URLs are not allowed")
    try:
        port = parsed.port or (80 if parsed.scheme == "http" else 443)
    except ValueError as exc:
        raise UnsafeTarget("invalid port") from exc
    expected_port = 443 if parsed.scheme == "https" else 80
    if port != expected_port:
        raise UnsafeTarget("non-default HTTP port")
    return parsed, port


def resolve_public(host: str, port: int) -> str:
    addresses = {
        item[4][0].split("%", 1)[0]
        for item in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    }
    if not addresses:
        raise UnsafeTarget("hostname did not resolve")
    for value in addresses:
        address = ipaddress.ip_address(value)
        if not address.is_global:
            raise UnsafeTarget("non-public destination")
    return sorted(addresses)[0]


class _PinnedHTTPConnection(http.client.HTTPConnection):
    def connect(self):
        self.sock = socket.create_connection((self._connect_address, self.port), self.timeout, self.source_address)


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def connect(self):
        self.sock = socket.create_connection((self._connect_address, self.port), self.timeout, self.source_address)
        self.sock = self._context.wrap_socket(self.sock, server_hostname=self.host)


def _connection(host: str, port: int, https: bool):
    address = resolve_public(host, port)
    if https:
        connection = _PinnedHTTPSConnection(host, port, timeout=TIMEOUT, context=ssl.create_default_context())
    else:
        connection = _PinnedHTTPConnection(host, port, timeout=TIMEOUT)
    connection._connect_address = address
    return connection


def _read_bounded(response) -> bytes:
    raw = response.read(MAX_WIRE_BYTES + 1)
    if len(raw) > MAX_WIRE_BYTES:
        raise OSError("response body too large")
    if response.getheader("Content-Encoding", "").lower() == "gzip":
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as compressed:
            data = compressed.read(MAX_TEXT_BYTES + 1)
    else:
        data = raw
    if len(data) > MAX_TEXT_BYTES:
        raise OSError("decompressed response body too large")
    return data


def fetch(url: str, user_agent: str) -> tuple[int, str]:
    """GET a public URL with pinned resolution and bounded manual redirects."""
    current = url
    for _ in range(MAX_REDIRECTS + 1):
        parsed, port = _parts(current)
        host = parsed.hostname
        connection = None
        try:
            connection = _connection(host, port, parsed.scheme == "https")
            target = parsed.path or "/"
            if parsed.query:
                target += "?" + parsed.query
            connection.request("GET", target, headers={
                "User-Agent": user_agent,
                "Accept-Encoding": "gzip",
                "Accept": "text/html,text/plain,application/xhtml+xml",
            })
            response = connection.getresponse()
            status = response.status
            if status in (301, 302, 303, 307, 308):
                location = response.getheader("Location")
                response.read(MAX_WIRE_BYTES)
                if status >= 400 or not location:
                    return status, ""
                if _ >= MAX_REDIRECTS:
                    return 0, ""
                current = urljoin(current, location)
                continue
            if status >= 400:
                response.read(MAX_WIRE_BYTES)
                return status, ""
            content_type = response.getheader("Content-Type", "").split(";", 1)[0].lower()
            if content_type and not (content_type.startswith("text/") or content_type in ("application/xhtml+xml", "application/json")):
                response.read(MAX_WIRE_BYTES)
                return status, ""
            return status, _read_bounded(response).decode("utf-8", errors="replace")[:400_000]
        except (OSError, http.client.HTTPException, UnsafeTarget, ssl.SSLError):
            return 0, ""
        finally:
            if connection is not None:
                connection.close()
    return 0, ""
