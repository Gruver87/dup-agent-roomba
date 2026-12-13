"""Glama TDQS enrichment for Agent Roomba MCP tools/list.

Targets TDQS 1.2: purpose, when/when-not siblings, annotations, param descriptions.
MCP surface stays fail-closed: never deletes; never PASS / soak.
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
    "source": (
        "Model inventory source: all | ollama | huggingface (enum). Not a disk-cache scan."
    ),
    "target": (
        "Catalog target id to dry-run purge (required). Never deletes over MCP."
    ),
    "items": (
        "Optional subset of item ids within the target for the dry-run preview."
    ),
}

# name -> (title, description, readOnly, destructive, idempotent, openWorld)
TOOL_SPECS: dict[str, tuple[str, str, bool, bool, bool, bool]] = {
    "roomba_scan": (
        "Scan AI/agent caches",
        "Inventory known AI/agent disk caches (sizes, paths, reclaimable flags). "
        "Read-only filesystem scan — never deletes. Use when you need a full catalog "
        "map before deciding what to clean. When-not: roomba_clean_safe for low-risk "
        "dry-run purge previews; roomba_purge_dry_run for one named target; "
        "roomba_models for Ollama/Hugging Face model blobs (not generic caches). "
        "Scan ≠ cleaned / ≠ PASS.",
        True,
        False,
        True,
        False,
    ),
    "roomba_models": (
        "List model stores",
        "List Ollama and/or Hugging Face installed models and partial blobs via "
        "adapters (source=all|ollama|huggingface). Read-only inventory of model "
        "stores — not a generic cache scan. Use when auditing model disk use. "
        "When-not: roomba_scan for vendor/agent caches; roomba_purge_dry_run to "
        "preview deleting a catalog target; roomba_clean_safe for low-risk cache "
        "previews. Models list ≠ deleted / ≠ PASS.",
        True,
        False,
        True,
        False,
    ),
    "roomba_purge_dry_run": (
        "Dry-run one purge target",
        "Dry-run purge preview for a single catalog target id (required). Returns "
        "what would be removed — MCP never deletes and never confirms destructive "
        "apply. Use when you already know the target id from roomba_scan. When-not: "
        "roomba_clean_safe to preview many low-risk reclaimable targets at once; "
        "roomba_scan for inventory without purge planning; roomba_models for model "
        "stores. Dry-run ≠ delete / ≠ PASS.",
        True,
        False,
        True,
        False,
    ),
    "roomba_clean_safe": (
        "Preview low-risk reclaim",
        "Dry-run only: preview reclaimable low-risk catalog targets (pip/uv/npm/"
        "cargo/… caches) above optional min_mb. Builds purge previews without "
        "deleting — MCP never applies --yes. Use for a safe multi-target reclaim "
        "plan. When-not: roomba_purge_dry_run for one explicit target; roomba_scan "
        "for full inventory including higher-risk hits; roomba_models for model "
        "blobs. Preview ≠ cleaned / ≠ PASS.",
        True,
        False,
        True,
        False,
    ),
}

SIBLING_ROUTING: dict[str, tuple[str, ...]] = {
    "roomba_scan": ("roomba_clean_safe", "roomba_purge_dry_run", "roomba_models"),
    "roomba_models": ("roomba_scan", "roomba_purge_dry_run", "roomba_clean_safe"),
    "roomba_purge_dry_run": ("roomba_clean_safe", "roomba_scan", "roomba_models"),
    "roomba_clean_safe": ("roomba_purge_dry_run", "roomba_scan", "roomba_models"),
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
                    f"{desc} Use for Agent Roomba local cache/model inventory. "
                    "When-not: prefer a more specific roomba_* sibling. "
                    "MCP never deletes — observation ≠ PASS."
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
