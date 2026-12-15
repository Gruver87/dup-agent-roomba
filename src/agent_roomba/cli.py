"""CLI: list / doctor / scan / models / purge / worktrees / projects / report / mcp."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from agent_roomba import __version__
from agent_roomba.adapters import get_adapter
from agent_roomba.audit import audit_log_path
from agent_roomba.catalog import TARGETS, get_target, resolve_existing
from agent_roomba.projects import scan_project_junk
from agent_roomba.purge import PurgeError, format_purge, purge_target
from agent_roomba.report import to_markdown
from agent_roomba.scan import format_table, scan_all
from agent_roomba.sizes import format_bytes
from agent_roomba.worktrees import remove_worktree, scan_worktrees


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="agent-roomba",
        description=(
            "DUP Agent Roomba — universal local cleaner for AI/agent disk junk. "
            "No API keys. Recycle Bin by default; vendor CLIs when available."
        ),
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    list_p = sub.add_parser("list", help="List known target ids")
    list_p.add_argument("--json", action="store_true")

    doc = sub.add_parser("doctor", help="Self-check catalog + adapters + audit path")
    doc.add_argument("--json", action="store_true")

    scan_p = sub.add_parser("scan", help="Measure known caches")
    scan_p.add_argument("--only", nargs="+", metavar="ID")
    scan_p.add_argument("--risk", nargs="+", choices=("low", "medium", "high"))
    scan_p.add_argument("--min-mb", type=float, default=0.0)
    scan_p.add_argument("--reclaimable", action="store_true")
    scan_p.add_argument("--parallel", type=int, default=4)
    scan_p.add_argument("--max-files", type=int, default=None)
    scan_p.add_argument("-o", "--output", type=Path)
    scan_p.add_argument("--md", type=Path, help="Write Markdown report")
    scan_p.add_argument("--json", action="store_true")

    models_p = sub.add_parser("models", help="Per-model inventory (ollama / huggingface)")
    models_p.add_argument(
        "source",
        nargs="?",
        default="all",
        choices=("all", "ollama", "huggingface"),
    )
    models_p.add_argument("--json", action="store_true")

    purge_p = sub.add_parser("purge", help="Clean a target (dry-run unless --yes)")
    purge_p.add_argument("targets", nargs="+", metavar="ID")
    purge_p.add_argument("--dry-run", action="store_true")
    purge_p.add_argument("--yes", action="store_true")
    purge_p.add_argument("--confirm-id", metavar="ID")
    purge_p.add_argument(
        "--item",
        action="append",
        dest="items",
        default=[],
        help="Adapter item id (repeatable), e.g. model name or __partial_blobs__",
    )
    purge_p.add_argument(
        "--force-hard",
        action="store_true",
        help="Permanent delete instead of Recycle Bin",
    )
    purge_p.add_argument(
        "--no-adapter",
        action="store_true",
        help="Skip vendor CLI; use catalog path recycle only",
    )
    purge_p.add_argument(
        "--ignore-running",
        action="store_true",
        help="Allow purge even if related app may be running",
    )
    purge_p.add_argument("--json", action="store_true")

    wt = sub.add_parser("worktrees", help="List / remove agent git worktrees")
    wt.add_argument("--root", action="append", type=Path, default=[], help="Git repo root")
    wt.add_argument("--remove", metavar="PATH", help="git worktree remove PATH")
    wt.add_argument("--yes", action="store_true")
    wt.add_argument("--force", action="store_true")
    wt.add_argument("--json", action="store_true")

    proj = sub.add_parser("projects", help="Find stale node_modules/.venv/target under roots")
    proj.add_argument("roots", nargs="+", type=Path)
    proj.add_argument("--older-than-days", type=float, default=30.0)
    proj.add_argument("--json", action="store_true")

    hist = sub.add_parser("history", help="Freed-space summary from local audit log")
    hist.add_argument("--days", type=int, default=30)
    hist.add_argument("--json", action="store_true")

    venv_p = sub.add_parser("venvs", help="Find venvs + watch-package duplication")
    venv_p.add_argument("roots", nargs="+", type=Path)
    venv_p.add_argument("--json", action="store_true")

    for name, help_text in (
        ("dashboard", "Open local web console (found / safe / delete with confirm)"),
        ("console", "Alias for dashboard"),
    ):
        dash = sub.add_parser(name, help=help_text)
        dash.add_argument("--port", type=int, default=8788)
        dash.add_argument("--host", default="127.0.0.1")
        dash.add_argument(
            "--no-open",
            action="store_true",
            help="Do not open a browser tab",
        )

    mcp_p = sub.add_parser(
        "mcp",
        help="Run MCP stdio server (scan / purge dry-run / clean-with-confirm)",
    )
    mcp_p.add_argument(
        "--selftest",
        action="store_true",
        help="Print tools/list surface check and exit (no stdio server)",
    )
    return p


def _doctor(*, as_json: bool) -> int:
    rows = []
    for t in TARGETS:
        paths = resolve_existing(t)
        adapter = get_adapter(t.id)
        rows.append(
            {
                "id": t.id,
                "risk": t.risk,
                "purge_allowed": t.purge_allowed,
                "present": bool(paths),
                "paths": [str(p) for p in paths],
                "adapter": adapter.name if adapter and adapter.available() else None,
            }
        )
    payload = {
        "version": __version__,
        "audit_log": str(audit_log_path()),
        "targets": rows,
        "present_count": sum(1 for r in rows if r["present"]),
        "catalog_count": len(rows),
    }
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        print("=" * 64)
        print(f"Agent Roomba {__version__} — DOCTOR (read-only checklist)")
        print("WHAT HAPPENED: checked which known junk folders exist.")
        print("Nothing was deleted.")
        print("=" * 64)
        print(f"Found on disk: {payload['present_count']} of {payload['catalog_count']} catalog targets")
        print(f"Audit log file: {payload['audit_log']}")
        print("")
        print("PRESENT (these take space):")
        for r in rows:
            if not r["present"]:
                continue
            how = "can clean" if r["purge_allowed"] else "report only"
            print(f"  • {r['id']:<14} ({how})")
            if r["paths"]:
                print(f"      {r['paths'][0]}")
        print("")
        print("Next:  agent-roomba scan")
    return 0


def _models(source: str, *, as_json: bool) -> int:
    sources = ("ollama", "huggingface") if source == "all" else (source,)
    all_items = []
    for name in sources:
        adapter = get_adapter(name)
        if adapter is None or not adapter.available():
            continue
        for item in adapter.inventory():
            item = {**item, "adapter": name}
            all_items.append(item)
    # Drop HF CLI header/noise rows
    clean = []
    for item in all_items:
        iid = str(item.get("id") or "")
        if iid.lower() in {"id", "repo"}:
            continue
        if iid.lower().startswith("found "):
            continue
        if item.get("kind") == "ollama-manifest":
            continue
        clean.append(item)
    if as_json:
        print(json.dumps(clean, indent=2))
        return 0
    print("=" * 64)
    print("MODELS — inventory only, nothing deleted")
    print("=" * 64)
    if not clean:
        print("No models found (install Ollama or download HF models first).")
        return 0
    print(f"{'SOURCE':<12} {'NAME':<32} {'SIZE':>10} {'AGE':>10}")
    print("-" * 72)
    for item in clean:
        size = item.get("size_label")
        if not size:
            size = format_bytes(int(item.get("bytes") or 0))
        # ollama list size token is often like "9.0" without unit — label GB if model
        if item.get("kind") == "ollama-model" and str(size).replace(".", "", 1).isdigit():
            size = f"{size} GB"
        age = item.get("age_days")
        age_s = f"{age:.0f}d/{item.get('stale')}" if age is not None else (item.get("modified_label") or "?")
        print(
            f"{item.get('adapter', '?'):<12} {str(item.get('id', '?')):<32} {size:>10} {str(age_s)[:10]:>10}"
        )
    print("")
    print("Delete one Ollama model to Recycle/vendor:")
    print("  agent-roomba purge --yes ollama --item qwen2.5:7b")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.cmd == "list":
        rows = [
            {
                "id": t.id,
                "title": t.title,
                "risk": t.risk,
                "purge_allowed": t.purge_allowed,
                "notes": t.notes,
            }
            for t in TARGETS
        ]
        if args.json:
            print(json.dumps(rows, indent=2))
        else:
            for t in TARGETS:
                flag = "" if t.purge_allowed else " [report-only]"
                print(f"{t.id:<14} [{t.risk:<6}] {t.title}{flag}")
                print(f"               {t.notes}")
        return 0

    if args.cmd == "doctor":
        return _doctor(as_json=args.json)

    if args.cmd == "models":
        return _models(args.source, as_json=args.json)

    if args.cmd == "scan":
        progress = None if args.json else (lambda msg: print(msg, file=sys.stderr))
        min_bytes = int(args.min_mb * 1024 * 1024)
        risks = set(args.risk) if args.risk else None
        report = scan_all(
            only=args.only,
            on_progress=progress,
            parallel=max(1, args.parallel),
            max_files=args.max_files,
            min_bytes=min_bytes,
            risks=risks,
            reclaimable_only=bool(args.reclaimable),
        )
        if args.output:
            args.output.write_text(
                json.dumps(report.to_dict(), indent=2), encoding="utf-8"
            )
            if not args.json:
                print(f"Wrote {args.output}", file=sys.stderr)
        if args.md:
            args.md.write_text(to_markdown(report), encoding="utf-8")
            if not args.json:
                print(f"Wrote {args.md}", file=sys.stderr)
        if args.json:
            print(json.dumps(report.to_dict(), indent=2))
        else:
            print(format_table(report))
        return 0

    if args.cmd == "purge":
        dry_run = bool(args.dry_run) or not bool(args.yes)
        if args.yes and not args.dry_run:
            dry_run = False
        items = list(args.items) if args.items else None
        results = []
        exit_code = 0
        for tid in args.targets:
            confirm = args.confirm_id
            try:
                t = get_target(tid)
                if (
                    not dry_run
                    and t is not None
                    and t.risk == "high"
                    and len(args.targets) > 1
                    and confirm != tid
                ):
                    raise PurgeError(
                        f"high-risk {tid!r}: purge one at a time with --confirm-id {tid}"
                    )
                result = purge_target(
                    tid,
                    dry_run=dry_run,
                    confirm_yes=bool(args.yes),
                    confirm_id=confirm,
                    force_hard=bool(args.force_hard),
                    item_ids=items,
                    use_adapter=not bool(args.no_adapter),
                    ignore_running_guard=bool(args.ignore_running),
                )
                results.append(
                    {
                        "ok": True,
                        "target_id": result.target_id,
                        "dry_run": result.dry_run,
                        "bytes": result.bytes_freed_or_would,
                        "human": result.human,
                        "removed": list(result.removed),
                        "errors": list(result.errors),
                        "audit_path": result.audit_path,
                        "used_vendor_cli": result.used_vendor_cli,
                        "remove_mode": result.remove_mode,
                    }
                )
                if not args.json:
                    print(format_purge(result))
            except PurgeError as exc:
                exit_code = 2
                results.append({"ok": False, "target_id": tid, "error": str(exc)})
                if not args.json:
                    print(f"REFUSE {tid}: {exc}", file=sys.stderr)
        if args.json:
            print(json.dumps(results, indent=2))
        return exit_code

    if args.cmd == "worktrees":
        if args.remove:
            if not args.yes and not args.remove:
                pass
            dry = not bool(args.yes)
            msg = remove_worktree(args.remove, dry_run=dry, force=bool(args.force))
            print(msg)
            return 0 if not msg.startswith("FAIL") else 2
        hits = scan_worktrees(roots=list(args.root) or None)
        if args.json:
            print(
                json.dumps(
                    [
                        {
                            "path": h.path,
                            "branch": h.branch,
                            "kind": h.kind,
                            "bytes": h.bytes_total,
                            "human": h.human,
                        }
                        for h in hits
                    ],
                    indent=2,
                )
            )
        else:
            if not hits:
                print("No agent worktrees found (try --root PATH_TO_REPO)")
            for h in hits:
                print(f"{h.human:>10}  [{h.kind}]  {h.path}  {h.branch}")
        return 0

    if args.cmd == "projects":
        hits = scan_project_junk(
            list(args.roots), older_than_days=float(args.older_than_days)
        )
        if args.json:
            print(
                json.dumps(
                    [
                        {
                            "path": h.path,
                            "kind": h.kind,
                            "bytes": h.bytes_total,
                            "human": h.human,
                            "age_days": round(h.age_days, 1),
                        }
                        for h in hits
                    ],
                    indent=2,
                )
            )
        else:
            total = sum(h.bytes_total for h in hits)
            print(f"Stale project junk (>={args.older_than_days:.0f}d): {format_bytes(total)}")
            for h in hits[:50]:
                print(f"{h.human:>10}  {h.age_days:5.0f}d  [{h.kind}]  {h.path}")
            if len(hits) > 50:
                print(f"... and {len(hits) - 50} more")
        return 0

    if args.cmd == "history":
        from agent_roomba.history import freed_summary

        payload = freed_summary(days=int(args.days))
        if args.json:
            print(json.dumps(payload, indent=2))
        else:
            print(payload["note_ru"])
            for row in payload.get("recent") or []:
                print(
                    f"  {row.get('ts', '?')[:19]}  {row.get('human', '—'):>10}  "
                    f"{row.get('event')}  {row.get('target_id') or ''}"
                )
        return 0

    if args.cmd == "venvs":
        from agent_roomba.venvs import scan_venvs

        payload = scan_venvs(list(args.roots))
        if args.json:
            print(json.dumps(payload, indent=2))
        else:
            print(payload["note_ru"])
            for v in (payload.get("venvs") or [])[:40]:
                pkgs = ",".join(v.get("packages") or []) or "-"
                print(f"  {v['human']:>10}  [{pkgs}]  {v['path']}")
        return 0

    if args.cmd in ("dashboard", "console"):
        from agent_roomba.dashboard import run_dashboard

        if args.host not in ("127.0.0.1", "localhost", "::1"):
            print("REFUSE: dashboard binds localhost only", file=sys.stderr)
            return 2
        return run_dashboard(
            host=args.host,
            port=int(args.port),
            open_browser=not bool(args.no_open),
        )

    if args.cmd == "mcp":
        from agent_roomba.mcp_server import run_stdio, selftest

        if bool(getattr(args, "selftest", False)):
            return selftest()
        return run_stdio()

    parser.error(f"unknown command: {args.cmd}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
