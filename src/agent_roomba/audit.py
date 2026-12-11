"""Append-only local audit log for real purges (no network)."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def audit_dir() -> Path:
    override = os.environ.get("AGENT_ROOMBA_HOME")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".agent-roomba"


def audit_log_path() -> Path:
    return audit_dir() / "audit.jsonl"


def append_audit(event: dict[str, Any]) -> Path:
    """Write one JSON line. Fail soft — never block purge success on log I/O."""
    path = audit_log_path()
    payload = {
        "ts": datetime.now(timezone.utc).isoformat(),
        **event,
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload, ensure_ascii=False) + "\n")
    except OSError:
        pass
    return path
