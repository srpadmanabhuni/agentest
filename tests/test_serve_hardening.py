"""The OTLP receiver rejects malformed or oversized bodies with a 4xx instead of failing the request handler."""
from __future__ import annotations

import gzip
import http.client
import json
import threading

from agentest.standards import serve


def _post(port, body, headers):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.request("POST", "/v1/traces", body=body, headers=headers)
    r = c.getresponse()
    r.read()
    c.close()
    return r.status


def test_bad_bodies_get_4xx(tmp_path, monkeypatch):
    monkeypatch.setattr(serve, "MAX_BODY", 1024)
    srv = serve.make_server(tmp_path, port=0)
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        js = {"Content-Type": "application/json"}
        assert _post(port, b"not gzip", {**js, "Content-Encoding": "gzip"}) == 400
        assert _post(port, gzip.compress(b"{" + b" " * 100_000 + b"}"), {**js, "Content-Encoding": "gzip"}) == 413
        assert _post(port, b"[]", js) == 400
        assert _post(port, gzip.compress(b"{}"), {**js, "Content-Encoding": "gzip"}) == 200
        assert _post(port, json.dumps({"resourceSpans": []}).encode(), js) == 200
    finally:
        srv.shutdown()
        srv.server_close()
