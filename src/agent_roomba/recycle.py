"""Windows Recycle Bin status + empty (fail-closed confirm)."""

from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass

from agent_roomba.audit import AuditError, append_audit, ensure_audit_writable


class RecycleError(Exception):
    pass


@dataclass(frozen=True)
class RecycleStatus:
    platform: str
    supported: bool
    item_count: int | None
    bytes_total: int | None
    human_size: str
    note_ru: str


def recycle_status() -> RecycleStatus:
    """
    Fast status only — count items, do NOT sum every file size
    (size walk hung the dashboard on large recycle bins).
    """
    if sys.platform != "win32":
        return RecycleStatus(
            platform=sys.platform,
            supported=False,
            item_count=None,
            bytes_total=None,
            human_size="—",
            note_ru="Очистка Корзины в дашборде сейчас только для Windows.",
        )

    # Count only — GetDetailsOf/Size loops were freezing the UI for minutes.
    ps = (
        "$shell = New-Object -ComObject Shell.Application; "
        "$bin = $shell.NameSpace(0x0a); "
        "if ($null -eq $bin) { '0' } else { @($bin.Items()).Count }"
    )
    try:
        proc = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                ps,
            ],
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return RecycleStatus(
            platform="win32",
            supported=True,
            item_count=None,
            bytes_total=None,
            human_size="?",
            note_ru="Корзина долго отвечает — можно всё равно нажать «Очистить Корзину».",
        )

    raw = (proc.stdout or "").strip().splitlines()
    line = raw[-1].strip() if raw else "0"
    try:
        count = int(line)
    except ValueError:
        count = 0

    if count <= 0:
        note = "Корзина пуста."
        human = "пусто"
    else:
        note = f"В Корзине примерно {count} элемент(ов). Размер не считаем (чтобы UI не зависал)."
        human = f"{count} шт."

    return RecycleStatus(
        platform="win32",
        supported=True,
        item_count=count,
        bytes_total=None,
        human_size=human,
        note_ru=note,
    )


def empty_recycle_bin(*, dry_run: bool, confirm_yes: bool) -> dict:
    if sys.platform != "win32":
        raise RecycleError("empty recycle bin supported on Windows only")
    if not dry_run and not confirm_yes:
        raise RecycleError("refuse empty recycle without confirm_yes")

    status = recycle_status()
    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "item_count": status.item_count,
            "bytes": status.bytes_total,
            "human": status.human_size,
            "note_ru": f"Превью: будет очищена Корзина Windows. Сейчас: {status.note_ru}",
        }

    try:
        ensure_audit_writable()
    except AuditError as exc:
        raise RecycleError(str(exc)) from exc

    # Fail-closed: do not swallow errors (R07).
    try:
        proc = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                "Clear-RecycleBin -Force -ErrorAction Stop",
            ],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RecycleError(f"Clear-RecycleBin timed out: {exc}") from exc

    after = recycle_status()
    stderr = (proc.stderr or "").strip()
    empty_after = (after.item_count or 0) == 0
    # Success = bin empty after; non-zero exit with residual items = fail (R07).
    ok = empty_after and (proc.returncode == 0 or (status.item_count or 0) == 0)
    if proc.returncode != 0 and not empty_after:
        ok = False
    elif empty_after:
        ok = True
    _, audit_ok = append_audit(
        {
            "event": "empty_recycle_bin",
            "before_count": status.item_count,
            "after_count": after.item_count,
            "powershell_code": proc.returncode,
            "ok": ok,
            "stderr": stderr[:500],
        }
    )
    if not ok:
        note = (
            f"Clear-RecycleBin failed (exit={proc.returncode}). "
            f"Сейчас: {after.note_ru}"
        )
        if stderr:
            note += f" stderr: {stderr[:200]}"
        return {
            "ok": False,
            "dry_run": False,
            "partial": True,
            "item_count_before": status.item_count,
            "bytes_before": status.bytes_total,
            "item_count_after": after.item_count,
            "human_before": status.human_size,
            "powershell_code": proc.returncode,
            "audit_ok": audit_ok,
            "note_ru": note,
            "error": note,
        }

    return {
        "ok": True,
        "dry_run": False,
        "item_count_before": status.item_count,
        "bytes_before": status.bytes_total,
        "item_count_after": after.item_count,
        "human_before": status.human_size,
        "powershell_code": proc.returncode,
        "audit_ok": audit_ok,
        "note_ru": "Корзина очищена.",
    }
