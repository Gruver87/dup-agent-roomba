"""Append-only local audit log for real purges (no network)."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class AuditError(Exception):
    """Audit sink unavailable — refuse destructive work (R11)."""


def audit_dir() -> Path:
    override = os.environ.get("AGENT_ROOMBA_HOME")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".agent-roomba"


def audit_log_path() -> Path:
    return audit_dir() / "audit.jsonl"


def ensure_audit_writable() -> Path:
    """Fail-closed probe before destructive ops. Returns audit log path."""
    path = audit_log_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except OSError:
                pass
    except OSError as exc:
        raise AuditError(f"refuse: audit log not writable ({path}): {exc}") from exc
    return path


def append_audit(event: dict[str, Any]) -> tuple[Path, bool]:
    """Write one JSON line. Returns (path, wrote_ok)."""
    path = audit_log_path()
    payload = {
        "ts": datetime.now(timezone.utc).isoformat(),
        **event,
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(payload, ensure_ascii=False) + "\n"
        with path.open("a", encoding="utf-8") as fh:
            fh.write(line)
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except OSError:
                pass
        return path, True
    except OSError:
        return path, False
