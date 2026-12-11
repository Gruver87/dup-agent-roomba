"""Vendor-aware cleanup adapters (prefer native CLI over raw rm)."""

from agent_roomba.adapters.base import AdapterResult, CleanupAdapter
from agent_roomba.adapters.docker import DockerAdapter
from agent_roomba.adapters.huggingface import HuggingFaceAdapter
from agent_roomba.adapters.ollama import OllamaAdapter
from agent_roomba.adapters.pkgmgr import PkgMgrAdapter

ADAPTERS: dict[str, CleanupAdapter] = {
    "ollama": OllamaAdapter(),
    "huggingface": HuggingFaceAdapter(),
    "pip": PkgMgrAdapter("pip"),
    "uv": PkgMgrAdapter("uv"),
    "npm": PkgMgrAdapter("npm"),
    "docker-builder": DockerAdapter(),
}


def get_adapter(target_id: str) -> CleanupAdapter | None:
    return ADAPTERS.get(target_id)


__all__ = [
    "ADAPTERS",
    "AdapterResult",
    "CleanupAdapter",
    "DockerAdapter",
    "get_adapter",
    "HuggingFaceAdapter",
    "OllamaAdapter",
    "PkgMgrAdapter",
]
