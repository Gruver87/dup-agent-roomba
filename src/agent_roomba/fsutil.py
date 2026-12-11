"""Safe remove: Recycle Bin by default, hard delete only with force_hard."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from agent_roomba.guards import looks_like_credential


class RemoveError(Exception):
    pass


def _is_junction_or_reparse(path: Path) -> bool:
    """Windows junctions are not always Path.is_symlink(); never follow them out."""
    if path.is_symlink():
        return True
    if sys.platform == "win32":
        try:
            return bool(os.path.isjunction(path))
        except OSError:
            return False
    return False


def remove_path(path: Path, *, force_hard: bool = False) -> str:
    """
    Remove file or directory.
    Returns mode used: 'recycle' | 'hard'.
    """
    if looks_like_credential(path):
        raise RemoveError(f"credential path refused: {path}")
    if not path.exists() and not path.is_symlink() and not _is_junction_or_reparse(path):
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
            if _is_junction_or_reparse(path):
                os.rmdir(path)
            else:
                shutil.rmtree(path)
        else:
            raise RemoveError(f"unknown node type: {path}")
    except OSError as exc:
        raise RemoveError(f"hard delete failed for {path}: {exc}") from exc


def clear_tree_best_effort(path: Path, *, force_hard: bool = False) -> list[str]:
    """
    Remove path best-effort. Prefer whole-root Recycle Bin (one Undo item).
    Locked files / credentials / junctions are skipped, not fatal.
    """
    notes: list[str] = []
    if looks_like_credential(path):
        notes.append(f"skip (credential): {path}")
        return notes
    if not path.exists() and not path.is_symlink():
        notes.append(f"already gone: {path}")
        return notes
    if path.is_file() or path.is_symlink() or _is_junction_or_reparse(path):
        try:
            notes.append(f"{remove_path(path, force_hard=force_hard)}: {path}")
        except RemoveError as exc:
            notes.append(str(exc))
        return notes

    # Prefer one Recycle Bin entry for the whole root (clear Undo story).
    if not force_hard:
        try:
            mode = remove_path(path, force_hard=False)
            notes.append(f"{mode}: {path}")
            return notes
        except RemoveError as exc:
            notes.append(f"root recycle failed, falling back per-child: {exc}")

    # Deepest-first file/dir purge so parents become empty
    try:
        entries = sorted(path.rglob("*"), key=lambda p: len(p.parts), reverse=True)
    except OSError as exc:
        notes.append(f"walk failed {path}: {exc}")
        entries = []

    skipped_sensitive = False
    for child in entries:
        try:
            if looks_like_credential(child):
                notes.append(f"skip (credential): {child}")
                skipped_sensitive = True
                continue
            if _is_junction_or_reparse(child):
                notes.append(f"skip (junction): {child}")
                skipped_sensitive = True
                continue
            if child.is_file() or child.is_symlink():
                remove_path(child, force_hard=force_hard)
            elif child.is_dir():
                try:
                    child.rmdir()
                except OSError:
                    # Never rmtree over a dir that may still hold skipped secrets/junctions
                    if force_hard and not skipped_sensitive:
                        try:
                            shutil.rmtree(child, ignore_errors=True)
                        except OSError:
                            pass
        except RemoveError as exc:
            notes.append(str(exc))
        except OSError as exc:
            notes.append(f"skip {child}: {exc}")

    # Try remove root itself — refuse hard rmtree if sensitive children were skipped
    try:
        if not path.exists():
            notes.append(f"cleared: {path}")
        elif skipped_sensitive:
            notes.append(f"root left (partial): {path} (credential/junction retained)")
        else:
            notes.append(f"{remove_path(path, force_hard=force_hard)}: {path}")
    except RemoveError as exc:
        notes.append(f"root left (partial): {path} ({exc})")
    return notes
