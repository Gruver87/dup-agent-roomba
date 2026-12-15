"""OS trash status + empty (fail-closed confirm). Windows Recycle Bin; POSIX Trash."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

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


def _posix_trash_dirs() -> list[Path]:
    home = Path.home()
    if sys.platform == "darwin":
        return [home / ".Trash"]
    # XDG Trash (Linux / BSD with freedesktop)
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg) if xdg else home / ".local" / "share"
    return [base / "Trash" / "files", home / ".local" / "share" / "Trash" / "files"]


def _count_entries(root: Path) -> int | None:
    if not root.is_dir():
        return 0
    try:
        return sum(1 for _ in root.iterdir())
    except OSError:
        return None


def recycle_status() -> RecycleStatus:
    """
    Fast status only — count items, do NOT sum every file size
    (size walk hung the dashboard on large recycle bins).
    """
    if sys.platform == "win32":
        return _recycle_status_windows()

    count = 0
    any_dir = False
    for d in _posix_trash_dirs():
        if d.is_dir():
            any_dir = True
            n = _count_entries(d)
            if n is None:
                return RecycleStatus(
                    platform=sys.platform,
                    supported=True,
                    item_count=None,
                    bytes_total=None,
                    human_size="?",
                    note_ru="Корзина/Trash долго отвечает — удаление в Trash через send2trash всё равно работает.",
                )
            count += n
    if not any_dir and count == 0:
        note = "Trash пуст или каталог ещё не создан (удаление файлов всё равно идёт через send2trash)."
        human = "пусто"
    elif count <= 0:
        note = "Trash пуст."
        human = "пусто"
    else:
        note = f"В Trash примерно {count} элемент(ов). Размер не считаем (чтобы UI не зависал)."
        human = f"{count} шт."
    return RecycleStatus(
        platform=sys.platform,
        supported=True,
        item_count=count,
        bytes_total=None,
        human_size=human,
        note_ru=note,
    )


def _recycle_status_windows() -> RecycleStatus:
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
    if not dry_run and not confirm_yes:
        raise RecycleError("refuse empty recycle without confirm_yes")

    status = recycle_status()
    if dry_run:
        label = "Корзина Windows" if sys.platform == "win32" else "Trash"
        return {
            "ok": True,
            "dry_run": True,
            "item_count": status.item_count,
            "bytes": status.bytes_total,
            "human": status.human_size,
            "note_ru": f"Превью: будет очищена {label}. Сейчас: {status.note_ru}",
        }

    try:
        ensure_audit_writable()
    except AuditError as exc:
        raise RecycleError(str(exc)) from exc

    if sys.platform == "win32":
        return _empty_recycle_windows(status)

    if sys.platform == "darwin":
        return _empty_trash_macos(status)

    return _empty_trash_linux(status)


def _empty_recycle_windows(status: RecycleStatus) -> dict:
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
    ok = empty_after and (proc.returncode == 0 or (status.item_count or 0) == 0)
    if proc.returncode != 0 and not empty_after:
        ok = False
    elif empty_after:
        ok = True
    _, audit_ok = append_audit(
        {
            "event": "empty_recycle_bin",
            "platform": "win32",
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


def _empty_trash_macos(status: RecycleStatus) -> dict:
    try:
        proc = subprocess.run(
            ["osascript", "-e", 'tell application "Finder" to empty trash'],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RecycleError(f"empty trash failed: {exc}") from exc
    after = recycle_status()
    ok = proc.returncode == 0 and (after.item_count or 0) == 0
    _, audit_ok = append_audit(
        {
            "event": "empty_recycle_bin",
            "platform": "darwin",
            "before_count": status.item_count,
            "after_count": after.item_count,
            "osascript_code": proc.returncode,
            "ok": ok,
            "stderr": ((proc.stderr or "")[:500]),
        }
    )
    if not ok:
        note = f"Finder empty trash failed (exit={proc.returncode}). Сейчас: {after.note_ru}"
        return {
            "ok": False,
            "dry_run": False,
            "partial": True,
            "item_count_before": status.item_count,
            "item_count_after": after.item_count,
            "audit_ok": audit_ok,
            "note_ru": note,
            "error": note,
        }
    return {
        "ok": True,
        "dry_run": False,
        "item_count_before": status.item_count,
        "item_count_after": after.item_count,
        "audit_ok": audit_ok,
        "note_ru": "Trash очищен.",
    }


def _empty_trash_linux(status: RecycleStatus) -> dict:
    # Prefer gio when available (Freedesktop).
    if shutil.which("gio"):
        try:
            proc = subprocess.run(
                ["gio", "trash", "--empty"],
                capture_output=True,
                text=True,
                timeout=120,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RecycleError(f"gio trash --empty failed: {exc}") from exc
        after = recycle_status()
        ok = proc.returncode == 0 and (after.item_count or 0) == 0
        _, audit_ok = append_audit(
            {
                "event": "empty_recycle_bin",
                "platform": sys.platform,
                "method": "gio",
                "before_count": status.item_count,
                "after_count": after.item_count,
                "gio_code": proc.returncode,
                "ok": ok,
                "stderr": ((proc.stderr or "")[:500]),
            }
        )
        if not ok:
            note = f"gio trash --empty failed (exit={proc.returncode}). Сейчас: {after.note_ru}"
            return {
                "ok": False,
                "dry_run": False,
                "partial": True,
                "item_count_before": status.item_count,
                "item_count_after": after.item_count,
                "audit_ok": audit_ok,
                "note_ru": note,
                "error": note,
            }
        return {
            "ok": True,
            "dry_run": False,
            "item_count_before": status.item_count,
            "item_count_after": after.item_count,
            "audit_ok": audit_ok,
            "note_ru": "Trash очищен.",
        }

    # Fallback: clear known Trash dirs (files + info), never touch home root.
    cleared = 0
    errors: list[str] = []
    for files_dir in _posix_trash_dirs():
        info_dir = files_dir.parent / "info" if files_dir.name == "files" else None
        for d in (files_dir, info_dir):
            if d is None or not d.is_dir():
                continue
            try:
                for child in list(d.iterdir()):
                    try:
                        if child.is_dir() and not child.is_symlink():
                            shutil.rmtree(child)
                        else:
                            child.unlink(missing_ok=True)
                        cleared += 1
                    except OSError as exc:
                        errors.append(f"{child.name}: {exc}")
            except OSError as exc:
                errors.append(str(exc))
    after = recycle_status()
    ok = (after.item_count or 0) == 0 and not errors
    _, audit_ok = append_audit(
        {
            "event": "empty_recycle_bin",
            "platform": sys.platform,
            "method": "rm_trash_dirs",
            "before_count": status.item_count,
            "after_count": after.item_count,
            "cleared": cleared,
            "ok": ok,
            "errors": errors[:20],
        }
    )
    if not ok:
        note = f"Очистка Trash частичная (cleared={cleared}). Сейчас: {after.note_ru}"
        if errors:
            note += f" errors: {errors[0]}"
        return {
            "ok": False,
            "dry_run": False,
            "partial": True,
            "item_count_before": status.item_count,
            "item_count_after": after.item_count,
            "audit_ok": audit_ok,
            "note_ru": note,
            "error": note,
        }
    return {
        "ok": True,
        "dry_run": False,
        "item_count_before": status.item_count,
        "item_count_after": after.item_count,
        "audit_ok": audit_ok,
        "note_ru": "Trash очищен.",
    }
