"""Safe purge — adapters first, else catalog + Recycle Bin."""

from __future__ import annotations

from dataclasses import dataclass

from pathlib import Path

from agent_roomba.adapters import get_adapter
from agent_roomba.audit import append_audit
from agent_roomba.catalog import get_target, resolve_existing
from agent_roomba.fsutil import clear_tree_best_effort
from agent_roomba.guards import assert_not_credential, running_guard_for
from agent_roomba.index_cache import invalidate_many, measure_cached
from agent_roomba.safety import SafetyError, assert_purgeable
from agent_roomba.sizes import format_bytes


class PurgeError(Exception):
    """Fail-closed purge refusal."""


@dataclass(frozen=True)
class PurgeResult:
    target_id: str
    dry_run: bool
    paths: tuple[str, ...]
    bytes_freed_or_would: int
    removed: tuple[str, ...]
    errors: tuple[str, ...]
    audit_path: str | None = None
    used_vendor_cli: bool = False
    remove_mode: str | None = None

    @property
    def human(self) -> str:
        return format_bytes(self.bytes_freed_or_would)


def purge_target(
    target_id: str,
    *,
    dry_run: bool,
    confirm_yes: bool,
    confirm_id: str | None = None,
    force_hard: bool = False,
    item_ids: list[str] | None = None,
    use_adapter: bool = True,
    ignore_running_guard: bool = False,
) -> PurgeResult:
    target = get_target(target_id)
    if target is None:
        raise PurgeError(f"unknown target id: {target_id!r}")
    if not target.purge_allowed:
        raise PurgeError(
            f"target {target_id!r} is report-only; Roomba refuses to delete it "
            "(use the vendor tool yourself, e.g. Docker Desktop prune)"
        )
    if not dry_run and not confirm_yes:
        raise PurgeError("refuse purge without --yes (or pass --dry-run)")

    if not dry_run and target.risk == "high":
        if confirm_id != target_id:
            raise PurgeError(
                f"high-risk target {target_id!r} requires --confirm-id {target_id}"
            )

    guard = running_guard_for(target_id)
    if not dry_run and guard.get("blocked") and not ignore_running_guard:
        procs = ", ".join(guard.get("processes") or [])
        raise PurgeError(
            f"приложение похоже запущено ({procs}). Закрой его или подтверди повторно "
            f"(dashboard: ignore_running_guard / CLI: --ignore-running)."
        )

    adapter = get_adapter(target_id) if use_adapter else None
    if adapter is not None and adapter.available():
        # Prefer honest before-size when adapter forgets freed_hint
        catalog_paths = resolve_existing(target)
        before_hint = 0
        if catalog_paths:
            before_hint = sum(
                measure_cached(p, force=True).bytes_total for p in catalog_paths
            )
        result = adapter.clean(
            dry_run=dry_run, item_ids=item_ids, force_hard=force_hard
        )
        freed = result.freed_hint_bytes or (before_hint if result.ok else 0)
        audit_path = None
        if not dry_run:
            if catalog_paths:
                invalidate_many(catalog_paths)
            ap = append_audit(
                {
                    "event": "purge_adapter",
                    "target_id": target_id,
                    "adapter": adapter.name,
                    "message": result.message,
                    "bytes": freed,
                    "details": list(result.details),
                    "force_hard": force_hard,
                }
            )
            audit_path = str(ap)
        return PurgeResult(
            target_id=target_id,
            dry_run=dry_run,
            paths=tuple(result.details[:20]),
            bytes_freed_or_would=freed,
            removed=result.details,
            errors=() if result.ok else (result.message,),
            audit_path=audit_path,
            used_vendor_cli=result.used_vendor_cli,
            remove_mode="vendor-cli" if result.used_vendor_cli else "adapter-fallback",
        )

    paths = resolve_existing(target)
    if not paths:
        raise PurgeError(f"target {target_id!r}: nothing on disk to purge")

    allowed = set(paths)
    bytes_total = 0
    removed: list[str] = []
    errors: list[str] = []
    mode_used: str | None = None

    for path in paths:
        try:
            resolved = assert_purgeable(path, allowed_roots=allowed)
            assert_not_credential(Path(resolved))
        except SafetyError as exc:
            raise PurgeError(str(exc)) from exc
        except PermissionError as exc:
            raise PurgeError(str(exc)) from exc

        measured = measure_cached(resolved, force=True)
        bytes_total += measured.bytes_total
        if dry_run:
            flag = " truncated" if measured.truncated else ""
            removed.append(
                f"WOULD clear {resolved} ({format_bytes(measured.bytes_total)}{flag})"
            )
            continue
        # Best-effort: locked files (e.g. codex .lock) must not fake a full success
        notes = clear_tree_best_effort(resolved, force_hard=force_hard)
        removed.extend(notes)
        mode_used = "hard" if force_hard else "recycle"
        for n in notes:
            if n.startswith("recycle failed") or n.startswith("hard delete") or n.startswith("skip "):
                errors.append(n)

    if not dry_run:
        invalidate_many(paths)

    audit_path = None
    if not dry_run:
        ap = append_audit(
            {
                "event": "purge",
                "target_id": target_id,
                "risk": target.risk,
                "bytes": bytes_total,
                "paths": [str(p) for p in paths],
                "removed": removed,
                "errors": errors,
                "force_hard": force_hard,
                "remove_mode": mode_used,
            }
        )
        audit_path = str(ap)

    return PurgeResult(
        target_id=target_id,
        dry_run=dry_run,
        paths=tuple(str(p) for p in paths),
        bytes_freed_or_would=bytes_total,
        removed=tuple(removed),
        errors=tuple(errors),
        audit_path=audit_path,
        used_vendor_cli=False,
        remove_mode=mode_used or ("recycle" if not force_hard else "hard"),
    )


def format_purge(result: PurgeResult) -> str:
    if result.dry_run:
        head = "DRY-RUN — preview only, nothing deleted"
    else:
        head = "DONE — cleanup finished"
    lines = [
        "=" * 64,
        head,
        f"Target: {result.target_id}  (~{result.human})",
    ]
    if result.remove_mode:
        lines.append(f"How: {result.remove_mode}")
    lines.append("=" * 64)
    for line in result.removed:
        lines.append(f"  - {line}")
    for err in result.errors:
        lines.append(f"  ! {err}")
    if result.audit_path:
        lines.append(f"  audit log: {result.audit_path}")
    if result.dry_run:
        lines.append("")
        lines.append(f"To really clean: agent-roomba purge --yes {result.target_id}")
    return "\n".join(lines)
