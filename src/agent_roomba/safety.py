"""Path guards — refuse anything outside catalog + protected prefixes."""

from __future__ import annotations

import os
import sys
from pathlib import Path


class SafetyError(Exception):
    """Path failed a hard safety check."""


def _windows_protected() -> list[Path]:
    out: list[Path] = []
    for key in ("SystemRoot", "windir", "ProgramFiles", "ProgramFiles(x86)", "ProgramData"):
        raw = os.environ.get(key)
        if raw:
            out.append(Path(raw))
    for drive in ("C:\\", "C:/"):
        out.append(Path(drive))
    local = os.environ.get("LOCALAPPDATA")
    if local:
        # Never wipe whole LocalAppData — only catalog subtrees
        out.append(Path(local))
    appdata = os.environ.get("APPDATA")
    if appdata:
        out.append(Path(appdata))
    return out


def protected_prefixes() -> tuple[Path, ...]:
    """Exact paths that must never be purged as a whole."""
    home = Path.home()
    roots = [
        home,
        Path("/"),
        Path("/home"),
        Path("/Users"),
        Path("/var"),
        Path("/usr"),
        Path("/etc"),
        Path("/tmp"),
        Path("/private"),
    ]
    if sys.platform == "win32":
        roots.extend(_windows_protected())
    # Dedup resolved where possible
    seen: set[str] = set()
    out: list[Path] = []
    for p in roots:
        try:
            key = str(p.resolve()).lower() if p.exists() else str(p).lower()
        except OSError:
            key = str(p).lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(p)
    return tuple(out)


def assert_purgeable(path: Path, *, allowed_roots: set[Path]) -> Path:
    """
    Resolve path and ensure it is exactly one of allowed_roots
    (or equal after resolve). Refuse protected prefixes and short paths.
    """
    try:
        resolved = path.resolve()
    except OSError as exc:
        raise SafetyError(f"cannot resolve {path}: {exc}") from exc

    if resolved.parent == resolved:
        raise SafetyError(f"refuse filesystem root: {resolved}")

    # Must match an allow-listed catalog root exactly
    allowed_resolved: set[Path] = set()
    for root in allowed_roots:
        try:
            allowed_resolved.add(root.resolve())
        except OSError as exc:
            raise SafetyError(f"cannot resolve allow-list root {root}: {exc}") from exc

    if resolved not in allowed_resolved:
        raise SafetyError(
            f"path not in catalog allow-list after resolve: {resolved}"
        )

    # Refuse if the target IS a protected prefix (e.g. entire LOCALAPPDATA)
    for prot in protected_prefixes():
        try:
            prot_r = prot.resolve() if prot.exists() else prot
        except OSError:
            prot_r = prot
        if resolved == prot_r:
            raise SafetyError(f"refuse protected path: {resolved}")

    # Depth: at least 3 parts on Windows (C:/Users/x/...) or 3 on POSIX
    parts = resolved.parts
    min_parts = 3 if sys.platform == "win32" else 3
    if len(parts) < min_parts:
        raise SafetyError(f"path too shallow to purge safely: {resolved}")

    return resolved


def drop_nested(paths: list[Path]) -> list[Path]:
    """If both parent and child are listed, keep only the parent."""
    resolved: list[Path] = []
    for p in paths:
        try:
            resolved.append(p.resolve())
        except OSError:
            resolved.append(p)
    keep: list[Path] = []
    for p in sorted(resolved, key=lambda x: len(str(x))):
        if any(_is_relative_to(p, parent) for parent in keep):
            continue
        # If p is parent of something already in keep, replace children
        keep = [k for k in keep if not _is_relative_to(k, p)]
        keep.append(p)
    return keep


def _is_relative_to(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return child != parent
    except ValueError:
        return False
