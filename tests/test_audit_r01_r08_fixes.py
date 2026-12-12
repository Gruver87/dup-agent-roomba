"""Regression gates for Roomba audit R01–R08 / R11 (not PASS)."""

from __future__ import annotations

import json
import os
from io import BytesIO
from pathlib import Path
from unittest.mock import MagicMock

import pytest

import agent_roomba.dashboard.server as server
from agent_roomba.adapters.docker import _docker_host_is_remote
from agent_roomba.audit import AuditError, ensure_audit_writable
from agent_roomba.fsutil import clear_tree_best_effort
from agent_roomba.purge import PurgeError, purge_target


class _FakeHandler(server.DashboardHandler):
    def __init__(self, headers: dict[str, str], body: bytes = b"{}"):
        self.headers = headers  # type: ignore[assignment]
        self.rfile = BytesIO(body)
        self.wfile = BytesIO()
        self._status = None
        self.server = MagicMock()
        self.server.server_address = ("127.0.0.1", 8788)

    def send_response(self, code, message=None):  # noqa: ANN001
        self._status = code

    def send_header(self, keyword, value):  # noqa: ANN001
        pass

    def end_headers(self):
        pass

    def address_string(self):
        return "127.0.0.1"


def test_r01_evil_origin_refused():
    token = server._DASH_TOKEN
    body = json.dumps({"target": "pip", "dry_run": True}).encode()
    h = _FakeHandler(
        {
            "Content-Type": "application/json",
            "Content-Length": str(len(body)),
            "X-Roomba-Token": token,
            "Origin": "http://localhost.evil.tld",
            "Host": "127.0.0.1:8788",
        },
        body,
    )
    h.path = "/api/purge"
    h.command = "POST"
    h.do_POST()
    assert h._status == 403


def test_r01_prefix_127_evil_refused():
    assert server._loopback_origin("http://127.0.0.1.evil.tld") is False
    assert server._loopback_origin("http://127.0.0.1:8788") is True
    assert server._loopback_host_header("evil.com", port=8788) is False
    assert server._loopback_host_header("127.0.0.1:8788", port=8788) is True


def test_r01_missing_origin_refused():
    token = server._DASH_TOKEN
    body = json.dumps({"target": "pip", "dry_run": True}).encode()
    h = _FakeHandler(
        {
            "Content-Type": "application/json",
            "Content-Length": str(len(body)),
            "X-Roomba-Token": token,
            "Host": "127.0.0.1:8788",
        },
        body,
    )
    h.path = "/api/purge"
    h.command = "POST"
    h.do_POST()
    assert h._status == 403


def test_r02_adapter_cannot_bypass_empty_catalog(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    docs = tmp_path / "Documents"
    docs.mkdir()
    monkeypatch.setenv("OLLAMA_MODELS", str(docs))
    monkeypatch.delenv("AGENT_ROOMBA_ALLOW_ENV_ROOT", raising=False)
    monkeypatch.setenv("AGENT_ROOMBA_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.setattr("agent_roomba.catalog._home", lambda: tmp_path / "nohome")
    monkeypatch.setattr(
        "agent_roomba.adapters.ollama.OllamaAdapter.available",
        lambda self: True,
    )
    with pytest.raises(PurgeError, match="validated catalog roots"):
        purge_target("ollama", dry_run=True, confirm_yes=False)


def test_r04_default_recycle_skips_credential_child(tmp_path: Path):
    root = tmp_path / "cache"
    root.mkdir()
    secret = root / ".env"
    secret.write_text("KEY=1", encoding="utf-8")
    (root / "ok.txt").write_text("x", encoding="utf-8")
    notes = clear_tree_best_effort(root, force_hard=False)
    assert any("credential" in n or "refused" in n for n in notes)
    assert secret.exists()


def test_r08_http_docker_host_remote(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DOCKER_HOST", "http://prod:2375")
    assert _docker_host_is_remote() is True
    monkeypatch.setenv("DOCKER_HOST", "npipe:////./pipe/docker_engine")
    monkeypatch.delenv("DOCKER_CONTEXT", raising=False)
    assert _docker_host_is_remote() is False
    monkeypatch.delenv("DOCKER_HOST", raising=False)
    monkeypatch.setenv("DOCKER_CONTEXT", "prod-remote")
    assert _docker_host_is_remote() is True


def test_r11_audit_unwritable_refuses(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    blocked = tmp_path / "blocked"
    blocked.mkdir()
    # Point audit at a file path used as directory parent that we make unwritable via file
    monkeypatch.setenv("AGENT_ROOMBA_HOME", str(blocked / "notadir"))
    (blocked / "notadir").write_text("x", encoding="utf-8")
    with pytest.raises(AuditError):
        ensure_audit_writable()
