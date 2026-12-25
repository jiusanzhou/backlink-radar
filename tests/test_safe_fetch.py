import gzip
from unittest import mock

from helpers import OfflineTestCase
import safe_fetch


class Response:
    def __init__(self, body=b"", headers=None):
        self.body = body
        self.headers = headers or {}

    def read(self, limit=-1):
        return self.body if limit < 0 else self.body[:limit]

    def getheader(self, name, default=None):
        return self.headers.get(name, default)


class SafeFetchTests(OfflineTestCase):
    def test_rejects_credentials_schemes_ports_and_private_addresses(self):
        for url in (
            "file:///etc/passwd",
            "https://user@example.com/",
            "https://example.com:80/",
            "https://example.com:8443/",
            "http://example.com:443/",
        ):
            with self.subTest(url=url), self.assertRaises(safe_fetch.UnsafeTarget):
                safe_fetch._parts(url)
        self.assertEqual(safe_fetch._parts("https://example.com/")[1], 443)
        self.assertEqual(safe_fetch._parts("http://example.com/")[1], 80)
        with mock.patch.object(safe_fetch.socket, "getaddrinfo", return_value=[(2, 1, 6, "", ("127.0.0.1", 443))]):
            with self.assertRaises(safe_fetch.UnsafeTarget):
                safe_fetch.resolve_public("localhost", 443)

    def test_connection_uses_validated_address_and_retains_original_host(self):
        with mock.patch.object(safe_fetch, "resolve_public", return_value="8.8.8.8"):
            connection = safe_fetch._connection("example.com", 443, True)
        self.assertEqual(connection.host, "example.com")
        self.assertEqual(connection._connect_address, "8.8.8.8")

    def test_wire_and_decompressed_body_limits(self):
        with mock.patch.object(safe_fetch, "MAX_WIRE_BYTES", 3):
            with self.assertRaises(OSError):
                safe_fetch._read_bounded(Response(b"four"))
        payload = gzip.compress(b"decompressed-data")
        with mock.patch.object(safe_fetch, "MAX_WIRE_BYTES", 1000), mock.patch.object(safe_fetch, "MAX_TEXT_BYTES", 5):
            with self.assertRaises(OSError):
                safe_fetch._read_bounded(Response(payload, {"Content-Encoding": "gzip"}))

    def test_redirects_are_validated_at_every_hop(self):
        class Connection:
            def request(self, *args, **kwargs):
                pass

            def getresponse(self):
                response = Response(b"", {"Location": "https://127.0.0.1/private"})
                response.status = 302
                return response

            def close(self):
                pass

        def connection(host, port, https):
            if host == "127.0.0.1":
                raise safe_fetch.UnsafeTarget("private")
            return Connection()

        with mock.patch.object(safe_fetch, "_connection", side_effect=connection):
            self.assertEqual(safe_fetch.fetch("https://example.com/start", "test-agent"), (0, ""))
