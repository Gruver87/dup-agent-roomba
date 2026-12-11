"""Known AI/agent disk targets. Only these paths may be purged."""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from agent_roomba.safety import SafetyError, drop_nested, validate_catalog_root


@dataclass(frozen=True)
class TargetDef:
    id: str
    title: str
    risk: str  # low | medium | high
    notes: str
    resolve: Callable[[], list[Path]]
    purge_allowed: bool = True


def _home() -> Path:
    return Path.home()


def _env_path(name: str) -> Path | None:
    raw = os.environ.get(name)
    if not raw:
        return None
    return Path(raw).expanduser()


def _windows_local() -> Path | None:
    local = os.environ.get("LOCALAPPDATA")
    return Path(local) if local else None


def _windows_roaming() -> Path | None:
    roaming = os.environ.get("APPDATA")
    return Path(roaming) if roaming else None


def paths_huggingface() -> list[Path]:
    hub = _env_path("HF_HOME")
    if hub:
        return [hub]
    return [_home() / ".cache" / "huggingface"]


def paths_ollama() -> list[Path]:
    models = _env_path("OLLAMA_MODELS")
    if models:
        return [models]
    out = [_home() / ".ollama" / "models"]
    local = _windows_local()
    if local:
        out.append(local / "Ollama" / "models")
    return out


def paths_torch() -> list[Path]:
    torch_home = _env_path("TORCH_HOME")
    if torch_home:
        return [torch_home]
    return [_home() / ".cache" / "torch"]


def paths_pip() -> list[Path]:
    out = [_home() / ".cache" / "pip"]
    local = _windows_local()
    if local:
        out.append(local / "pip" / "Cache")
    return out


def paths_uv() -> list[Path]:
    out = [_home() / ".cache" / "uv"]
    local = _windows_local()
    if local:
        out.append(local / "uv" / "cache")
    return out


def paths_npm() -> list[Path]:
    return [_home() / ".npm" / "_cacache"]


def paths_yarn() -> list[Path]:
    return [_home() / ".yarn" / "berry" / "cache", _home() / ".cache" / "yarn"]


def paths_pnpm() -> list[Path]:
    local = _windows_local()
    out = [_home() / ".local" / "share" / "pnpm" / "store"]
    if local:
        out.append(local / "pnpm-cache")
        out.append(local / "pnpm" / "store")
    return out


def paths_cargo() -> list[Path]:
    cargo_home = _env_path("CARGO_HOME") or (_home() / ".cargo")
    return [cargo_home / "registry" / "cache", cargo_home / "git" / "db"]


def paths_go_mod() -> list[Path]:
    gopath = _env_path("GOPATH") or (_home() / "go")
    gomod = _env_path("GOMODCACHE")
    if gomod:
        return [gomod]
    return [gopath / "pkg" / "mod"]


def paths_poetry() -> list[Path]:
    return [_home() / ".cache" / "pypoetry"]


def paths_conda() -> list[Path]:
    # pkgs cache only — never wipe whole conda env root
    out = [
        _home() / "miniconda3" / "pkgs",
        _home() / "anaconda3" / "pkgs",
        _home() / "miniforge3" / "pkgs",
        _home() / "mambaforge" / "pkgs",
    ]
    local = _windows_local()
    if local:
        out.append(local / "conda" / "pkgs")
    return out


def paths_whisper() -> list[Path]:
    return [_home() / ".cache" / "whisper"]


def paths_tiktoken() -> list[Path]:
    return [_home() / ".cache" / "tiktoken"]


def paths_nltk() -> list[Path]:
    return [_home() / "nltk_data", _home() / ".cache" / "nltk"]


def paths_playwright() -> list[Path]:
    local = _windows_local()
    out = [_home() / ".cache" / "ms-playwright"]
    if local:
        out.append(local / "ms-playwright")
    return out


def paths_lmstudio() -> list[Path]:
    home = _home()
    out = [
        home / ".lmstudio" / "models",
        home / ".cache" / "lm-studio" / "models",
    ]
    local = _windows_local()
    if local:
        out.append(local / "LM Studio" / "models")
    return out


def paths_gpt4all() -> list[Path]:
    local = _windows_local()
    out = [_home() / ".nomic" / "gpt4all"]
    if local:
        out.append(local / "nomic.ai" / "GPT4All")
    return out


def paths_comfy() -> list[Path]:
    custom = _env_path("COMFYUI_MODELS")
    return [custom] if custom else []


def paths_huggingface_xet() -> list[Path]:
    # Newer HF xet / hub blobs sometimes under HF_HUB_CACHE
    hub = _env_path("HF_HUB_CACHE")
    return [hub] if hub else []


def paths_agent_tools_tmp() -> list[Path]:
    """
    Narrow agent junk only — never whole Cursor/Grok project trees.
    Targets agent-tools / agent-transcripts dumps that grow without bound.
    """
    out: list[Path] = []
    roots = [
        _home() / ".grok" / "agent-host-daemon" / "projects",
        _home() / ".cursor" / "projects",
    ]
    for root in roots:
        if not root.is_dir():
            continue
        try:
            for child in root.iterdir():
                if not child.is_dir():
                    continue
                for name in ("agent-tools", "agent-transcripts"):
                    candidate = child / name
                    if candidate.exists():
                        out.append(candidate)
        except OSError:
            continue
    return out


def paths_docker_wsl_hint() -> list[Path]:
    local = _windows_local()
    if not local:
        return []
    base = local / "Docker" / "wsl"
    return [base] if base.exists() else []


def paths_claude_cache() -> list[Path]:
    """Safe-ish caches only — never settings/memory by default path set."""
    home = _home()
    out = [
        home / ".claude" / "cache",
        home / ".claude" / "debug",
        home / ".claude" / "telemetry",
    ]
    local = _windows_local()
    if local:
        out.append(local / "AnthropicClaude" / "Cache")
        out.append(local / "claude-cli" / "Cache")
    return out


def paths_codex_cache() -> list[Path]:
    home = _home()
    return [
        home / ".codex" / "cache",
        home / ".codex" / "tmp",
        home / ".codex" / "logs",
    ]


def paths_cursor_cache() -> list[Path]:
    """Editor GPU/Cache/logs — not User/settings or chat DB."""
    out: list[Path] = []
    roaming = _windows_roaming()
    if roaming:
        base = roaming / "Cursor"
        out.extend(
            [
                base / "Cache",
                base / "CachedData",
                base / "Code Cache",
                base / "GPUCache",
                base / "logs",
            ]
        )
    # Linux/mac equivalents
    home = _home()
    out.extend(
        [
            home / ".config" / "Cursor" / "Cache",
            home / ".config" / "Cursor" / "CachedData",
            home / ".config" / "Cursor" / "GPUCache",
            home / ".config" / "Cursor" / "logs",
            home / "Library" / "Application Support" / "Cursor" / "Cache",
            home / "Library" / "Application Support" / "Cursor" / "CachedData",
            home / "Library" / "Application Support" / "Cursor" / "GPUCache",
            home / "Library" / "Application Support" / "Cursor" / "logs",
        ]
    )
    return out


def paths_docker_builder_dummy() -> list[Path]:
    """Docker builder is CLI-adapter driven; no filesystem root required."""
    return []


TARGETS: tuple[TargetDef, ...] = (
    TargetDef(
        id="huggingface",
        title="Hugging Face hub cache",
        risk="medium",
        notes="Models & datasets from huggingface_hub. Re-download on next use.",
        resolve=paths_huggingface,
    ),
    TargetDef(
        id="hf-hub-cache",
        title="HF_HUB_CACHE (if set)",
        risk="medium",
        notes="Only when HF_HUB_CACHE env points at a dedicated blob store.",
        resolve=paths_huggingface_xet,
    ),
    TargetDef(
        id="ollama",
        title="Ollama model blobs",
        risk="medium",
        notes="Local LLM weights. `ollama pull` again after purge.",
        resolve=paths_ollama,
    ),
    TargetDef(
        id="lmstudio",
        title="LM Studio models",
        risk="medium",
        notes="Local GGUF/models used by LM Studio.",
        resolve=paths_lmstudio,
    ),
    TargetDef(
        id="gpt4all",
        title="GPT4All models",
        risk="medium",
        notes="nomic GPT4All local weights.",
        resolve=paths_gpt4all,
    ),
    TargetDef(
        id="torch",
        title="PyTorch hub cache",
        risk="low",
        notes="torch.hub downloads under TORCH_HOME / ~/.cache/torch.",
        resolve=paths_torch,
    ),
    TargetDef(
        id="pip",
        title="pip download cache",
        risk="low",
        notes="Safe to clear; next pip install re-fetches wheels.",
        resolve=paths_pip,
    ),
    TargetDef(
        id="uv",
        title="uv package cache",
        risk="low",
        notes="Safe to clear; uv will refill.",
        resolve=paths_uv,
    ),
    TargetDef(
        id="poetry",
        title="Poetry cache",
        risk="low",
        notes="pypoetry cache under ~/.cache/pypoetry.",
        resolve=paths_poetry,
    ),
    TargetDef(
        id="npm",
        title="npm cacache",
        risk="low",
        notes="Safe to clear; npm install refills.",
        resolve=paths_npm,
    ),
    TargetDef(
        id="yarn",
        title="Yarn cache",
        risk="low",
        notes="Berry/classic yarn caches.",
        resolve=paths_yarn,
    ),
    TargetDef(
        id="pnpm",
        title="pnpm store/cache",
        risk="low",
        notes="pnpm content-addressable store (re-fetch on next install).",
        resolve=paths_pnpm,
    ),
    TargetDef(
        id="cargo",
        title="Cargo registry/git caches",
        risk="low",
        notes="Does not remove installed toolchain — only registry + git db caches.",
        resolve=paths_cargo,
    ),
    TargetDef(
        id="go-mod",
        title="Go module cache",
        risk="low",
        notes="GOMODCACHE / GOPATH/pkg/mod.",
        resolve=paths_go_mod,
    ),
    TargetDef(
        id="conda-pkgs",
        title="Conda/Mamba package cache",
        risk="medium",
        notes="Only pkgs/ download cache — not named environments.",
        resolve=paths_conda,
    ),
    TargetDef(
        id="whisper",
        title="Whisper model cache",
        risk="medium",
        notes="Local Whisper weights under ~/.cache/whisper.",
        resolve=paths_whisper,
    ),
    TargetDef(
        id="tiktoken",
        title="tiktoken cache",
        risk="low",
        notes="Tokenizer blob cache.",
        resolve=paths_tiktoken,
    ),
    TargetDef(
        id="nltk",
        title="NLTK data",
        risk="low",
        notes="nltk_data corpora/tokenizers.",
        resolve=paths_nltk,
    ),
    TargetDef(
        id="playwright",
        title="Playwright browsers",
        risk="medium",
        notes="ms-playwright browser binaries — large; re-install via playwright install.",
        resolve=paths_playwright,
    ),
    TargetDef(
        id="comfyui",
        title="ComfyUI models (COMFYUI_MODELS)",
        risk="high",
        notes="Only if COMFYUI_MODELS is set. Large checkpoints.",
        resolve=paths_comfy,
    ),
    TargetDef(
        id="agent-logs",
        title="Cursor/Grok agent-tools & transcripts",
        risk="medium",
        notes="Only */agent-tools and */agent-transcripts under project hosts — not whole trees.",
        resolve=paths_agent_tools_tmp,
    ),
    TargetDef(
        id="claude-cache",
        title="Claude Code/app caches (not chats)",
        risk="low",
        notes="cache/debug/telemetry only — settings and project memory not included.",
        resolve=paths_claude_cache,
    ),
    TargetDef(
        id="codex-cache",
        title="Codex cache/tmp/logs",
        risk="low",
        notes="Does not include auth.json / AGENTS.md / session resumes intentionally.",
        resolve=paths_codex_cache,
    ),
    TargetDef(
        id="cursor-cache",
        title="Cursor editor Cache/GPUCache/logs",
        risk="low",
        notes="Not settings, extensions, or chat databases — close Cursor first if possible.",
        resolve=paths_cursor_cache,
    ),
    TargetDef(
        id="docker-builder",
        title="Docker builder cache (CLI)",
        risk="medium",
        notes="Uses `docker builder prune` locally. Never volumes. Remote DOCKER_HOST refused.",
        resolve=paths_docker_builder_dummy,
    ),
    TargetDef(
        id="docker-wsl",
        title="Docker Desktop WSL data (report only)",
        risk="high",
        notes="Reported for awareness. Roomba refuses to purge this target.",
        resolve=paths_docker_wsl_hint,
        purge_allowed=False,
    ),
)


def get_target(target_id: str) -> TargetDef | None:
    for t in TARGETS:
        if t.id == target_id:
            return t
    return None


def all_target_ids() -> list[str]:
    return [t.id for t in TARGETS]


def iter_catalog_roots(target: TargetDef) -> list[Path]:
    """
    Structurally validated catalog roots (exist or not).

    Env overrides that point at Desktop/Documents/… or wrong leaf names are
    dropped (fail-closed). Used as the independent allow-list for purge.
    """
    seen: set[str] = set()
    out: list[Path] = []
    for p in target.resolve():
        if p is None:
            continue
        try:
            expanded = p.expanduser()
        except OSError:
            continue
        try:
            validated = validate_catalog_root(expanded, target_id=target.id)
        except SafetyError:
            continue
        key = str(validated).lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(validated)
    return drop_nested(out)


def resolve_existing(target: TargetDef) -> list[Path]:
    """Return existing, unique, de-nested, structurally safe paths for a target."""
    return [p for p in iter_catalog_roots(target) if p.exists()]
