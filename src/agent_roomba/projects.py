"""Find stale project dependency folders (node_modules, .venv, target, …)."""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from pathlib import Path

from agent_roomba.sizes import format_bytes, measure_path

JUNK_NAMES = frozenset(
    {
        "node_modules",
        ".venv",
        "venv",
        "target",
        ".next",
        ".turbo",
        ".tox",
        "__pycache__",
        "Pods",
    }
)


@dataclass(frozen=True)
class ProjectJunk:
    path: str
    kind: str
    bytes_total: int
    project_mtime: float
    age_days: float

    @property
    def human(self) -> str:
        return format_bytes(self.bytes_total)


def _project_activity_mtime(project: Path) -> float:
    """Newest mtime in project excluding junk dirs — Furl-style heuristic."""
    newest = 0.0
    skip = JUNK_NAMES | {".git"}
    try:
        for dirpath, dirnames, filenames in os.walk(project):
            dirnames[:] = [d for d in dirnames if d not in skip]
            for name in filenames:
                fp = Path(dirpath) / name
                try:
                    newest = max(newest, fp.stat().st_mtime)
                except OSError:
                    continue
            # limit depth walk cost
            depth = Path(dirpath).relative_to(project).parts
            if len(depth) > 4:
                dirnames.clear()
    except OSError:
        pass
    if newest <= 0:
        try:
            newest = project.stat().st_mtime
        except OSError:
            newest = time.time()
    return newest


def scan_project_junk(
    roots: list[Path],
    *,
    older_than_days: float = 30.0,
    max_depth: int = 5,
) -> list[ProjectJunk]:
    now = time.time()
    hits: list[ProjectJunk] = []
    seen: set[str] = set()

    for root in roots:
        if not root.is_dir():
            continue
        root = root.resolve()
        for dirpath, dirnames, _filenames in os.walk(root):
            rel = Path(dirpath).relative_to(root)
            if len(rel.parts) > max_depth:
                dirnames.clear()
                continue
            # Don't descend into junk
            base = Path(dirpath).name
            if base in JUNK_NAMES:
                key = str(Path(dirpath).resolve()).lower()
                if key in seen:
                    dirnames.clear()
                    continue
                seen.add(key)
                project = Path(dirpath).parent
                activity = _project_activity_mtime(project)
                age = (now - activity) / 86400.0
                if age < older_than_days:
                    dirnames.clear()
                    continue
                m = measure_path(Path(dirpath))
                hits.append(
                    ProjectJunk(
                        path=str(Path(dirpath)),
                        kind=base,
                        bytes_total=m.bytes_total,
                        project_mtime=activity,
                        age_days=age,
                    )
                )
                dirnames.clear()
                continue
            dirnames[:] = [d for d in dirnames if d not in {".git"}]

    hits.sort(key=lambda h: h.bytes_total, reverse=True)
    return hits
