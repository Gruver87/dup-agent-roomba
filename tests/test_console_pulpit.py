"""Console pulpit: ready=false, scratch, frame headers (never PASS)."""

from __future__ import annotations

import json
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer

from agent_roomba.dashboard import server as dash
from agent_roomba.dashboard.server import DashboardHandler, scratch_map


class ConsolePulpitTests(unittest.TestCase):
    def test_scratch_ready_false(self) -> None:
        m = scratch_map()
        self.assertTrue(m["ok"])
        self.assertIs(m["ready"], False)
        self.assertIn("roomba_home", m)
        low = json.dumps(m).lower()
        self.assertIn("not pass", low)

    def test_health_ready_false_and_frame_headers(self) -> None:
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), DashboardHandler)
        port = httpd.server_address[1]
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            conn = HTTPConnection("127.0.0.1", port, timeout=5)
            conn.request("GET", "/api/health", headers={"Host": f"127.0.0.1:{port}"})
            res = conn.getresponse()
            headers = {k.lower(): v for k, v in res.getheaders()}
            body = json.loads(res.read().decode("utf-8"))
            self.assertEqual(res.status, 200)
            self.assertIs(body.get("ready"), False)
            self.assertTrue(body.get("ok"))
            self.assertIn("scratch", body)
            self.assertEqual(headers.get("x-frame-options"), "DENY")
            conn.close()

            # POST browse without token → 403
            conn = HTTPConnection("127.0.0.1", port, timeout=5)
            payload = b"{}"
            conn.request(
                "POST",
                "/api/browse-folder",
                body=payload,
                headers={
                    "Host": f"127.0.0.1:{port}",
                    "Content-Type": "application/json",
                    "Content-Length": str(len(payload)),
                },
            )
            res = conn.getresponse()
            bad = json.loads(res.read().decode("utf-8"))
            self.assertEqual(res.status, 403)
            conn.close()
        finally:
            httpd.shutdown()
            httpd.server_close()


if __name__ == "__main__":
    unittest.main()
