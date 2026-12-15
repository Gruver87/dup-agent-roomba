"""Localhost-only HTTP dashboard + JSON API (fail-closed purge)."""

from __future__ import annotations

import json
import secrets
import subprocess
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from agent_roomba import __version__
from agent_roomba import progress as prog
from agent_roomba.adapters import get_adapter
from agent_roomba.audit import audit_log_path
from agent_roomba.catalog import TARGETS, get_target, resolve_existing
from agent_roomba.guards import running_guard_for
from agent_roomba.history import freed_summary
from agent_roomba.purge import PurgeError, purge_target
from agent_roomba.recycle import RecycleError, empty_recycle_bin, recycle_status
from agent_roomba.scan import scan_all
from agent_roomba.sizes import format_bytes
from agent_roomba.venvs import scan_venvs

STATIC_DIR = Path(__file__).resolve().parent / "static"

_scan_lock = threading.Lock()
_last_scan: dict[str, Any] | None = None
# Per-process CSRF token for mutating POSTs (injected into index.html).
_DASH_TOKEN: str = secrets.token_urlsafe(24)


def roomba_home() -> Path:
    return Path.home() / ".agent-roomba"


def scratch_map() -> dict[str, Any]:
    """Where audit/history live. Not PASS. Never wipes DUP_Projects."""
    home = roomba_home()
    audit = audit_log_path()
    return {
        "ok": True,
        "ready": False,
        "roomba_home": str(home),
        "roomba_home_exists": home.is_dir(),
        "audit_path": str(audit),
        "audit_exists": Path(audit).is_file(),
        "note": (
            "Scratch map — ~/.agent-roomba audit/history. "
            "Not DUP_Projects. Not PASS."
        ),
    }


def browse_folder(*, initial: str = "", title: str = "Roomba — folder") -> dict[str, Any]:
    """Native FolderBrowserDialog (Windows). On POSIX paste path by hand."""
    start = (initial or "").strip().replace("'", "")
    start_line = ""
    if start and Path(start).is_dir():
        start_line = f"$d.SelectedPath = '{start}'; "
    safe_title = title.replace("'", "")
    script = (
        "Add-Type -AssemblyName System.Windows.Forms; "
        "$owner = New-Object System.Windows.Forms.Form; "
        "$owner.TopMost = $true; "
        "$owner.ShowInTaskbar = $false; "
        "$owner.WindowState = 'Minimized'; "
        "$owner.Show(); "
        "$d = New-Object System.Windows.Forms.FolderBrowserDialog; "
        f"$d.Description = '{safe_title}'; "
        "$d.ShowNewFolderButton = $false; "
        + start_line
        + "$r = $d.ShowDialog($owner); "
        "$owner.Dispose(); "
        "if ($r -eq [System.Windows.Forms.DialogResult]::OK) "
        "{ [Console]::Out.Write($d.SelectedPath) }"
    )
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-STA", "-Command", script],
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"ok": False, "error": str(exc), "ready": False}
    chosen = (proc.stdout or "").strip()
    if not chosen:
        return {"ok": False, "cancelled": True, "error": "cancelled", "ready": False}
    path = Path(chosen).expanduser()
    try:
        path = path.resolve()
    except OSError as exc:
        return {"ok": False, "error": str(exc), "ready": False}
    if not path.is_dir():
        return {"ok": False, "error": f"not a directory: {path}", "ready": False}
    return {
        "ok": True,
        "path": str(path),
        "ready": False,
        "note": "Folder chosen — not PASS. Catalog purge still allow-listed.",
    }


def _loopback_host(hostname: str) -> bool:
    h = (hostname or "").strip().lower().strip("[]")
    return h in {"127.0.0.1", "localhost", "::1"}


def _loopback_origin(value: str) -> bool:
    """Exact scheme+host(+port) match — never prefix startswith (R01)."""
    from urllib.parse import urlsplit

    v = (value or "").strip()
    if not v:
        return False  # mutations must send Origin or Referer
    try:
        parts = urlsplit(v)
    except ValueError:
        return False
    if parts.scheme.lower() != "http":
        return False
    if not _loopback_host(parts.hostname or ""):
        return False
    # Reject userinfo / weird nets; path may be present on Referer.
    if parts.username or parts.password:
        return False
    return True


def _loopback_host_header(value: str, *, port: int | None = None) -> bool:
    """Host allow-list for every request (R01)."""
    raw = (value or "").strip().lower()
    if not raw:
        return False
    # Strip port
    if raw.startswith("["):
        # [::1]:8788
        if "]" in raw:
            host = raw[1 : raw.index("]")]
            rest = raw[raw.index("]") + 1 :]
            host_port = int(rest[1:]) if rest.startswith(":") and rest[1:].isdigit() else None
        else:
            return False
    elif raw.count(":") == 1 and not raw.startswith("::"):
        host, _, p = raw.partition(":")
        host_port = int(p) if p.isdigit() else None
    else:
        host, host_port = raw, None
    if not _loopback_host(host):
        return False
    if port is not None and host_port is not None and host_port != port:
        return False
    return True

PLAIN_RU = {
    "ollama": "Локальные нейросети Ollama (большие файлы)",
    "huggingface": "Скачанные модели Hugging Face",
    "playwright": "Браузеры для автотестов",
    "agent-logs": "Логи и дампы агентов Cursor/Grok",
    "uv": "Кэш пакетов uv — безопасно чистить",
    "pip": "Кэш pip — безопасно чистить",
    "cargo": "Кэш Rust/Cargo — безопасно чистить",
    "npm": "Кэш npm — безопасно чистить",
    "poetry": "Кэш Poetry",
    "yarn": "Кэш Yarn",
    "pnpm": "Кэш pnpm",
    "torch": "Кэш PyTorch",
    "whisper": "Модели Whisper",
    "lmstudio": "Модели LM Studio",
    "gpt4all": "Модели GPT4All",
    "comfyui": "Модели ComfyUI (осторожно)",
    "claude-cache": "Кэши Claude (не чаты)",
    "codex-cache": "Кэш/логи Codex",
    "cursor-cache": "Cache/GPUCache/logs Cursor",
    "docker-builder": "Кэш Docker builder (без volumes)",
    "docker-wsl": "Диск Docker Desktop — Roomba НЕ удаляет",
    "conda-pkgs": "Кэш пакетов Conda",
    "go-mod": "Кэш модулей Go",
    "tiktoken": "Кэш tiktoken",
    "nltk": "Данные NLTK",
    "hf-hub-cache": "Отдельный HF hub cache",
}

PLAIN_EN = {
    "ollama": "Local Ollama models (large files)",
    "huggingface": "Downloaded Hugging Face models",
    "playwright": "Browsers for automated tests",
    "agent-logs": "Cursor/Grok agent logs & dumps",
    "uv": "uv package cache — safe to clean",
    "pip": "pip download cache — safe to clean",
    "cargo": "Rust/Cargo cache — safe to clean",
    "npm": "npm cache — safe to clean",
    "poetry": "Poetry cache",
    "yarn": "Yarn cache",
    "pnpm": "pnpm cache",
    "torch": "PyTorch hub cache",
    "whisper": "Whisper models",
    "lmstudio": "LM Studio models",
    "gpt4all": "GPT4All models",
    "comfyui": "ComfyUI models (careful)",
    "claude-cache": "Claude caches (not chats)",
    "codex-cache": "Codex cache/logs",
    "cursor-cache": "Cursor Cache/GPUCache/logs",
    "docker-builder": "Docker builder cache (no volumes)",
    "docker-wsl": "Docker Desktop disk — Roomba will NOT delete",
    "conda-pkgs": "Conda package cache",
    "go-mod": "Go module cache",
    "tiktoken": "tiktoken cache",
    "nltk": "NLTK data",
    "hf-hub-cache": "Separate HF hub cache",
}

CALM_RU = {
    "pip": "Можно спокойно. Это только кэш загрузок pip — программы не сломаются, при установке скачается снова.",
    "uv": "Можно спокойно. Кэш uv. Нужное подтянется при следующем install.",
    "npm": "Можно спокойно. Кэш npm. npm install скачает заново.",
    "yarn": "Можно спокойно. Кэш Yarn — пересоздастся.",
    "pnpm": "Можно спокойно. Store/кэш pnpm — восстановится.",
    "poetry": "Можно спокойно. Кэш Poetry.",
    "cargo": "Можно спокойно. Кэш crates.io — при сборке Rust скачается снова.",
    "go-mod": "Можно спокойно. Кэш модулей Go.",
    "torch": "Можно спокойно. Кэш torch.hub — скачается при следующем использовании.",
    "tiktoken": "Можно спокойно. Маленький кэш токенизатора.",
    "nltk": "Можно спокойно. Данные NLTK скачаются снова при необходимости.",
    "ollama": "Можно, но модель пропадёт с диска. Нужную потом снова: ollama pull. Код/проекты не трогаем.",
    "huggingface": "Можно, но модели HF удалятся. При следующем запуске скачаются снова (долго/интернет).",
    "playwright": "Можно. Браузеры для тестов. Потом: playwright install.",
    "agent-logs": "Можно. Старые логи агентов. История чатов/дампов в этих папках пропадёт.",
    "lmstudio": "Можно, но GGUF моделей не станет — качать заново.",
    "gpt4all": "Можно, модели GPT4All удалятся с диска.",
    "whisper": "Можно, веса Whisper скачаются снова.",
    "conda-pkgs": "Можно для pkgs-кэша. Сами окружения conda не удаляем.",
    "comfyui": "Осторожно: большие чекпоинты. Только если COMFYUI_MODELS выставлен.",
    "claude-cache": "Можно. Кэш Claude, не чаты и не settings.",
    "codex-cache": "Можно. cache/tmp/logs Codex — не auth.",
    "cursor-cache": "Можно. Закрой Cursor если можно. Не settings/чаты.",
    "docker-builder": "Можно. Только builder prune. Volumes и remote DOCKER_HOST не трогаем.",
    "docker-wsl": "Roomba НЕ чистит. Смотри Docker Desktop сами.",
    "hf-hub-cache": "Как Hugging Face — модели уйдут, потом скачаются снова.",
}

CALM_EN = {
    "pip": "Safe. pip download cache only — apps keep working; next install re-fetches.",
    "uv": "Safe. uv cache; next install refills what you need.",
    "npm": "Safe. npm cache; npm install downloads again.",
    "yarn": "Safe. Yarn cache will rebuild.",
    "pnpm": "Safe. pnpm store/cache will restore.",
    "poetry": "Safe. Poetry cache.",
    "cargo": "Safe. crates.io cache — Rust builds re-download.",
    "go-mod": "Safe. Go module cache.",
    "torch": "Safe. torch.hub cache — re-downloads on next use.",
    "tiktoken": "Safe. Small tokenizer cache.",
    "nltk": "Safe. NLTK data can re-download when needed.",
    "ollama": "OK, but the model leaves disk. Re-pull with ollama pull. Code/projects untouched.",
    "huggingface": "OK, but HF models are removed. Next run re-downloads (slow/network).",
    "playwright": "OK. Test browsers. Then: playwright install.",
    "agent-logs": "OK. Old agent logs/dumps in these folders will be gone.",
    "lmstudio": "OK, but GGUF models go away — download again.",
    "gpt4all": "OK, GPT4All models leave disk.",
    "whisper": "OK, Whisper weights re-download later.",
    "conda-pkgs": "OK for pkgs cache. Named conda envs are not removed.",
    "comfyui": "Careful: large checkpoints. Only if COMFYUI_MODELS is set.",
    "claude-cache": "OK. Claude cache — not chats/settings.",
    "codex-cache": "OK. Codex cache/tmp/logs — not auth.",
    "cursor-cache": "OK. Close Cursor if you can. Not settings/chats.",
    "docker-builder": "OK. builder prune only. Never volumes / remote DOCKER_HOST.",
    "docker-wsl": "Roomba will NOT clean this. Use Docker Desktop yourself.",
    "hf-hub-cache": "Like Hugging Face — models go, then re-download.",
}

_CALM_RU_DEFAULT = "Почистится только эта цель из списка. Сначала лучше нажать «Превью»."
_CALM_EN_DEFAULT = "Only this catalog target is cleaned. Prefer Preview first."


def _json_bytes(payload: Any, status: int = 200) -> tuple[int, bytes, str]:
    body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    return status, body, "application/json; charset=utf-8"


def _doctor_payload() -> dict:
    rows = []
    for t in TARGETS:
        paths = resolve_existing(t)
        adapter = get_adapter(t.id)
        # docker-builder has no paths — present if adapter available
        present = bool(paths) or (
            t.id == "docker-builder" and adapter is not None and adapter.available()
        )
        rows.append(
            {
                "id": t.id,
                "title": t.title,
                "plain_ru": PLAIN_RU.get(t.id, t.title),
                "plain_en": PLAIN_EN.get(t.id, t.title),
                "risk": t.risk,
                "purge_allowed": t.purge_allowed,
                "present": present,
                "paths": [str(p) for p in paths],
                "adapter": adapter.name if adapter and adapter.available() else None,
                "guard": running_guard_for(t.id),
            }
        )
    return {
        "version": __version__,
        "audit_log": str(audit_log_path()),
        "targets": rows,
        "present_count": sum(1 for r in rows if r["present"]),
        "catalog_count": len(rows),
    }


def _hits_from_report(report) -> list[dict]:
    hits = []
    for h in report.hits:
        bucket = (
            "safe"
            if h.risk == "low" and h.purge_allowed
            else ("review" if h.purge_allowed else "report_only")
        )
        guard = running_guard_for(h.id)
        hits.append(
            {
                "id": h.id,
                "title": h.title,
                "plain_ru": PLAIN_RU.get(h.id, h.title),
                "plain_en": PLAIN_EN.get(h.id, h.title),
                "calm_ru": CALM_RU.get(h.id, _CALM_RU_DEFAULT),
                "calm_en": CALM_EN.get(h.id, _CALM_EN_DEFAULT),
                "fear_free": bucket == "safe",
                "risk": h.risk,
                "bucket": bucket,
                "purge_allowed": h.purge_allowed,
                "bytes": h.bytes_total,
                "human_size": h.human_size,
                "file_count": h.file_count,
                "paths": list(h.paths)[:8],
                "path_count": len(h.paths),
                "guard": guard,
                "nearly_empty": h.bytes_total < 64 * 1024,
                "action_label_ru": (
                    "Чистить спокойно"
                    if bucket == "safe"
                    else ("Очистить" if h.purge_allowed else "Только смотреть")
                ),
                "action_label_en": (
                    "Clean safely"
                    if bucket == "safe"
                    else ("Clean" if h.purge_allowed else "View only")
                ),
                "action_label": (
                    "Чистить спокойно"
                    if bucket == "safe"
                    else ("Очистить" if h.purge_allowed else "Только смотреть")
                ),
            }
        )
    return hits


def _scan_payload(min_mb: float = 0.0) -> dict:
    try:
        report = scan_all(
            min_bytes=int(min_mb * 1024 * 1024),
            parallel=4,
            reclaimable_only=False,
        )
        payload = {
            "generated_at": report.generated_at,
            "bytes_total": report.bytes_total,
            "human_total": report.human_total,
            "bytes_reclaimable": report.bytes_reclaimable,
            "human_reclaimable": report.human_reclaimable,
            "hits": _hits_from_report(report),
            "missing_targets": list(report.missing_targets),
            "note_ru": "Это только осмотр. Ничего не удалено.",
            "note_en": "Scan only. Nothing was deleted.",
            "legend_ru": {
                "safe": "Зелёные — кэши. Можно чистить спокойно, программы не ломаются.",
                "review": "Жёлтые — модели/логи. Можно, но файлы пропадут (часто скачаются снова).",
                "report_only": "Красные — только смотрим. Кнопок удаления нет.",
            },
            "legend_en": {
                "safe": "Green — caches. Safe to clean; apps keep working.",
                "review": "Yellow — models/logs. OK, but files leave disk (often re-download).",
                "report_only": "Red — report only. No delete buttons.",
            },
        }
    except Exception as exc:  # noqa: BLE001
        prog.finish(f"error: {exc}")
        raise
    global _last_scan
    with _scan_lock:
        _last_scan = payload
    # Publish result BEFORE marking idle so poll never sees running=false + empty result
    prog.finish("scan complete")
    return payload


def _start_scan_async(min_mb: float = 0.0) -> dict:
    snap = prog.snapshot()
    if snap.get("running"):
        return {
            "ok": True,
            "started": False,
            "progress": snap,
            "note_ru": "Скан уже идёт.",
            "note_en": "Scan already running.",
        }

    # Mark running immediately so poll clients don't race an idle snapshot
    prog.reset(total=max(1, len(TARGETS)))
    with _scan_lock:
        # clear stale so UI waits for this run
        global _last_scan
        _last_scan = None

    def _run() -> None:
        try:
            _scan_payload(min_mb=min_mb)
        except Exception as exc:  # noqa: BLE001 — surface in progress
            prog.finish(f"error: {exc}")

    threading.Thread(target=_run, name="roomba-scan", daemon=True).start()
    return {
        "ok": True,
        "started": True,
        "progress": prog.snapshot(),
        "note_ru": "Скан запущен.",
        "note_en": "Scan started.",
    }


def _models_payload() -> dict:
    items = []
    for name in ("ollama", "huggingface"):
        ad = get_adapter(name)
        if not ad or not ad.available():
            continue
        for it in ad.inventory():
            iid = str(it.get("id") or "")
            if iid.lower() in {"id", "repo"} or iid.lower().startswith("found "):
                continue
            if it.get("kind") == "ollama-manifest":
                continue
            size = it.get("size_label")
            if not size:
                size = format_bytes(int(it.get("bytes") or 0))
            elif it.get("kind") == "ollama-model" and str(size).replace(".", "", 1).isdigit():
                size = f"{size} GB"
            items.append(
                {
                    "adapter": name,
                    "id": iid,
                    "kind": it.get("kind"),
                    "size": size,
                    "bytes": it.get("bytes"),
                    "age_days": it.get("age_days"),
                    "stale": it.get("stale"),
                    "modified_label": it.get("modified_label"),
                    "notes": it.get("notes"),
                }
            )
    return {
        "items": items,
        "note_ru": "Список моделей + давность (mtime). Удаление — кнопкой ниже с подтверждением.",
        "note_en": "Model list + age (mtime). Delete via the button with confirm.",
    }


def _purge_payload(body: dict) -> tuple[dict, int]:
    target = str(body.get("target") or "").strip()
    dry_run = bool(body.get("dry_run", True))
    confirm_yes = bool(body.get("confirm_yes", False))
    force_hard = bool(body.get("force_hard", False))
    items = body.get("items")
    if items is not None and not isinstance(items, list):
        return {"ok": False, "error": "items must be a list"}, 400
    if not target:
        return {"ok": False, "error": "target required"}, 400
    t = get_target(target)
    if t is None:
        return {"ok": False, "error": f"unknown target: {target}"}, 404
    if not dry_run and not confirm_yes:
        return {
            "ok": False,
            "error": "refuse real delete without confirm_yes=true",
        }, 400
    confirm_id = body.get("confirm_id")
    ignore_guard = bool(body.get("ignore_running_guard", False))
    guard = running_guard_for(target)
    # Soft nudge: if app running and user hasn't overridden, return 409 with clear RU note
    if (
        not dry_run
        and guard.get("blocked")
        and not ignore_guard
    ):
        return {
            "ok": False,
            "error": guard.get("note_ru")
            or "Приложение запущено — закрой или подтверди ещё раз.",
            "guard": guard,
            "needs_ignore_running_guard": True,
        }, 409
    try:
        result = purge_target(
            target,
            dry_run=dry_run,
            confirm_yes=confirm_yes and not dry_run,
            confirm_id=str(confirm_id) if confirm_id else None,
            force_hard=force_hard,
            item_ids=[str(x) for x in items] if items else None,
            ignore_running_guard=ignore_guard or dry_run,
        )
    except PurgeError as exc:
        msg = str(exc)
        # Fresh CI (esp. macOS) often has no pip/cache roots yet. Dry-run
        # preview should still be 200 empty — not a hard refuse — while real
        # deletes keep fail-closed PurgeError → 400.
        if dry_run and (
            "no validated catalog roots" in msg or "nothing on disk" in msg
        ):
            return {
                "ok": True,
                "dry_run": True,
                "target_id": target,
                "human": "0 B",
                "bytes": 0,
                "removed": ["nothing on disk (dry-run)"],
                "errors": [],
                "remove_mode": "none",
                "used_vendor_cli": False,
                "audit_path": None,
                "partial": False,
                "guard": guard,
                "note_ru": "Превью — на диске пока нечего чистить.",
                "note_en": "Preview — nothing on disk to clean yet.",
            }, 200
        return {"ok": False, "error": msg}, 400
    if result.dry_run:
        note_ru = "Превью — ничего не удалено."
        note_en = "Preview — nothing deleted."
    else:
        note_ru = f"Готово · ~{result.human}. Обычно в Корзине / Trash."
        note_en = f"Done · ~{result.human}. Usually in the Recycle Bin."
    if result.errors:
        note_ru += " Есть ошибки — смотри журнал."
        note_en += " Some errors — see the journal."
    if result.partial:
        note_ru += " Частично."
        note_en += " Partial."
    return {
        "ok": True,
        "dry_run": result.dry_run,
        "target_id": result.target_id,
        "human": result.human,
        "bytes": result.bytes_freed_or_would,
        "removed": list(result.removed),
        "errors": list(result.errors),
        "remove_mode": result.remove_mode,
        "used_vendor_cli": result.used_vendor_cli,
        "audit_path": result.audit_path,
        "partial": result.partial,
        "guard": guard,
        "note_ru": note_ru,
        "note_en": note_en,
    }, 200


class DashboardHandler(BaseHTTPRequestHandler):
    server_version = f"AgentRoombaDashboard/{__version__}"

    def log_message(self, fmt: str, *args: Any) -> None:
        sys_stderr = __import__("sys").stderr
        sys_stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def _refuse_mutation(self, message: str, code: int = 403) -> None:
        status, payload, ctype = _json_bytes({"ok": False, "error": message}, code)
        self._send(status, payload, ctype)

    def _server_port(self) -> int | None:
        try:
            return int(self.server.server_address[1])  # type: ignore[attr-defined]
        except Exception:
            return None

    def _check_host_header(self) -> str | None:
        host = self.headers.get("Host") or ""
        if not _loopback_host_header(host, port=self._server_port()):
            return "Host not allowed (localhost only)"
        return None

    def _check_mutation_headers(self) -> str | None:
        """Return error message if POST is not allowed; None if OK."""
        bad_host = self._check_host_header()
        if bad_host:
            return bad_host
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype != "application/json":
            return "Content-Type must be application/json"
        token = self.headers.get("X-Roomba-Token") or ""
        if not token or not secrets.compare_digest(token, _DASH_TOKEN):
            return "missing or invalid X-Roomba-Token"
        origin = self.headers.get("Origin") or ""
        referer = self.headers.get("Referer") or ""
        if origin:
            if not _loopback_origin(origin):
                return "Origin not allowed (localhost only)"
        elif referer:
            if not _loopback_origin(referer):
                return "Referer not allowed (localhost only)"
        else:
            return "Origin or Referer required (localhost only)"
        site = (self.headers.get("Sec-Fetch-Site") or "").strip().lower()
        if site and site not in {"same-origin", "none", "same-site"}:
            return "Sec-Fetch-Site not allowed"
        return None

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(str(exc)) from exc
        if not isinstance(data, dict):
            raise ValueError("JSON object required")
        return data

    def do_GET(self) -> None:  # noqa: N802
        bad_host = self._check_host_header()
        if bad_host:
            self._refuse_mutation(bad_host, 403)
            return
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path in ("/", "/index.html"):
            index = STATIC_DIR / "index.html"
            html = index.read_text(encoding="utf-8")
            html = html.replace("__ROOMBA_TOKEN__", _DASH_TOKEN)
            html = html.replace("__ROOMBA_VERSION__", __version__)
            body = html.encode("utf-8")
            self._send(200, body, "text/html; charset=utf-8")
            return
        if path == "/api/health":
            status, body, ctype = _json_bytes(
                {
                    "ok": True,
                    "ready": False,
                    "version": __version__,
                    "bind": "127.0.0.1",
                    "csrf": True,
                    "scratch": scratch_map(),
                    "honesty_en": "green Clean = catalog dry-run/confirm · not PASS · ready=false",
                    "honesty_ru": "зелёный Чистить = каталог dry-run/confirm · не PASS · ready=false",
                }
            )
            self._send(status, body, ctype)
            return
        if path == "/api/scratch":
            status, body, ctype = _json_bytes(scratch_map())
            self._send(status, body, ctype)
            return
        if path == "/api/doctor":
            status, body, ctype = _json_bytes(_doctor_payload())
            self._send(status, body, ctype)
            return
        if path == "/api/scan":
            min_mb = float((qs.get("min_mb") or ["0"])[0])
            status, body, ctype = _json_bytes(_scan_payload(min_mb=min_mb))
            self._send(status, body, ctype)
            return
        if path == "/api/scan/progress":
            with _scan_lock:
                last = _last_scan
            status, body, ctype = _json_bytes(
                {
                    "progress": prog.snapshot(),
                    "result": last if not prog.snapshot().get("running") else None,
                }
            )
            self._send(status, body, ctype)
            return
        if path == "/api/models":
            status, body, ctype = _json_bytes(_models_payload())
            self._send(status, body, ctype)
            return
        if path == "/api/history":
            days = int((qs.get("days") or ["30"])[0])
            status, body, ctype = _json_bytes(freed_summary(days=days))
            self._send(status, body, ctype)
            return
        if path == "/api/docker":
            ad = get_adapter("docker-builder")
            items = ad.inventory() if ad and ad.available() else []
            status, body, ctype = _json_bytes(
                {
                    "available": bool(ad and ad.available()),
                    "items": items,
                    "note_ru": "Только docker system df / builder prune. Volumes не трогаем.",
                }
            )
            self._send(status, body, ctype)
            return
        if path == "/api/venvs":
            roots_raw = (qs.get("roots") or [""])[0]
            roots = [Path(p) for p in roots_raw.split(";") if p.strip()]
            if not roots:
                roots = [Path.home() / "Desktop", Path.home() / "Documents"]
            status, body, ctype = _json_bytes(scan_venvs(roots))
            self._send(status, body, ctype)
            return
        if path == "/api/recycle":
            st = recycle_status()
            status, body, ctype = _json_bytes(
                {
                    "platform": st.platform,
                    "supported": st.supported,
                    "item_count": st.item_count,
                    "bytes": st.bytes_total,
                    "human_size": st.human_size,
                    "note_ru": st.note_ru,
                }
            )
            self._send(status, body, ctype)
            return

        self._send(404, b'{"ok":false,"error":"not found"}', "application/json")

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        bad = self._check_mutation_headers()
        if bad:
            self._refuse_mutation(bad, 403)
            return
        try:
            body = self._read_json()
        except ValueError as exc:
            status, payload, ctype = _json_bytes({"ok": False, "error": str(exc)}, 400)
            self._send(status, payload, ctype)
            return

        if parsed.path == "/api/browse-folder":
            status, payload, ctype = _json_bytes(
                browse_folder(
                    initial=str(body.get("path") or roomba_home()),
                    title=str(body.get("title") or "Roomba — folder"),
                )
            )
            self._send(status, payload, ctype)
            return

        if parsed.path == "/api/scan/start":
            min_mb = float(body.get("min_mb") or 0)
            status, payload, ctype = _json_bytes(_start_scan_async(min_mb=min_mb))
            self._send(status, payload, ctype)
            return

        if parsed.path == "/api/purge":
            result, code = _purge_payload(body)
            status, payload, ctype = _json_bytes(result, code)
            self._send(status, payload, ctype)
            return

        if parsed.path == "/api/recycle/empty":
            dry_run = bool(body.get("dry_run", True))
            confirm_yes = bool(body.get("confirm_yes", False))
            confirm_phrase = str(body.get("confirm_phrase") or "").strip()
            if not dry_run:
                # Fail-closed: emptying Recycle Bin is global and irreversible.
                if confirm_phrase.upper() not in {"КОРЗИНА", "RECYCLE", "EMPTY"}:
                    status, payload, ctype = _json_bytes(
                        {
                            "ok": False,
                            "error": (
                                "refuse empty recycle without confirm_phrase "
                                "КОРЗИНА / RECYCLE / EMPTY "
                                "(deletes non-AI files too)"
                            ),
                        },
                        400,
                    )
                    self._send(status, payload, ctype)
                    return
            try:
                result = empty_recycle_bin(dry_run=dry_run, confirm_yes=confirm_yes)
            except RecycleError as exc:
                status, payload, ctype = _json_bytes(
                    {"ok": False, "error": str(exc)}, 400
                )
                self._send(status, payload, ctype)
                return
            code = 200 if result.get("ok") else 400
            status, payload, ctype = _json_bytes(result, code)
            self._send(status, payload, ctype)
            return

        self._send(404, b'{"ok":false,"error":"not found"}', "application/json")


def run_dashboard(
    *,
    host: str = "127.0.0.1",
    port: int = 8788,
    open_browser: bool = True,
) -> int:
    global _DASH_TOKEN
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("dashboard binds localhost only (refuse non-local host)")

    _DASH_TOKEN = secrets.token_urlsafe(24)
    httpd = ThreadingHTTPServer((host, port), DashboardHandler)
    url = f"http://{host}:{port}/"
    print("=" * 64)
    print(f"Agent Roomba console {__version__}")
    print(f"Open: {url}")
    print("Local only. ready=false. Ctrl+C to stop.")
    print("=" * 64)

    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nDashboard stopped.")
    finally:
        httpd.server_close()
    return 0
