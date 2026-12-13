"""Minimal MCP stdio server — scan / models / purge dry-run only (fail-closed)."""

from __future__ import annotations

import json
import sys
from typing import Any

from agent_roomba import __version__
from agent_roomba.adapters import get_adapter
from agent_roomba.mcp_tdqs import enrich_tools
from agent_roomba.purge import PurgeError, purge_target
from agent_roomba.scan import scan_all

PROTOCOL = "2024-11-05"

# Raw stubs; tools/list serves TDQS-enriched definitions (never deletes / never PASS).
_TOOLS_RAW = [
    {
        "name": "roomba_scan",
        "description": "Scan known AI/agent disk caches. Read-only.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "only": {"type": "array", "items": {"type": "string"}},
                "min_mb": {"type": "number"},
                "reclaimable": {"type": "boolean"},
            },
        },
    },
    {
        "name": "roomba_models",
        "description": "List Ollama / Hugging Face models and partial blobs.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {
                    "type": "string",
                    "enum": ["all", "ollama", "huggingface"],
                }
            },
        },
    },
    {
        "name": "roomba_purge_dry_run",
        "description": "Dry-run purge for a catalog target (never deletes).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "target": {"type": "string"},
                "items": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["target"],
        },
    },
    {
        "name": "roomba_clean_safe",
        "description": (
            "Dry-run only: preview reclaimable low-risk catalog targets "
            "(pip/uv/npm/cargo/… caches). Never deletes."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "min_mb": {"type": "number"},
            },
        },
    },
]

TOOLS = enrich_tools(_TOOLS_RAW)


def _ok_text(payload: Any) -> dict:
    text = json.dumps(payload, indent=2, ensure_ascii=False)
    return {"content": [{"type": "text", "text": text}]}


def _handle_tools_call(name: str, arguments: dict) -> dict:
    if name == "roomba_scan":
        only = arguments.get("only")
        min_mb = float(arguments.get("min_mb") or 0)
        report = scan_all(
            only=only,
            min_bytes=int(min_mb * 1024 * 1024),
            reclaimable_only=bool(arguments.get("reclaimable")),
            parallel=4,
        )
        return _ok_text(report.to_dict())

    if name == "roomba_models":
        source = arguments.get("source") or "all"
        sources = ("ollama", "huggingface") if source == "all" else (source,)
        items = []
        for s in sources:
            ad = get_adapter(s)
            if ad and ad.available():
                for it in ad.inventory():
                    items.append({**it, "adapter": s})
        return _ok_text(items)

    if name == "roomba_purge_dry_run":
        target = arguments.get("target")
        if not target:
            return _ok_text({"ok": False, "error": "target required"})
        try:
            result = purge_target(
                str(target),
                dry_run=True,
                confirm_yes=False,
                item_ids=arguments.get("items"),
            )
            return _ok_text(
                {
                    "ok": True,
                    "target_id": result.target_id,
                    "human": result.human,
                    "removed": list(result.removed),
                    "used_vendor_cli": result.used_vendor_cli,
                }
            )
        except PurgeError as exc:
            return _ok_text({"ok": False, "error": str(exc)})

    if name == "roomba_clean_safe":
        min_mb = float(arguments.get("min_mb") or 0)
        report = scan_all(
            min_bytes=int(min_mb * 1024 * 1024),
            risks={"low"},
            reclaimable_only=True,
            parallel=4,
        )
        previews = []
        for h in report.hits:
            try:
                result = purge_target(h.id, dry_run=True, confirm_yes=False)
                previews.append(
                    {
                        "target_id": h.id,
                        "human": result.human,
                        "bytes": result.bytes_freed_or_would,
                        "removed_sample": list(result.removed)[:5],
                    }
                )
            except PurgeError as exc:
                previews.append({"target_id": h.id, "error": str(exc)})
        return _ok_text(
            {
                "ok": True,
                "dry_run_only": True,
                "human_reclaimable": report.human_reclaimable,
                "previews": previews,
                "note": "MCP never deletes — run CLI/dashboard with --yes to clean",
            }
        )

    return _ok_text({"ok": False, "error": f"unknown tool: {name}"})


def _reply(msg_id: Any, result: dict) -> None:
    sys.stdout.write(
        json.dumps({"jsonrpc": "2.0", "id": msg_id, "result": result}) + "\n"
    )
    sys.stdout.flush()


def _reply_error(msg_id: Any, code: int, message: str) -> None:
    sys.stdout.write(
        json.dumps(
            {
                "jsonrpc": "2.0",
                "id": msg_id,
                "error": {"code": code, "message": message},
            }
        )
        + "\n"
    )
    sys.stdout.flush()


def run_stdio() -> int:
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        method = msg.get("method")
        msg_id = msg.get("id")
        if method == "initialize":
            _reply(
                msg_id,
                {
                    "protocolVersion": PROTOCOL,
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "dup-agent-roomba", "version": __version__},
                },
            )
            continue
        if method == "notifications/initialized":
            continue
        if method == "tools/list":
            _reply(msg_id, {"tools": TOOLS})
            continue
        if method == "tools/call":
            params = msg.get("params") or {}
            name = params.get("name")
            arguments = params.get("arguments") or {}
            try:
                _reply(msg_id, _handle_tools_call(str(name), dict(arguments)))
            except Exception as exc:  # noqa: BLE001 — surface to client
                _reply_error(msg_id, -32000, str(exc))
            continue
        if msg_id is not None:
            _reply_error(msg_id, -32601, f"method not found: {method}")
    return 0
