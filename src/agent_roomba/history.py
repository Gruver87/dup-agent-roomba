"""Freed-space history from local audit.jsonl."""

from __future__ import annotations

import json
import time
from pathlib import Path

from agent_roomba.audit import audit_log_path
from agent_roomba.sizes import format_bytes


def load_events(*, limit: int = 500) -> list[dict]:
    path = audit_log_path()
    if not path.exists():
        return []
    out: list[dict] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    for line in lines[-limit:]:
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def freed_summary(*, days: int = 30) -> dict:
    now = time.time()
    cutoff = now - days * 86400
    events = load_events()
    total = 0
    by_day: dict[str, int] = {}
    rows: list[dict] = []
    for ev in events:
        ts = ev.get("ts") or ""
        # parse ISO loosely
        try:
            # 2026-12-10T22:00:00+00:00
            from datetime import datetime

            dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
            epoch = dt.timestamp()
            day = dt.date().isoformat()
        except (TypeError, ValueError):
            continue
        if epoch < cutoff:
            continue
        event = ev.get("event")
        freed = 0
        if event == "purge":
            freed = int(ev.get("bytes") or 0)
        elif event == "purge_adapter":
            # details only — no reliable bytes; skip or 0
            freed = 0
        elif event == "empty_recycle_bin":
            freed = int(ev.get("before_bytes") or 0)
        if freed <= 0 and event not in ("purge", "empty_recycle_bin", "purge_adapter"):
            continue
        total += freed
        by_day[day] = by_day.get(day, 0) + freed
        rows.append(
            {
                "ts": ts,
                "event": event,
                "target_id": ev.get("target_id"),
                "bytes": freed,
                "human": format_bytes(freed) if freed else "—",
            }
        )
    return {
        "days": days,
        "bytes_total": total,
        "human_total": format_bytes(total),
        "by_day": [{"day": d, "bytes": by_day[d], "human": format_bytes(by_day[d])} for d in sorted(by_day)],
        "recent": list(reversed(rows[-40:])),
        "note_ru": f"За {days} дн. по audit освобождено ≈ {format_bytes(total)} (где размер известен).",
        "note_en": f"Last {days}d from audit freed ≈ {format_bytes(total)} (where size is known).",
    }
