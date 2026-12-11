"""In-process scan progress for dashboard polling."""

from __future__ import annotations

import threading
import time
from typing import Any

_lock = threading.Lock()
_state: dict[str, Any] = {
    "running": False,
    "phase": "idle",
    "current": None,
    "done": 0,
    "total": 0,
    "pct": 0,
    "message": "",
    "updated_at": time.time(),
}


def reset(total: int) -> None:
    with _lock:
        _state.update(
            {
                "running": True,
                "phase": "scan",
                "current": None,
                "done": 0,
                "total": max(0, total),
                "pct": 0,
                "message": "starting",
                "updated_at": time.time(),
            }
        )


def update(
    *,
    current: str | None = None,
    done: int | None = None,
    message: str = "",
    clear_current: bool = False,
) -> None:
    with _lock:
        if clear_current:
            _state["current"] = None
        elif current is not None:
            _state["current"] = current
        if done is not None:
            _state["done"] = done
        total = int(_state.get("total") or 0)
        d = int(_state.get("done") or 0)
        _state["pct"] = int(100 * d / total) if total else 0
        if message:
            _state["message"] = message
        _state["updated_at"] = time.time()


def finish(message: str = "done") -> None:
    with _lock:
        _state["running"] = False
        _state["phase"] = "idle"
        _state["pct"] = 100
        _state["message"] = message
        _state["updated_at"] = time.time()


def snapshot() -> dict[str, Any]:
    with _lock:
        return dict(_state)
