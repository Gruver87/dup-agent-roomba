"""Dashboard mutation CSRF / Content-Type gates."""

from __future__ import annotations

import json
from io import BytesIO

import agent_roomba.dashboard.server as server


class _FakeHandler(server.DashboardHandler):
    def __init__(self, headers: dict[str, str], body: bytes = b"{}"):
        self.headers = headers  # type: ignore[assignment]
        self.rfile = BytesIO(body)
        self.wfile = BytesIO()
        self._status = None
        self._sent: list[tuple] = []

    def send_response(self, code, message=None):  # noqa: ANN001
        self._status = code

    def send_header(self, keyword, value):  # noqa: ANN001
        self._sent.append((keyword, value))

    def end_headers(self):
        pass

    def address_string(self):
        return "127.0.0.1"


def test_post_without_token_refused():
    h = _FakeHandler({"Content-Type": "application/json", "Content-Length": "2"}, b"{}")
    h.path = "/api/purge"
    h.command = "POST"
    h.do_POST()
    assert h._status == 403


def test_post_with_token_ok_dry_run():
    from unittest.mock import MagicMock

    token = server._DASH_TOKEN
    body = json.dumps({"target": "pip", "dry_run": True}).encode()
    h = _FakeHandler(
        {
            "Content-Type": "application/json",
            "Content-Length": str(len(body)),
            "X-Roomba-Token": token,
            "Origin": "http://127.0.0.1:8788",
            "Host": "127.0.0.1:8788",
        },
        body,
    )
    h.server = MagicMock()
    h.server.server_address = ("127.0.0.1", 8788)
    h.path = "/api/purge"
    h.command = "POST"
    h.do_POST()
    assert h._status == 200


def test_text_plain_refused():
    token = server._DASH_TOKEN
    h = _FakeHandler(
        {
            "Content-Type": "text/plain",
            "Content-Length": "2",
            "X-Roomba-Token": token,
        },
        b"{}",
    )
    h.path = "/api/purge"
    h.command = "POST"
    h.do_POST()
    assert h._status == 403


def test_non_loopback_host_refused():
    try:
        server.run_dashboard(host="0.0.0.0", port=8799, open_browser=False)
        raised = False
    except ValueError as exc:
        raised = True
        assert "localhost" in str(exc).lower()
    assert raised
