"""Glama TDQS enrichment for Agent Roomba MCP tools/list.

Presenter-grade pattern: front-loaded verb, Call first / Next / Not X,
annotations, param descriptions.
"""

from __future__ import annotations

from typing import Any

MIN_DESC_LEN = 140

PROP_DESCRIPTIONS: dict[str, str] = {
    "only": (
        "Optional list of catalog target ids to include; omit to scan all known adapters."
    ),
    "min_mb": (
        "Minimum size in megabytes for a hit to appear (0 = no floor). Inventory filter only."
    ),
    "reclaimable": (
        "When true, only report reclaimable / low-risk cache hits (still read-only)."
    ),
    "target": (
        "Catalog target id (required). Use roomba_scan first to discover ids."
    ),
    "items": (
        "Optional subset of item ids within the target (models/blobs)."
    ),
    "confirm": (
        "Must be true for roomba_clean to purge to Recycle Bin. False/omit → refuse."
    ),
    "confirm_id": (
        "For high-risk targets: must equal target id (same as CLI --confirm-id)."
    ),
}

# name -> (title, description, readOnly, destructive, idempotent, openWorld)
TOOL_SPECS: dict[str, tuple[str, str, bool, bool, bool, bool]] = {
    "roomba_scan": (
        "Scan AI/agent caches",
        "Discovery inventory: scan known AI/agent disk caches and return sizes/paths/"
        "reclaimable flags (optional only/min_mb/reclaimable). Call first so "
        "roomba_purge_dry_run and roomba_clean get exact target ids. Read-only — "
        "never deletes. Not one-target purge preview (roomba_purge_dry_run), not "
        "confirmed clean (roomba_clean). Scan ≠ cleaned.",
        True,
        False,
        True,
        False,
    ),
    "roomba_purge_dry_run": (
        "Dry-run one purge target",
        "Dry-run purge preview for one catalog target id (required; optional items). "
        "Returns what would be removed — never applies confirm/yes. Use after "
        "roomba_scan when you already know the target. Not confirmed clean "
        "(roomba_clean), not full inventory (roomba_scan). Dry-run ≠ delete.",
        True,
        False,
        True,
        False,
    ),
    "roomba_clean": (
        "Clean one target (confirm required)",
        "Purge one catalog target to the Recycle Bin. Requires confirm=true "
        "(optional confirm_id for high-risk; optional items). Never force-hard over "
        "MCP. Call roomba_purge_dry_run first to preview. Not a read-only scan "
        "(roomba_scan), not dry-run-only (roomba_purge_dry_run). confirm=false → refuse.",
        False,
        True,
        False,
        False,
    ),
}

SIBLING_ROUTING: dict[str, tuple[str, ...]] = {
    "roomba_scan": ("roomba_purge_dry_run", "roomba_clean"),
    "roomba_purge_dry_run": ("roomba_clean", "roomba_scan"),
    "roomba_clean": ("roomba_purge_dry_run", "roomba_scan"),
}


def enrich_tools(tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return tools/list payload with TDQS-oriented descriptions/annotations/params."""
    out: list[dict[str, Any]] = []
    for raw in tools:
        tool = dict(raw)
        name = str(tool.get("name") or "")
        spec = TOOL_SPECS.get(name)
        if spec:
            title, desc, read_only, destructive, idempotent, open_world = spec
            tool["description"] = desc
            tool["annotations"] = {
                "title": title,
                "readOnlyHint": read_only,
                "destructiveHint": destructive,
                "idempotentHint": idempotent,
                "openWorldHint": open_world,
            }
        else:
            desc = str(tool.get("description") or "").strip()
            tool["annotations"] = {
                "title": name.replace("roomba_", "").replace("_", " ").title() or name,
                "readOnlyHint": True,
                "destructiveHint": False,
                "idempotentHint": True,
                "openWorldHint": False,
            }
            if len(desc) < MIN_DESC_LEN:
                tool["description"] = (
                    f"{desc} Use for Agent Roomba local cache inventory. "
                    "Not a more specific roomba_* sibling when one fits."
                ).strip()

        schema = dict(tool.get("inputSchema") or {"type": "object", "properties": {}})
        props = dict(schema.get("properties") or {})
        for prop_name, prop_schema in list(props.items()):
            if not isinstance(prop_schema, dict):
                continue
            enriched = dict(prop_schema)
            if not str(enriched.get("description") or "").strip():
                shared = PROP_DESCRIPTIONS.get(prop_name)
                enriched["description"] = (
                    shared if shared else f"Parameter `{prop_name}` for {name}."
                )
            props[prop_name] = enriched
        schema["properties"] = props
        schema["additionalProperties"] = False
        if "type" not in schema:
            schema["type"] = "object"
        tool["inputSchema"] = schema
        out.append(tool)
    return out


def hygiene_errors(tools: list[dict[str, Any]]) -> list[str]:
    """Return TDQS hygiene failures (empty = pass)."""
    errors: list[str] = []
    names = {str(t.get("name") or "") for t in tools}
    for t in tools:
        name = str(t.get("name") or "")
        desc = str(t.get("description") or "").strip()
        ann = t.get("annotations") if isinstance(t.get("annotations"), dict) else {}
        title = str(ann.get("title") or "").strip()
        if not desc:
            errors.append(f"{name}: empty description")
            continue
        if desc.lower() == name.lower() or (title and desc.lower() == title.lower()):
            errors.append(f"{name}: tautological description")
        if len(desc) < MIN_DESC_LEN:
            errors.append(f"{name}: description length {len(desc)} < {MIN_DESC_LEN}")
        for hint in ("readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint"):
            if not isinstance(ann.get(hint), bool):
                errors.append(f"{name}: annotations.{hint} must be bool")
        if not title:
            errors.append(f"{name}: missing annotations.title")
        schema = t.get("inputSchema") or {}
        if schema.get("additionalProperties") is not False:
            errors.append(f"{name}: additionalProperties must be False")
        for prop_name, prop_schema in (schema.get("properties") or {}).items():
            if not isinstance(prop_schema, dict):
                errors.append(f"{name}.{prop_name}: property schema must be object")
                continue
            if not str(prop_schema.get("description") or "").strip():
                errors.append(f"{name}.{prop_name}: missing description")
        for sib in SIBLING_ROUTING.get(name, ()):
            if sib not in names:
                errors.append(f"{name}: sibling {sib} missing from tools/list")
            elif sib not in desc:
                errors.append(f"{name}: description must name sibling {sib!r}")
        if name not in TOOL_SPECS:
            errors.append(f"{name}: missing TOOL_SPECS entry")
    for name in sorted(set(TOOL_SPECS) - names):
        errors.append(f"{name}: TOOL_SPECS entry unused (tool missing)")
    return errors
