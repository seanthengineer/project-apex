"""Compressed archive transfers: the CDN mirrors are asked for gzip and the decoded bytes are
exactly what an uncompressed transfer returns; the size limit still bounds the decoded body;
anything malformed is refused, never passed on. Jolpica requests are unchanged."""
import gzip
import os

import pytest

from apex.trackside import tracinginsights as ti

MIRROR_URL = ti.MIRRORS[0].format(year=2025) + "Japanese%20Grand%20Prix/Qualifying/drivers.json"
JOLPICA_URL = ti.JOLPICA.format(year=2025, round=3)
BODY = b'{"drivers": [' + b", ".join(b'{"dn": "%d"}' % i for i in range(500)) + b"]}"


class Response:
    def __init__(self, body, encoding=None):
        self.body = body
        self.headers = {} if encoding is None else {"Content-Encoding": encoding}

    def read(self, n=-1):
        return self.body if n < 0 else self.body[:n]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@pytest.fixture
def serve(monkeypatch):
    sent = []

    def install(body, encoding=None):
        def urlopen(request, timeout):
            sent.append({k.lower(): v for k, v in request.header_items()})
            return Response(body, encoding)
        monkeypatch.setattr(ti, "urlopen", urlopen)
        return sent
    return install


def test_mirror_transfers_ask_for_gzip_and_decode_to_the_identical_bytes(serve):
    sent = serve(gzip.compress(BODY), "gzip")
    assert ti._get(MIRROR_URL, 20) == BODY
    assert sent[0]["accept-encoding"] == "gzip"
    assert sent[0]["user-agent"] == ti.AGENT


def test_an_uncompressed_mirror_reply_is_accepted_unchanged(serve):
    serve(BODY)
    assert ti._get(MIRROR_URL, 20) == BODY
    serve(BODY, "identity")
    assert ti._get(MIRROR_URL, 20) == BODY


def test_jolpica_requests_are_unchanged(serve):
    sent = serve(BODY)
    assert ti._get(JOLPICA_URL, 20) == BODY
    assert "accept-encoding" not in sent[0]


def test_the_size_limit_bounds_the_decoded_body(serve, monkeypatch):
    monkeypatch.setattr(ti, "LIMIT", 1024)
    bomb = gzip.compress(b" " * (1024 + 1))
    assert len(bomb) < 1024
    serve(bomb, "gzip")
    with pytest.raises(ValueError, match="size limit"):
        ti._get(MIRROR_URL, 20)
    serve(gzip.compress(b" " * 1024), "gzip")             # exactly at the limit is fine
    assert ti._get(MIRROR_URL, 20) == b" " * 1024


def test_a_compressed_body_over_the_limit_on_the_wire_is_refused(serve, monkeypatch):
    monkeypatch.setattr(ti, "LIMIT", 1024)
    serve(gzip.compress(os.urandom(2048)), "gzip")
    with pytest.raises(ValueError, match="size limit"):
        ti._get(MIRROR_URL, 20)


@pytest.mark.parametrize("body", [
    b"not gzip at all",
    gzip.compress(BODY)[:-9],                                  # truncated
    gzip.compress(BODY) + b"trailing",                         # data after the stream
    gzip.compress(BODY)[:-8] + b"\0\0\0\0\0\0\0\0",            # wrong checksum and length
])
def test_malformed_compressed_bodies_are_refused(serve, body):
    serve(body, "gzip")
    with pytest.raises(ValueError):
        ti._get(MIRROR_URL, 20)


@pytest.mark.parametrize("encoding", ["br", "deflate", "gzip, br", "x-gzip"])
def test_unrequested_encodings_are_refused(serve, encoding):
    serve(BODY, encoding)
    with pytest.raises(ValueError):
        ti._get(MIRROR_URL, 20)


class Repeated(Response):
    """HTTP-style headers, where a field may appear more than once."""

    def __init__(self, body, *encodings):
        super().__init__(body)
        import email.message
        self.headers = email.message.Message()
        for encoding in encodings:
            self.headers["Content-Encoding"] = encoding        # appends, never replaces


@pytest.mark.parametrize("url, body, encodings", [
    (MIRROR_URL, gzip.compress(BODY), ("gzip", "br")),
    (MIRROR_URL, gzip.compress(BODY), ("gzip", "gzip")),
    (JOLPICA_URL, BODY, ("identity", "gzip")),
])
def test_every_encoding_header_is_checked(monkeypatch, url, body, encodings):
    monkeypatch.setattr(ti, "urlopen", lambda request, timeout: Repeated(body, *encodings))
    with pytest.raises(ValueError):
        ti._get(url, 20)


def test_repeated_identity_headers_are_harmless(monkeypatch):
    monkeypatch.setattr(ti, "urlopen", lambda request, timeout: Repeated(BODY, "identity", "identity"))
    assert ti._get(MIRROR_URL, 20) == BODY
