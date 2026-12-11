"""Running-app guard + credential path deny-list."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

# Process name stems (lowercase, no .exe)
PROCESS_GUARDS: dict[str, tuple[str, ...]] = {
    "ollama": ("ollama", "ollama app", "ollama_llama_server"),
    "huggingface": (),  # no single process
    "cursor-cache": ("cursor",),
    "claude-cache": ("claude",),
    "codex-cache": ("codex",),
    "docker-builder": ("com.docker.backend", "dockerd"),
    "playwright": (),
    "lmstudio": ("lm studio", "lmstudio"),
}

_CREDENTIAL_NAME_RE = re.compile(
    r"(^|[/\\])("
    r"\.env|\.env\..*|"
    r"id_rsa|id_ed25519|id_ecdsa|\.pem|\.ppk|"
    r"credentials\.json|secrets?\.json|"
    r"cookies?|local storage|login data|"
    r"\.netrc|\.npmrc|\.pypirc"
    r")$",
    re.IGNORECASE,
)

_CREDENTIAL_PATH_PARTS = (
    "ssh",
    ".ssh",
    "gnupg",
    ".gnupg",
    "keystore",
    "keychains",
)


def list_running_processes_lower() -> set[str]:
    """Best-effort process name set (Windows: tasklist / FOSS: ps)."""
    names: set[str] = set()
    try:
        if sys.platform == "win32":
            proc = subprocess.run(
                ["tasklist", "/FO", "CSV", "/NH"],
                capture_output=True,
                text=True,
                timeout=8,
                check=False,
            )
            for line in (proc.stdout or "").splitlines():
                parts = line.split(",")
                if not parts:
                    continue
                name = parts[0].strip().strip('"').lower()
                if name.endswith(".exe"):
                    name = name[:-4]
                if name:
                    names.add(name)
        else:
            proc = subprocess.run(
                ["ps", "-A", "-o", "comm="],
                capture_output=True,
                text=True,
                timeout=8,
                check=False,
            )
            for line in (proc.stdout or "").splitlines():
                base = Path(line.strip()).name.lower()
                if base:
                    names.add(base)
    except (OSError, subprocess.TimeoutExpired):
        return names
    return names


def running_guard_for(target_id: str) -> dict:
    """Return {blocked: bool, processes: [...], note_ru}."""
    wanted = PROCESS_GUARDS.get(target_id, ())
    if not wanted:
        return {"blocked": False, "processes": [], "note_ru": ""}
    running = list_running_processes_lower()
    hits = []
    for stem in wanted:
        stem_l = stem.lower()
        for r in running:
            if stem_l == r or stem_l in r or r in stem_l:
                hits.append(r)
    hits = sorted(set(hits))
    if hits:
        return {
            "blocked": True,
            "processes": hits,
            "note_ru": (
                f"Похоже запущено: {', '.join(hits)}. "
                "Лучше закрыть приложение перед очисткой."
            ),
        }
    return {"blocked": False, "processes": [], "note_ru": ""}


def looks_like_credential(path: Path | str) -> bool:
    text = str(path).replace("\\", "/")
    lower = text.lower()
    if _CREDENTIAL_NAME_RE.search(text):
        return True
    parts = {p.lower() for p in Path(text).parts}
    return any(p in parts for p in _CREDENTIAL_PATH_PARTS)


def assert_not_credential(path: Path) -> None:
    if looks_like_credential(path):
        raise PermissionError(f"credential path refused: {path}")
