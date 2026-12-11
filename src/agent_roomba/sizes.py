"""Fast directory sizing via os.scandir (no symlink follow)."""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PathSize:
    path: Path
    bytes_total: int
    file_count: int
    dir_count: int
    errors: tuple[str, ...]
    truncated: bool = False


def format_bytes(n: int) -> str:
    if n < 0:
        return "0 B"
    units = ("B", "KB", "MB", "GB", "TB", "PB")
    value = float(n)
    for unit in units:
        if value < 1024.0 or unit == units[-1]:
            if unit == "B":
                return f"{int(value)} {unit}"
            return f"{value:.1f} {unit}"
        value /= 1024.0
    return f"{n} B"


def measure_path(
    root: Path,
    *,
    on_progress: Callable[[int, int], None] | None = None,
    max_files: int | None = None,
    progress_every: int = 5000,
) -> PathSize:
    """
    Sum regular file sizes under root.
    Symlinks are never followed. Optional max_files marks truncated=True.
    """
    if not root.exists():
        return PathSize(
            path=root, bytes_total=0, file_count=0, dir_count=0, errors=()
        )

    if root.is_file() or root.is_symlink():
        try:
            if root.is_symlink():
                return PathSize(
                    path=root,
                    bytes_total=0,
                    file_count=0,
                    dir_count=0,
                    errors=("symlink skipped (not followed)",),
                )
            return PathSize(
                path=root,
                bytes_total=int(root.stat().st_size),
                file_count=1,
                dir_count=0,
                errors=(),
            )
        except OSError as exc:
            return PathSize(
                path=root, bytes_total=0, file_count=0, dir_count=0, errors=(str(exc),)
            )

    total = 0
    files = 0
    dirs = 0
    errors: list[str] = []
    truncated = False
    stack = [root]

    while stack:
        current = stack.pop()
        try:
            with os.scandir(current) as it:
                for entry in it:
                    try:
                        if entry.is_symlink():
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            dirs += 1
                            stack.append(Path(entry.path))
                        elif entry.is_file(follow_symlinks=False):
                            try:
                                total += int(entry.stat(follow_symlinks=False).st_size)
                            except OSError as exc:
                                errors.append(f"{entry.path}: {exc}")
                                continue
                            files += 1
                            if on_progress and files % progress_every == 0:
                                on_progress(files, total)
                            if max_files is not None and files >= max_files:
                                truncated = True
                                stack.clear()
                                break
                    except OSError as exc:
                        errors.append(f"{entry.path}: {exc}")
        except OSError as exc:
            errors.append(f"{current}: {exc}")

    return PathSize(
        path=root,
        bytes_total=total,
        file_count=files,
        dir_count=dirs,
        errors=tuple(errors[:30]),
        truncated=truncated,
    )
