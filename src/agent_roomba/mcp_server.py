"""Minimal MCP stdio server — scan / dry-run / clean-with-confirm (fail-closed)."""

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

# Public tools/list surface (3). roomba_models handler kept for compatibility callers.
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
        "name": "roomba_clean",
        "description": (
            "Purge one catalog target to Recycle Bin. Requires confirm=true. "
            "Never uses force-hard over MCP."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "target": {"type": "string"},
                "confirm": {"type": "boolean"},
                "confirm_id": {"type": "string"},
                "items": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["target", "confirm"],
        },
    },
]

TOOLS = enrich_tools(_TOOLS_RAW)
EXPECTED_TOOL_NAMES = ("roomba_scan", "roomba_purge_dry_run", "roomba_clean")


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

    # Kept for older clients / tests; not listed in tools/list.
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

    if name in ("roomba_clean", "roomba_clean_safe"):
        # roomba_clean_safe alias: only preview when confirm is not true
        target = arguments.get("target")
        confirm = bool(arguments.get("confirm"))
        if name == "roomba_clean_safe" and not target:
            # legacy multi-target dry-run preview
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
                    "note": "Deprecated alias. Use roomba_purge_dry_run / roomba_clean.",
                }
            )

        if not target:
            return _ok_text({"ok": False, "error": "target required"})
        if not confirm:
            return _ok_text(
                {
                    "ok": False,
                    "error": "refused: set confirm=true to purge to Recycle Bin "
                    "(or call roomba_purge_dry_run first)",
                    "target": str(target),
                }
            )
        try:
            result = purge_target(
                str(target),
                dry_run=False,
                confirm_yes=True,
                confirm_id=arguments.get("confirm_id"),
                item_ids=arguments.get("items"),
                force_hard=False,
            )
            return _ok_text(
                {
                    "ok": True,
                    "dry_run": False,
                    "target_id": result.target_id,
                    "human": result.human,
                    "removed": list(result.removed),
                    "partial": result.partial,
                    "used_vendor_cli": result.used_vendor_cli,
                    "remove_mode": result.remove_mode,
                    "audit_path": result.audit_path,
                }
            )
        except PurgeError as exc:
            return _ok_text({"ok": False, "error": str(exc)})

    return _ok_text({"ok": False, "error": f"unknown tool: {name}"})


def selftest() -> int:
    names = [str(t.get("name") or "") for t in TOOLS]
    if tuple(names) != EXPECTED_TOOL_NAMES:
        sys.stderr.write(
            f"mcp selftest FAIL: tools={names!r} expected={EXPECTED_TOOL_NAMES!r}\n"
        )
        return 1
    errs = []
    try:
        from agent_roomba.mcp_tdqs import hygiene_errors

        errs = hygiene_errors(TOOLS)
    except Exception as exc:  # noqa: BLE001
        sys.stderr.write(f"mcp selftest FAIL: hygiene import/run: {exc}\n")
        return 1
    if errs:
        sys.stderr.write("mcp selftest FAIL:\n  " + "\n  ".join(errs) + "\n")
        return 1
    print(f"agent-roomba mcp --selftest OK ({len(TOOLS)} tools)")
    return 0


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
