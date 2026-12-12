from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class AdapterResult:
    ok: bool
    dry_run: bool
    message: str
    freed_hint_bytes: int = 0
    details: tuple[str, ...] = field(default_factory=tuple)
    used_vendor_cli: bool = False


class CleanupAdapter(Protocol):
    name: str

    def available(self) -> bool:
        """True if vendor tooling / paths exist."""

    def inventory(self) -> list[dict]:
        """Structured items (models/cache entries)."""

    def clean(
        self,
        *,
        dry_run: bool,
        item_ids: list[str] | None = None,
        force_hard: bool = False,
        validated_roots: list[Path] | None = None,
    ) -> AdapterResult:
        """Clean all or selected items. Prefer validated_roots from purge (R02)."""
