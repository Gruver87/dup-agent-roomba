"""Discover agent git worktrees (Claude / Cursor / Codex)."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

from agent_roomba.sizes import format_bytes, measure_path


@dataclass(frozen=True)
class WorktreeHit:
    path: str
    branch: str
    kind: str
    bytes_total: int

    @property
    def human(self) -> str:
        return format_bytes(self.bytes_total)


def _git_worktree_list(repo: Path) -> list[tuple[str, str]]:
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), "worktree", "list", "--porcelain"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    if proc.returncode != 0:
        return []
    hits: list[tuple[str, str]] = []
    path = ""
    branch = ""
    for line in proc.stdout.splitlines():
        if line.startswith("worktree "):
            if path:
                hits.append((path, branch))
            path = line[len("worktree ") :].strip()
            branch = ""
        elif line.startswith("branch "):
            branch = line[len("branch ") :].strip()
    if path:
        hits.append((path, branch))
    return hits


def scan_worktrees(roots: list[Path] | None = None) -> list[WorktreeHit]:
    """
    Scan common agent worktree locations + optional project roots.
    Does not delete — list only (purge via `git worktree remove` in CLI).
    """
    home = Path.home()
    candidates: list[tuple[str, Path]] = [
        ("cursor", home / ".cursor" / "worktrees"),
        ("codex", home / ".codex" / "worktrees"),
    ]
    out: list[WorktreeHit] = []
    seen: set[str] = set()

    for kind, base in candidates:
        if not base.is_dir():
            continue
        for child in base.rglob("*"):
            if not child.is_dir():
                continue
            # Heuristic: directory that is a git worktree has .git file
            gitfile = child / ".git"
            if not gitfile.exists():
                continue
            key = str(child.resolve()).lower()
            if key in seen:
                continue
            seen.add(key)
            m = measure_path(child)
            out.append(
                WorktreeHit(
                    path=str(child),
                    branch="",
                    kind=kind,
                    bytes_total=m.bytes_total,
                )
            )

    for root in roots or []:
        if not (root / ".git").exists():
            continue
        for path, branch in _git_worktree_list(root):
            p = Path(path)
            # Skip main worktree (usually the root itself)
            try:
                if p.resolve() == root.resolve():
                    continue
            except OSError:
                pass
            key = str(p).lower()
            if key in seen:
                continue
            seen.add(key)
            # Claude often uses .claude/worktrees inside repo
            kind = "claude" if ".claude" in path.replace("\\", "/").lower() else "git"
            m = measure_path(p) if p.exists() else measure_path(Path("."))
            bytes_total = m.bytes_total if p.exists() else 0
            out.append(
                WorktreeHit(
                    path=path, branch=branch, kind=kind, bytes_total=bytes_total
                )
            )

    # Also find .claude/worktrees folders under home Desktop/common — skip heavy walk
    # User can pass --root

    out.sort(key=lambda h: h.bytes_total, reverse=True)
    return out


def remove_worktree(path: str, *, dry_run: bool, force: bool = False) -> str:
    p = Path(path)
    parent = p
    # Find a git common dir by walking up
    probe = p if p.is_dir() else p.parent
    repo = None
    for _ in range(8):
        if (probe / ".git").exists():
            # If .git is a file, this is a linked worktree — find main
            repo = probe
            break
        if probe.parent == probe:
            break
        probe = probe.parent
    if repo is None:
        # Try git -C path
        repo = p

    args = ["git", "-C", str(repo), "worktree", "remove", path]
    if force:
        args.append("--force")
    if dry_run:
        return f"WOULD {' '.join(args)}"
    proc = subprocess.run(args, capture_output=True, text=True, timeout=60, check=False)
    if proc.returncode != 0:
        # Fallback: prune + note
        err = (proc.stderr or proc.stdout or "").strip()
        return f"FAIL: {err}"
    return f"removed worktree {path}"
