"""Package manager cache cleaners — pip / uv / npm native commands + path clear."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from agent_roomba.adapters.base import AdapterResult
from agent_roomba.catalog import get_target, resolve_existing
from agent_roomba.fsutil import clear_tree_best_effort
from agent_roomba.index_cache import invalidate_many
from agent_roomba.sizes import format_bytes, measure_path


class PkgMgrAdapter:
    def __init__(self, kind: str) -> None:
        self.name = kind
        self.kind = kind

    def available(self) -> bool:
        t = get_target(self.kind)
        if t is None:
            return False
        return bool(resolve_existing(t)) or shutil.which(self.kind) is not None

    def inventory(self) -> list[dict]:
        t = get_target(self.kind)
        if t is None:
            return []
        out = []
        for p in resolve_existing(t):
            m = measure_path(p)
            out.append(
                {
                    "id": str(p),
                    "kind": f"{self.kind}-cache",
                    "bytes": m.bytes_total,
                    "path": str(p),
                }
            )
        return out

    def _run(self, args: list[str]) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            args, capture_output=True, text=True, timeout=180, check=False
        )

    def clean(
        self,
        *,
        dry_run: bool,
        item_ids: list[str] | None = None,
        force_hard: bool = False,
        validated_roots: list[Path] | None = None,
    ) -> AdapterResult:
        _ = item_ids
        details: list[str] = []
        if validated_roots is not None:
            paths = list(validated_roots)
        else:
            t = get_target(self.kind)
            paths = resolve_existing(t) if t is not None else []
        if not paths:
            return AdapterResult(
                ok=False,
                dry_run=dry_run,
                message=f"refuse: no validated roots for {self.kind}",
                details=("no validated catalog roots",),
            )
        before = sum(measure_path(p).bytes_total for p in paths)

        cmd: list[str] | None = None
        if self.kind == "pip" and shutil.which("pip"):
            cmd = ["pip", "cache", "purge"]
        elif self.kind == "uv" and shutil.which("uv"):
            cmd = ["uv", "cache", "clean"]
        elif self.kind == "npm" and shutil.which("npm"):
            cmd = ["npm", "cache", "clean", "--force"]

        if dry_run:
            if cmd:
                details.append(f"WOULD {' '.join(cmd)}")
            for p in paths:
                details.append(f"WOULD clear leftovers {p}")
            return AdapterResult(
                ok=True,
                dry_run=True,
                message=(
                    f"WOULD clean {self.kind} (~{format_bytes(before)}) "
                    "via vendor CLI + path clear"
                ),
                freed_hint_bytes=before,
                details=tuple(details),
                used_vendor_cli=bool(cmd),
            )

        vendor_failed = False
        if cmd:
            proc = self._run(cmd)
            details.append((proc.stdout or proc.stderr or "").strip()[:1500] or " ".join(cmd))
            if proc.returncode != 0:
                vendor_failed = True
                details.append(f"vendor CLI exit {proc.returncode} — still clearing paths")

        # Vendor CLI often leaves selfcheck / empty dir shells — clear roots too
        for path in paths:
            details.extend(clear_tree_best_effort(path, force_hard=force_hard))
        if paths:
            invalidate_many(paths)

        after = sum(measure_path(p).bytes_total for p in paths if p.exists())
        freed = max(0, before - after)
        partial_notes = [
            d
            for d in details
            if any(
                s in d.lower()
                for s in (
                    "recycle failed",
                    "root left",
                    "skip ",
                    "vendor cli exit",
                    "fail ",
                )
            )
        ]
        ok = (not vendor_failed) and (not partial_notes)
        return AdapterResult(
            ok=ok,
            dry_run=False,
            message=(
                f"{self.kind} cleaned: was {format_bytes(before)}, "
                f"now {format_bytes(after)}, freed ~{format_bytes(freed)}"
            ),
            freed_hint_bytes=freed if freed > 0 else before,
            details=tuple(details),
            used_vendor_cli=bool(cmd),
        )
