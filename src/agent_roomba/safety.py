"""Path guards — refuse anything outside catalog + protected prefixes."""

from __future__ import annotations

import os
import sys
from pathlib import Path


class SafetyError(Exception):
    """Path failed a hard safety check."""


# Env overrides (HF_HOME, OLLAMA_MODELS, …) must land on a cache-like leaf.
# Bypass only with AGENT_ROOMBA_ALLOW_ENV_ROOT=1 (still refuses profile roots).
EXPECTED_LEAVES_BY_TARGET: dict[str, frozenset[str]] = {
    "huggingface": frozenset({"huggingface"}),
    "hf-hub-cache": frozenset({"hub", "huggingface", "xet", "blobs"}),
    "ollama": frozenset({"models"}),
    "lmstudio": frozenset({"models"}),
    "gpt4all": frozenset({"gpt4all", "GPT4All"}),
    "torch": frozenset({"torch", "hub"}),
    "pip": frozenset({"pip", "cache", "Cache"}),
    "uv": frozenset({"uv", "cache"}),
    "poetry": frozenset({"pypoetry"}),
    "npm": frozenset({"_cacache", "npm"}),
    "yarn": frozenset({"cache", "yarn"}),
    "pnpm": frozenset({"store", "pnpm-cache", "pnpm"}),
    "cargo": frozenset({"cache", "db"}),
    "go-mod": frozenset({"mod", "pkg"}),
    "conda-pkgs": frozenset({"pkgs"}),
    "whisper": frozenset({"whisper"}),
    "tiktoken": frozenset({"tiktoken"}),
    "nltk": frozenset({"nltk_data", "nltk"}),
    "playwright": frozenset({"ms-playwright"}),
    "comfyui": frozenset({"models", "checkpoints", "loras", "vae", "clip", "unet", "controlnet"}),
    "agent-logs": frozenset({"agent-tools", "agent-transcripts"}),
    "claude-cache": frozenset({"cache", "debug", "telemetry", "Cache"}),
    "codex-cache": frozenset({"cache", "tmp", "logs"}),
    "cursor-cache": frozenset({"Cache", "CachedData", "Code Cache", "GPUCache", "logs"}),
}


def _env_allows_unsafe_root() -> bool:
    return os.environ.get("AGENT_ROOMBA_ALLOW_ENV_ROOT", "").strip().lower() in (
        "1",
        "true",
        "yes",
    )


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


def user_profile_forbidden_roots() -> tuple[Path, ...]:
    """Home + common user folders that must never be catalog purge roots."""
    home = Path.home()
    roots = [home]
    for name in ("Desktop", "Documents", "Downloads", "Pictures", "Videos", "Music"):
        roots.append(home / name)
    # Localized Windows folder names via known env/CSIDL are rare; keep EN + home.
    return tuple(roots)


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
    roots.extend(user_profile_forbidden_roots())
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


def validate_catalog_root(path: Path, *, target_id: str) -> Path:
    """
    Structural check for catalog / env roots before they become purgeable.

    Env vars (HF_HOME, …) are untrusted input: leaf must match expected cache-like
    names unless AGENT_ROOMBA_ALLOW_ENV_ROOT=1. Profile folders always refuse.
    """
    try:
        resolved = path.expanduser().resolve()
    except OSError as exc:
        raise SafetyError(f"cannot resolve catalog root {path}: {exc}") from exc

    if resolved.parent == resolved:
        raise SafetyError(f"refuse filesystem root as catalog: {resolved}")

    for forbid in user_profile_forbidden_roots():
        try:
            forbid_r = forbid.resolve() if forbid.exists() else forbid
        except OSError:
            forbid_r = forbid
        if resolved == forbid_r:
            raise SafetyError(
                f"refuse user-profile path as catalog root for {target_id!r}: {resolved}"
            )

    expected = EXPECTED_LEAVES_BY_TARGET.get(target_id)
    if expected is not None:
        leaf = resolved.name
        leaf_ok = any(leaf == e or leaf.lower() == e.lower() for e in expected)
        if not leaf_ok and not _env_allows_unsafe_root():
            raise SafetyError(
                f"catalog root leaf {leaf!r} not allowed for {target_id!r} "
                f"(expected one of {sorted(expected)}); "
                "set AGENT_ROOMBA_ALLOW_ENV_ROOT=1 only if you really mean it"
            )

    parts = resolved.parts
    if len(parts) < 3:
        raise SafetyError(f"catalog root too shallow: {resolved}")
    return resolved


def assert_purgeable(path: Path, *, allowed_roots: set[Path], target_id: str | None = None) -> Path:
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

    if target_id:
        validate_catalog_root(resolved, target_id=target_id)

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
