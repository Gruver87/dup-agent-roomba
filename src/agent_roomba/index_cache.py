"""SQLite size index — skip re-walking unchanged trees."""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path

from agent_roomba.audit import audit_dir
from agent_roomba.sizes import PathSize, measure_path


def _db_path() -> Path:
    return audit_dir() / "size_index.sqlite3"


def _connect() -> sqlite3.Connection:
    path = _db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS sizes (
            path TEXT PRIMARY KEY,
            mtime REAL NOT NULL,
            bytes_total INTEGER NOT NULL,
            file_count INTEGER NOT NULL,
            dir_count INTEGER NOT NULL,
            checked_at REAL NOT NULL
        )
        """
    )
    return conn


def invalidate(path: Path | str) -> None:
    """Drop cached size for a path (call after purge)."""
    try:
        p = Path(path)
        key = str(p.resolve()) if p.exists() else str(p)
    except OSError:
        key = str(path)
    conn = _connect()
    try:
        conn.execute("DELETE FROM sizes WHERE path=?", (key,))
        conn.commit()
    finally:
        conn.close()


def invalidate_many(paths: list[Path] | tuple[Path, ...]) -> None:
    for p in paths:
        invalidate(p)


def measure_cached(
    root: Path,
    *,
    max_files: int | None = None,
    ttl_seconds: float = 3600.0,
    force: bool = False,
) -> PathSize:
    """Return cached size if root mtime unchanged and TTL fresh."""
    try:
        st = root.stat()
        mtime = float(st.st_mtime)
    except OSError:
        return measure_path(root, max_files=max_files)

    key = str(root.resolve()) if root.exists() else str(root)
    now = time.time()
    conn = _connect()
    try:
        if not force:
            row = conn.execute(
                "SELECT mtime, bytes_total, file_count, dir_count, checked_at FROM sizes WHERE path=?",
                (key,),
            ).fetchone()
            if row:
                c_mtime, bytes_total, file_count, dir_count, checked_at = row
                if abs(c_mtime - mtime) < 1e-6 and (now - checked_at) < ttl_seconds:
                    return PathSize(
                        path=root,
                        bytes_total=int(bytes_total),
                        file_count=int(file_count),
                        dir_count=int(dir_count),
                        errors=(),
                        truncated=False,
                    )
        measured = measure_path(root, max_files=max_files)
        conn.execute(
            """
            INSERT INTO sizes(path, mtime, bytes_total, file_count, dir_count, checked_at)
            VALUES(?,?,?,?,?,?)
            ON CONFLICT(path) DO UPDATE SET
              mtime=excluded.mtime,
              bytes_total=excluded.bytes_total,
              file_count=excluded.file_count,
              dir_count=excluded.dir_count,
              checked_at=excluded.checked_at
            """,
            (
                key,
                mtime,
                measured.bytes_total,
                measured.file_count,
                measured.dir_count,
                now,
            ),
        )
        conn.commit()
        return measured
    finally:
        conn.close()
