from __future__ import annotations

import http.server
import json
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from apicheck import check_contract, validate_schema


class _ApiHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        body = json.dumps({"status": "ok", "count": 3}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        return


class TestApiCheck(unittest.TestCase):
    def test_schema_validation_catches_bool_as_int_and_missing(self) -> None:
        errs = validate_schema({"count": True}, {"status": "str", "count": "int"})
        self.assertEqual(len(errs), 2)

    def test_loopback_contract_pass_and_fail(self) -> None:
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _ApiHandler)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            ok = check_contract(f"http://127.0.0.1:{port}", {"path": "/health", "expect_status": 200, "expect_schema": {"status": "str", "count": "int"}, "max_latency_ms": 2000})
            self.assertTrue(ok["passed"], msg=str(ok["errors"]))
            bad = check_contract(f"http://127.0.0.1:{port}", {"path": "/health", "expect_status": 201})
            self.assertFalse(bad["passed"])
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
