"""Small, dependency-free helpers shared by the radar scripts."""

from __future__ import annotations

import re
from urllib.parse import urlsplit


_HOST_RE = re.compile(r"[a-z0-9][a-z0-9.\-]*\.[a-z0-9\-]{2,}")


def text(value) -> str:
    """Return a trimmed string, treating missing CSV values as empty."""
    if value is None:
        return ""
    return str(value).strip()


def field(row: dict, name: str) -> str:
    return text(row.get(name))


def host_key(value) -> str:
    """Normalize a host for comparisons, without interpreting URLs."""
    host = text(value).lower().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    return host


def valid_host(value) -> bool:
    host = text(value).lower()
    if not host or ".." in host or any(c.isspace() for c in host):
        return False
    if not _HOST_RE.fullmatch(host):
        return False
    labels = host.rstrip(".").split(".")
    return all(label and not label.startswith("-") and not label.endswith("-") for label in labels)


def url_hostname(value) -> str:
    """Extract a normalized hostname from a URL or a bare host."""
    raw = text(value)
    if not raw:
        return ""
    candidate = raw if "://" in raw or raw.startswith("//") else "//" + raw
    try:
        return host_key(urlsplit(candidate).hostname or "")
    except ValueError:
        return ""


def valid_url(value) -> bool:
    """Accept absolute HTTP(S) URLs with a real hostname and no whitespace."""
    url = text(value)
    if not url or any(c.isspace() for c in url):
        return False
    try:
        parsed = urlsplit(url)
        if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
            return False
        # Accessing port validates malformed numeric ports as well.
        parsed.port
        return True
    except ValueError:
        return False
