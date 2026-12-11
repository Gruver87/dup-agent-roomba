"""Safe purge — adapters first, else catalog + Recycle Bin."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from agent_roomba.adapters import get_adapter
from agent_roomba.audit import append_audit
from agent_roomba.catalog import get_target, iter_catalog_roots, resolve_existing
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
    partial: bool = False
    bytes_before: int | None = None
    bytes_after: int | None = None

    @property
    def human(self) -> str:
        return format_bytes(self.bytes_freed_or_would)


def _guard_catalog_paths(target_id: str, paths: list[Path], *, allowed_roots: set[Path]) -> None:
    """Run safety + credential checks on every catalog root before any delete path."""
    for path in paths:
        try:
            resolved = assert_purgeable(
                path, allowed_roots=allowed_roots, target_id=target_id
            )
            assert_not_credential(Path(resolved))
        except SafetyError as exc:
            raise PurgeError(str(exc)) from exc
        except PermissionError as exc:
            raise PurgeError(str(exc)) from exc


def _measure_roots(paths: list[Path]) -> int:
    total = 0
    for p in paths:
        total += measure_cached(p, force=True).bytes_total
    return total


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

    # Independent allow-list (validated catalog roots), not "whatever exists".
    allow_roots = set(iter_catalog_roots(target))
    catalog_paths = resolve_existing(target)
    adapter = get_adapter(target_id) if use_adapter else None
    adapter_ready = adapter is not None and adapter.available()

    # Always guard catalog roots before adapter or path wipe.
    if catalog_paths:
        _guard_catalog_paths(target_id, catalog_paths, allowed_roots=allow_roots)
    elif target_id != "docker-builder" and not adapter_ready:
        raise PurgeError(f"target {target_id!r}: nothing on disk to purge")

    if adapter_ready:
        assert adapter is not None
        before = _measure_roots(catalog_paths) if catalog_paths else 0
        result = adapter.clean(
            dry_run=dry_run, item_ids=item_ids, force_hard=force_hard
        )
        after = before
        if not dry_run and catalog_paths:
            invalidate_many(catalog_paths)
            after = _measure_roots(catalog_paths)
        measured_delta = max(0, before - after) if not dry_run else 0
        # Prefer measured delta when we have catalog roots; else adapter hint / before.
        if not dry_run and catalog_paths:
            freed = measured_delta
            if result.freed_hint_bytes and item_ids:
                # Per-item clean: hint is often more accurate than whole-tree delta
                freed = min(result.freed_hint_bytes, before) if before else result.freed_hint_bytes
                # Still cap by measured when measurement moved
                if measured_delta > 0:
                    freed = measured_delta
        elif dry_run:
            freed = result.freed_hint_bytes or before
        else:
            freed = result.freed_hint_bytes or 0

        fail_lines = [d for d in result.details if "FAIL" in d or d.startswith("fail ")]
        partial = (not result.ok) or bool(fail_lines)
        errors: tuple[str, ...] = ()
        if not result.ok:
            errors = (result.message,) + tuple(fail_lines[:10])
        elif fail_lines:
            errors = tuple(fail_lines[:10])

        audit_path = None
        if not dry_run:
            ap = append_audit(
                {
                    "event": "purge_adapter",
                    "target_id": target_id,
                    "adapter": adapter.name,
                    "message": result.message,
                    "bytes": freed,
                    "bytes_before": before,
                    "bytes_after": after,
                    "partial": partial,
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
            errors=errors,
            audit_path=audit_path,
            used_vendor_cli=result.used_vendor_cli,
            remove_mode="vendor-cli" if result.used_vendor_cli else "adapter-fallback",
            partial=partial,
            bytes_before=before,
            bytes_after=after if not dry_run else None,
        )

    if not catalog_paths:
        raise PurgeError(f"target {target_id!r}: nothing on disk to purge")

    bytes_before = 0
    removed: list[str] = []
    errors_list: list[str] = []
    mode_used: str | None = None

    for path in catalog_paths:
        # already guarded; re-assert for clarity / resolve
        resolved = assert_purgeable(
            path, allowed_roots=allow_roots, target_id=target_id
        )
        measured = measure_cached(resolved, force=True)
        bytes_before += measured.bytes_total
        if dry_run:
            flag = " truncated" if measured.truncated else ""
            removed.append(
                f"WOULD clear {resolved} ({format_bytes(measured.bytes_total)}{flag})"
            )
            continue
        notes = clear_tree_best_effort(resolved, force_hard=force_hard)
        removed.extend(notes)
        mode_used = "hard" if force_hard else "recycle"
        for n in notes:
            if (
                n.startswith("recycle failed")
                or n.startswith("hard delete")
                or n.startswith("skip ")
                or n.startswith("root left")
            ):
                errors_list.append(n)

    bytes_after = 0
    if not dry_run:
        invalidate_many(catalog_paths)
        bytes_after = _measure_roots(catalog_paths)
        freed = max(0, bytes_before - bytes_after)
    else:
        freed = bytes_before

    partial = bool(errors_list)
    audit_path = None
    if not dry_run:
        ap = append_audit(
            {
                "event": "purge",
                "target_id": target_id,
                "risk": target.risk,
                "bytes": freed,
                "bytes_before": bytes_before,
                "bytes_after": bytes_after,
                "partial": partial,
                "paths": [str(p) for p in catalog_paths],
                "removed": removed,
                "errors": errors_list,
                "force_hard": force_hard,
                "remove_mode": mode_used,
            }
        )
        audit_path = str(ap)

    return PurgeResult(
        target_id=target_id,
        dry_run=dry_run,
        paths=tuple(str(p) for p in catalog_paths),
        bytes_freed_or_would=freed,
        removed=tuple(removed),
        errors=tuple(errors_list),
        audit_path=audit_path,
        used_vendor_cli=False,
        remove_mode=mode_used or ("recycle" if not force_hard else "hard"),
        partial=partial,
        bytes_before=bytes_before,
        bytes_after=bytes_after if not dry_run else None,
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
    if result.partial:
        lines.append(f"Partial: yes ({len(result.errors)} note(s))")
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
