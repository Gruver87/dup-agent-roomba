"""Hugging Face cache — prefer `hf cache` CLI; fallback to hub folder listing."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

from agent_roomba.adapters.base import AdapterResult
from agent_roomba.ageutil import age_days, newest_mtime, stale_label
from agent_roomba.fsutil import RemoveError, remove_path
from agent_roomba.guards import assert_not_credential
from agent_roomba.sizes import measure_path


def _hf_home() -> Path:
    env = os.environ.get("HF_HOME")
    if env:
        return Path(env).expanduser()
    return Path.home() / ".cache" / "huggingface"


def _hub_dir() -> Path:
    env = os.environ.get("HF_HUB_CACHE")
    if env:
        return Path(env).expanduser()
    return _hf_home() / "hub"


class HuggingFaceAdapter:
    name = "huggingface"

    def available(self) -> bool:
        return _hf_home().exists() or shutil.which("hf") is not None

    def _hf(self, *args: str, timeout: int = 180) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["hf", *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )

    def inventory(self) -> list[dict]:
        items: list[dict] = []
        if shutil.which("hf"):
            proc = self._hf("cache", "ls")
            if proc.returncode == 0 and proc.stdout.strip():
                for line in proc.stdout.strip().splitlines():
                    # Best-effort parse; formats vary by hf version
                    line = line.strip()
                    if not line or line.lower().startswith("repo"):
                        continue
                    parts = re.split(r"\s{2,}|\t", line)
                    repo = parts[0].strip()
                    if not repo or repo.startswith("-"):
                        continue
                    folder = _hub_dir() / ("models--" + repo.replace("/", "--"))
                    if not folder.is_dir():
                        folder = _hub_dir() / ("datasets--" + repo.replace("/", "--"))
                    mtime = newest_mtime(folder) if folder.is_dir() else None
                    days = age_days(mtime)
                    items.append(
                        {
                            "id": repo,
                            "kind": "hf-repo",
                            "raw": line,
                            "age_days": round(days, 1) if days is not None else None,
                            "stale": stale_label(days),
                            "source": "hf cache ls",
                        }
                    )
                if items:
                    return items

        hub = _hub_dir()
        if not hub.is_dir():
            return items
        for child in hub.iterdir():
            if not child.is_dir():
                continue
            # models--org--name  datasets--...
            name = child.name
            if name.startswith("models--"):
                repo = name[len("models--") :].replace("--", "/", 1)
                kind = "hf-model"
            elif name.startswith("datasets--"):
                repo = name[len("datasets--") :].replace("--", "/", 1)
                kind = "hf-dataset"
            else:
                repo = name
                kind = "hf-other"
            measured = measure_path(child)
            mtime = newest_mtime(child)
            days = age_days(mtime)
            items.append(
                {
                    "id": repo,
                    "kind": kind,
                    "bytes": measured.bytes_total,
                    "path": str(child),
                    "age_days": round(days, 1) if days is not None else None,
                    "stale": stale_label(days),
                    "source": "hub-folder",
                }
            )
        items.sort(key=lambda x: int(x.get("bytes") or 0), reverse=True)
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
        if validated_roots is not None and not validated_roots:
            return AdapterResult(
                ok=False,
                dry_run=dry_run,
                message="refuse: no validated huggingface roots (leaf/profile guard)",
                details=("no validated catalog roots",),
            )
        hub_pin = (
            Path(validated_roots[0]).resolve()
            if validated_roots
            else _hub_dir().resolve()
        )
        if item_ids and shutil.which("hf"):
            for rid in item_ids:
                if dry_run:
                    details.append(f"WOULD hf cache rm {rid}")
                    continue
                proc = self._hf("cache", "rm", rid, "--yes")
                if proc.returncode == 0:
                    details.append(f"hf cache rm {rid}: ok")
                else:
                    details.append(
                        f"hf cache rm {rid}: FAIL {(proc.stderr or proc.stdout).strip()}"
                    )
            ok = not any("FAIL" in d for d in details)
            return AdapterResult(
                ok=ok,
                dry_run=dry_run,
                message="hf cache rm finished",
                details=tuple(details),
                used_vendor_cli=True,
            )

        if not item_ids and shutil.which("hf"):
            if dry_run:
                details.append("WOULD hf cache prune --dry-run")
                proc = self._hf("cache", "prune", "--dry-run")
                if proc.stdout:
                    details.append(proc.stdout.strip()[:2000])
                return AdapterResult(
                    ok=True,
                    dry_run=True,
                    message="hf cache prune dry-run",
                    details=tuple(details),
                    used_vendor_cli=True,
                )
            proc = self._hf("cache", "prune", "--yes")
            details.append((proc.stdout or proc.stderr or "").strip()[:2000])
            return AdapterResult(
                ok=proc.returncode == 0,
                dry_run=False,
                message="hf cache prune finished",
                details=tuple(details),
                used_vendor_cli=True,
            )

        # Fallback: remove whole hub dirs for selected ids via folder map
        inv = {i["id"]: i for i in self.inventory() if i.get("path")}
        targets = item_ids or list(inv.keys())
        freed = 0
        for rid in targets:
            meta = inv.get(rid)
            if not meta or not meta.get("path"):
                details.append(f"skip unknown hf id: {rid}")
                continue
            path = Path(meta["path"])
            try:
                assert_not_credential(path)
                # Must stay under validated hub root (never env escape to Documents)
                hub = hub_pin
                resolved = path.resolve()
                resolved.relative_to(hub)
            except (PermissionError, ValueError, OSError) as exc:
                details.append(f"skip unsafe hf path {path}: {exc}")
                continue
            freed += int(meta.get("bytes") or 0)
            if dry_run:
                details.append(f"WOULD remove {path}")
                continue
            try:
                mode = remove_path(path, force_hard=force_hard)
                details.append(f"removed ({mode}): {path}")
            except RemoveError as exc:
                details.append(str(exc))
        ok = not any(
            ("FAIL" in d) or d.startswith("skip unsafe") for d in details
        ) or any(d.startswith("removed") or d.startswith("WOULD") for d in details)
        return AdapterResult(
            ok=ok,
            dry_run=dry_run,
            message="huggingface folder fallback finished",
            freed_hint_bytes=freed,
            details=tuple(details),
            used_vendor_cli=False,
        )
