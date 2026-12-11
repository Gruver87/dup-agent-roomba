"""Age / last-used helpers from filesystem mtimes."""

from __future__ import annotations

import time
from pathlib import Path


def path_mtime(path: Path) -> float | None:
    try:
        return float(path.stat().st_mtime)
    except OSError:
        return None


def newest_mtime(root: Path, *, max_files: int = 500) -> float | None:
    """Sample newest mtime under root (bounded walk for speed)."""
    if not root.exists():
        return None
    if root.is_file():
        return path_mtime(root)
    newest: float | None = None
    n = 0
    try:
        for p in root.rglob("*"):
            if not p.is_file():
                continue
            try:
                mt = p.stat().st_mtime
            except OSError:
                continue
            newest = mt if newest is None else max(newest, mt)
            n += 1
            if n >= max_files:
                break
    except OSError:
        return path_mtime(root)
    return newest if newest is not None else path_mtime(root)


def age_days(mtime: float | None, *, now: float | None = None) -> float | None:
    if mtime is None:
        return None
    t = now if now is not None else time.time()
    return max(0.0, (t - mtime) / 86400.0)


def stale_label(days: float | None, *, unused_after: float = 30.0) -> str:
    if days is None:
        return "unknown"
    if days >= unused_after:
        return "stale"
    if days < 7:
        return "recent"
    return "aging"
