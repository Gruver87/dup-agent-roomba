"""Ollama adapter — prefer `ollama rm`; surface partial blobs."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

from agent_roomba.adapters.base import AdapterResult
from agent_roomba.ageutil import age_days, newest_mtime, stale_label
from agent_roomba.fsutil import RemoveError, remove_path
from agent_roomba.guards import assert_not_credential
from agent_roomba.sizes import measure_path


def _models_root() -> Path:
    env = os.environ.get("OLLAMA_MODELS")
    if env:
        return Path(env).expanduser()
    home = Path.home() / ".ollama" / "models"
    if home.exists():
        return home
    local = os.environ.get("LOCALAPPDATA")
    if local:
        alt = Path(local) / "Ollama" / "models"
        if alt.exists():
            return alt
    return home


class OllamaAdapter:
    name = "ollama"

    def available(self) -> bool:
        return shutil.which("ollama") is not None or _models_root().exists()

    def _cli(self, *args: str, timeout: int = 120) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["ollama", *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )

    def inventory(self) -> list[dict]:
        items: list[dict] = []
        if shutil.which("ollama"):
            proc = self._cli("list")
            if proc.returncode == 0 and proc.stdout.strip():
                lines = proc.stdout.strip().splitlines()
                # NAME ID SIZE MODIFIED
                for line in lines[1:]:
                    parts = line.split()
                    if not parts:
                        continue
                    name = parts[0]
                    size_token = parts[2] if len(parts) >= 3 else "?"
                    # MODIFIED is usually trailing words e.g. "2 weeks ago"
                    modified = " ".join(parts[3:]) if len(parts) > 3 else ""
                    # Enrich with manifest/blob mtime when possible
                    mtime = None
                    man = _models_root() / "manifests"
                    if man.is_dir():
                        # try library/name layout
                        guess = list(man.rglob(name.replace(":", "/").split("/")[-1]))
                        if guess:
                            mtime = newest_mtime(guess[0].parent if guess[0].is_file() else guess[0])
                    days = age_days(mtime)
                    items.append(
                        {
                            "id": name,
                            "kind": "ollama-model",
                            "size_label": size_token,
                            "modified_label": modified,
                            "age_days": round(days, 1) if days is not None else None,
                            "stale": stale_label(days),
                            "source": "ollama list",
                        }
                    )
        # Manifests on disk (fallback / enrichment)
        root = _models_root()
        manifests = root / "manifests"
        if manifests.is_dir():
            for path in manifests.rglob("*"):
                if path.is_file():
                    rel = path.relative_to(manifests).as_posix()
                    mid = rel.replace("/", ":") if "/" in rel else rel
                    if not any(i["id"] == mid or i["id"].startswith(mid.split(":")[0]) for i in items):
                        try:
                            sz = path.stat().st_size
                        except OSError:
                            sz = 0
                        items.append(
                            {
                                "id": mid,
                                "kind": "ollama-manifest",
                                "bytes": sz,
                                "path": str(path),
                                "source": "manifests",
                            }
                        )
        # Partial blobs
        blobs = root / "blobs"
        if blobs.is_dir():
            partial_bytes = 0
            partial_files = 0
            for p in blobs.iterdir():
                if p.is_file() and "partial" in p.name.lower():
                    partial_files += 1
                    try:
                        partial_bytes += p.stat().st_size
                    except OSError:
                        pass
            if partial_files:
                items.append(
                    {
                        "id": "__partial_blobs__",
                        "kind": "ollama-partial",
                        "bytes": partial_bytes,
                        "files": partial_files,
                        "path": str(blobs),
                        "source": "blobs/*partial*",
                        "notes": "Canceled pulls; safe to remove partial files only",
                    }
                )
        return items

    def clean(
        self,
        *,
        dry_run: bool,
        item_ids: list[str] | None = None,
        force_hard: bool = False,
        validated_roots: list[Path] | None = None,
    ) -> AdapterResult:
        details: list[str] = []
        freed = 0
        explicit = item_ids is not None
        ids = list(item_ids) if item_ids else []
        only_partials = explicit and ids == ["__partial_blobs__"]

        if validated_roots is not None and not validated_roots:
            return AdapterResult(
                ok=False,
                dry_run=dry_run,
                message="refuse: no validated ollama roots (leaf/profile guard)",
                details=("no validated catalog roots",),
            )
        models_root = (
            Path(validated_roots[0]).resolve()
            if validated_roots
            else _models_root().resolve()
        )

        # Partial blobs special-case
        if (not explicit) or ("__partial_blobs__" in ids):
            root = models_root / "blobs"
            if root.is_dir():
                partials = [
                    p
                    for p in root.iterdir()
                    if p.is_file() and "partial" in p.name.lower()
                ]
                for p in partials:
                    try:
                        freed += p.stat().st_size
                    except OSError:
                        pass
                    try:
                        assert_not_credential(p)
                        p.resolve().relative_to(models_root)
                    except (PermissionError, ValueError, OSError) as exc:
                        details.append(f"skip unsafe partial {p.name}: {exc}")
                        continue
                    if dry_run:
                        details.append(f"WOULD remove partial {p.name}")
                    else:
                        try:
                            mode = remove_path(p, force_hard=force_hard)
                            details.append(f"removed partial ({mode}): {p.name}")
                        except RemoveError as exc:
                            details.append(f"fail {p.name}: {exc}")
                if not partials and ("__partial_blobs__" in ids):
                    details.append("no partial blobs found")
            ids = [i for i in ids if i != "__partial_blobs__"]

        if only_partials or (explicit and not ids):
            return AdapterResult(
                ok=True,
                dry_run=dry_run,
                message="ollama partial/selected cleanup finished",
                freed_hint_bytes=freed,
                details=tuple(details),
                used_vendor_cli=False,
            )

        # If no specific models and no ollama CLI → refuse whole-tree nuke here
        if not ids:
            if dry_run and shutil.which("ollama"):
                inv = [i for i in self.inventory() if i.get("kind") == "ollama-model"]
                for i in inv:
                    details.append(f"WOULD ollama rm {i['id']}")
                return AdapterResult(
                    ok=True,
                    dry_run=True,
                    message=f"would remove {len(inv)} model(s) via ollama rm",
                    freed_hint_bytes=freed,
                    details=tuple(details),
                    used_vendor_cli=True,
                )
            if not shutil.which("ollama"):
                # Fallback: measure whole models dir but do not delete without ids
                m = measure_path(models_root)
                return AdapterResult(
                    ok=False,
                    dry_run=dry_run,
                    message=(
                        "ollama CLI not found; refuse whole-tree delete. "
                        "Install ollama or pass model ids / __partial_blobs__"
                    ),
                    freed_hint_bytes=m.bytes_total,
                    details=tuple(details),
                    used_vendor_cli=False,
                )
            # Clean ALL models via CLI
            inv = [i for i in self.inventory() if i.get("kind") == "ollama-model"]
            ids = [i["id"] for i in inv]

        if not shutil.which("ollama"):
            return AdapterResult(
                ok=False,
                dry_run=dry_run,
                message="ollama CLI required to remove named models safely",
                details=tuple(details),
            )

        for mid in ids:
            if dry_run:
                details.append(f"WOULD ollama rm {mid}")
                continue
            proc = self._cli("rm", mid)
            if proc.returncode == 0:
                details.append(f"ollama rm {mid}: ok")
            else:
                err = (proc.stderr or proc.stdout or "").strip()
                details.append(f"ollama rm {mid}: FAIL {err}")

        ok = not any("FAIL" in d for d in details)
        return AdapterResult(
            ok=ok,
            dry_run=dry_run,
            message="ollama adapter finished",
            freed_hint_bytes=freed,
            details=tuple(details),
            used_vendor_cli=True,
        )
