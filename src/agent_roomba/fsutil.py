"""Safe remove: Recycle Bin by default, hard delete only with force_hard."""

from __future__ import annotations

import shutil
from pathlib import Path


class RemoveError(Exception):
    pass


def remove_path(path: Path, *, force_hard: bool = False) -> str:
    """
    Remove file or directory.
    Returns mode used: 'recycle' | 'hard'.
    """
    if not path.exists() and not path.is_symlink():
        raise RemoveError(f"path does not exist: {path}")

    if force_hard:
        _hard_remove(path)
        return "hard"

    try:
        from send2trash import send2trash
    except ImportError as exc:
        raise RemoveError(
            "send2trash is required for Recycle Bin deletes; "
            "pip install send2trash  OR  pass --force-hard"
        ) from exc

    try:
        send2trash(str(path))
        return "recycle"
    except Exception as exc:  # send2trash raises OSError / various
        raise RemoveError(f"recycle failed for {path}: {exc}") from exc


def _hard_remove(path: Path) -> None:
    try:
        if path.is_symlink() or path.is_file():
            path.unlink()
        elif path.is_dir():
            shutil.rmtree(path)
        else:
            raise RemoveError(f"unknown node type: {path}")
    except OSError as exc:
        raise RemoveError(f"hard delete failed for {path}: {exc}") from exc


def clear_tree_best_effort(path: Path, *, force_hard: bool = False) -> list[str]:
    """
    Remove children under path (best-effort). Locked files are skipped, not fatal.
    Tries to recycle/remove the root afterward if empty-ish.
    """
    notes: list[str] = []
    if not path.exists():
        notes.append(f"already gone: {path}")
        return notes
    if path.is_file() or path.is_symlink():
        try:
            notes.append(f"{remove_path(path, force_hard=force_hard)}: {path}")
        except RemoveError as exc:
            notes.append(str(exc))
        return notes

    # Deepest-first file/dir purge so parents become empty
    try:
        entries = sorted(path.rglob("*"), key=lambda p: len(p.parts), reverse=True)
    except OSError as exc:
        notes.append(f"walk failed {path}: {exc}")
        entries = []

    for child in entries:
        try:
            if child.is_file() or child.is_symlink():
                remove_path(child, force_hard=force_hard)
            elif child.is_dir():
                try:
                    child.rmdir()
                except OSError:
                    if force_hard:
                        try:
                            shutil.rmtree(child, ignore_errors=True)
                        except OSError:
                            pass
        except RemoveError as exc:
            notes.append(str(exc))
        except OSError as exc:
            notes.append(f"skip {child}: {exc}")

    # Try remove root itself
    try:
        if path.exists():
            notes.append(f"{remove_path(path, force_hard=force_hard)}: {path}")
        else:
            notes.append(f"cleared: {path}")
    except RemoveError as exc:
        notes.append(f"root left (partial): {path} ({exc})")
    return notes
