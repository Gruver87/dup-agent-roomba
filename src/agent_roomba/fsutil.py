"""Safe remove: Recycle Bin by default, hard delete only with force_hard."""

from __future__ import annotations

import os
import shutil
import stat
import sys
from pathlib import Path

from agent_roomba.guards import looks_like_credential

# Windows IO_REPARSE_TAG_MOUNT_POINT (directory junction).
_IO_REPARSE_TAG_MOUNT_POINT = 0xA0000003


class RemoveError(Exception):
    pass


def _is_junction_or_reparse(path: Path) -> bool:
    """Windows junctions are not always Path.is_symlink(); never follow them out."""
    if path.is_symlink():
        return True
    if sys.platform != "win32":
        return False
    isjunction = getattr(os.path, "isjunction", None)
    if callable(isjunction):
        try:
            return bool(isjunction(path))
        except OSError:
            return False
    # Python 3.11: no os.path.isjunction — inspect reparse tag via lstat.
    try:
        st = os.lstat(path)
    except OSError:
        return False
    mode = getattr(st, "st_mode", 0)
    if mode & stat.S_IFLNK:
        return True
    reparse_tag = getattr(st, "st_reparse_tag", 0) or 0
    file_attr = getattr(st, "st_file_attributes", 0) or 0
    # FILE_ATTRIBUTE_REPARSE_POINT = 0x400
    if file_attr & 0x400:
        return True
    return reparse_tag == _IO_REPARSE_TAG_MOUNT_POINT


def _under_root(child: Path, root: Path) -> bool:
    try:
        child.resolve().relative_to(root.resolve())
        return True
    except (ValueError, OSError):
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


def _scan_sensitive_children(root: Path) -> list[str]:
    """Shallow+deep scan for credentials/junctions without following reparse points."""
    hits: list[str] = []
    try:
        stack = [root]
        while stack:
            cur = stack.pop()
            try:
                with os.scandir(cur) as it:
                    for entry in it:
                        try:
                            p = Path(entry.path)
                            if looks_like_credential(p):
                                hits.append(f"credential:{p.name}")
                                continue
                            if entry.is_symlink() or (
                                sys.platform == "win32" and _is_junction_or_reparse(p)
                            ):
                                hits.append(f"junction:{p.name}")
                                continue
                            if entry.is_dir(follow_symlinks=False):
                                stack.append(p)
                        except OSError:
                            continue
            except OSError:
                continue
    except OSError:
        return hits
    return hits


def _walk_children_no_follow(root: Path) -> list[Path]:
    """Depth-first listing without descending into junctions/symlinks."""
    out: list[Path] = []
    stack: list[Path] = [root]
    while stack:
        cur = stack.pop()
        try:
            with os.scandir(cur) as it:
                entries = list(it)
        except OSError:
            continue
        for entry in entries:
            try:
                p = Path(entry.path)
                if entry.is_symlink() or (
                    sys.platform == "win32" and _is_junction_or_reparse(p)
                ):
                    out.append(p)
                    continue
                if entry.is_dir(follow_symlinks=False):
                    stack.append(p)
                out.append(p)
            except OSError:
                continue
    # deepest-first
    out.sort(key=lambda p: len(p.parts), reverse=True)
    return out


def clear_tree_best_effort(path: Path, *, force_hard: bool = False) -> list[str]:
    """
    Remove path best-effort. Prefer whole-root Recycle Bin (one Undo item).
    Locked files / credentials / junctions are skipped, not fatal.
    Never follows directory junctions (R03).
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

    # R04: refuse whole-root recycle when credential/junction children exist.
    sensitive = _scan_sensitive_children(path)
    if sensitive and not force_hard:
        notes.append(
            "root recycle refused (credential/junction children) — per-child path: "
            + ", ".join(sensitive[:8])
        )
    elif not force_hard and not sensitive:
        try:
            mode = remove_path(path, force_hard=False)
            notes.append(f"{mode}: {path}")
            return notes
        except RemoveError as exc:
            notes.append(f"root recycle failed, falling back per-child: {exc}")

    skipped_sensitive = bool(sensitive)
    root_resolved = path.resolve()
    for child in _walk_children_no_follow(path):
        try:
            if looks_like_credential(child):
                notes.append(f"skip (credential): {child}")
                skipped_sensitive = True
                continue
            if _is_junction_or_reparse(child):
                notes.append(f"skip (junction): {child}")
                skipped_sensitive = True
                continue
            if not _under_root(child, root_resolved):
                notes.append(f"skip (outside root): {child}")
                skipped_sensitive = True
                continue
            if child.is_file() or child.is_symlink():
                remove_path(child, force_hard=force_hard)
            elif child.is_dir():
                try:
                    child.rmdir()
                except OSError:
                    if force_hard and not skipped_sensitive:
                        try:
                            shutil.rmtree(child, ignore_errors=True)
                        except OSError:
                            pass
        except RemoveError as exc:
            notes.append(str(exc))
        except OSError as exc:
            notes.append(f"skip {child}: {exc}")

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
