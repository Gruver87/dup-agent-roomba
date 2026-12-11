"""Docker local adapter — df + builder prune only (never volumes / remote)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess

from agent_roomba.adapters.base import AdapterResult


def _docker_host_is_remote() -> bool:
    host = (os.environ.get("DOCKER_HOST") or "").strip().lower()
    if host.startswith("tcp://") or host.startswith("ssh://"):
        return True
    return False


class DockerAdapter:
    name = "docker-builder"

    def available(self) -> bool:
        if _docker_host_is_remote():
            return False
        return shutil.which("docker") is not None

    def _cli(self, *args: str, timeout: int = 120) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["docker", *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )

    def inventory(self) -> list[dict]:
        if not self.available():
            return []
        if _docker_host_is_remote():
            return [
                {
                    "id": "__remote_refused__",
                    "kind": "docker-remote",
                    "notes": "DOCKER_HOST points at remote engine — Roomba refuses",
                }
            ]
        proc = self._cli("system", "df", "--format", "{{json .}}")
        items: list[dict] = []
        if proc.returncode == 0 and proc.stdout.strip():
            for line in proc.stdout.strip().splitlines():
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                items.append(
                    {
                        "id": str(row.get("Type") or row.get("type") or "docker"),
                        "kind": "docker-df",
                        "raw": row,
                        "size_label": str(row.get("Size") or row.get("size") or "?"),
                        "reclaimable": str(
                            row.get("Reclaimable") or row.get("reclaimable") or "?"
                        ),
                        "source": "docker system df",
                    }
                )
        else:
            # fallback human df
            proc2 = self._cli("system", "df")
            items.append(
                {
                    "id": "docker-system-df",
                    "kind": "docker-df-text",
                    "raw_text": (proc2.stdout or "")[:2000],
                    "source": "docker system df",
                }
            )
        return items

    def clean(
        self,
        *,
        dry_run: bool,
        item_ids: list[str] | None = None,
        force_hard: bool = False,
    ) -> AdapterResult:
        _ = force_hard
        if _docker_host_is_remote():
            return AdapterResult(
                ok=False,
                dry_run=dry_run,
                message="refuse: DOCKER_HOST is remote",
            )
        if not shutil.which("docker"):
            return AdapterResult(ok=False, dry_run=dry_run, message="docker CLI not found")

        # Only builder cache — never volume prune.
        # `docker builder prune --dry-run` is not portable; preview via system df.
        if dry_run:
            details: list[str] = [
                "WOULD docker builder prune -f (no volumes; dry-run flag not assumed)",
            ]
            df = self._cli("system", "df")
            text = (df.stdout or df.stderr or "").strip()[:2000]
            if text:
                details.append(text)
            if item_ids:
                details.append(f"item filter ignored for docker-builder: {item_ids}")
            return AdapterResult(
                ok=True,
                dry_run=True,
                message="WOULD docker builder prune (preview via docker system df)",
                details=tuple(details),
                used_vendor_cli=True,
            )
        proc = self._cli("builder", "prune", "-f")
        details = [(proc.stdout or proc.stderr or "").strip()[:2000]]
        return AdapterResult(
            ok=proc.returncode == 0,
            dry_run=False,
            message="docker builder prune finished (volumes untouched)",
            details=tuple(details),
            used_vendor_cli=True,
        )
