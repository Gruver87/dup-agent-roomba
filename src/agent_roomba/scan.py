"""Scan catalog targets and build a report (optional parallel)."""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from datetime import datetime, timezone

from agent_roomba.catalog import TARGETS, TargetDef, resolve_existing
from agent_roomba.index_cache import measure_cached
from agent_roomba.sizes import PathSize, format_bytes


@dataclass(frozen=True)
class TargetHit:
    id: str
    title: str
    risk: str
    notes: str
    paths: tuple[str, ...]
    bytes_total: int
    file_count: int
    dir_count: int
    errors: tuple[str, ...]
    purge_allowed: bool
    truncated: bool = False

    @property
    def human_size(self) -> str:
        return format_bytes(self.bytes_total)


@dataclass(frozen=True)
class ScanReport:
    generated_at: str
    hits: tuple[TargetHit, ...]
    bytes_total: int
    bytes_reclaimable: int
    missing_targets: tuple[str, ...]

    @property
    def human_total(self) -> str:
        return format_bytes(self.bytes_total)

    @property
    def human_reclaimable(self) -> str:
        return format_bytes(self.bytes_reclaimable)

    def to_dict(self) -> dict:
        return {
            "generated_at": self.generated_at,
            "bytes_total": self.bytes_total,
            "human_total": self.human_total,
            "bytes_reclaimable": self.bytes_reclaimable,
            "human_reclaimable": self.human_reclaimable,
            "missing_targets": list(self.missing_targets),
            "hits": [
                {
                    **{k: v for k, v in asdict(h).items()},
                    "human_size": h.human_size,
                }
                for h in self.hits
            ],
        }


def _scan_one(
    target: TargetDef,
    *,
    max_files: int | None = None,
) -> TargetHit | None:
    # Adapter-only targets (e.g. docker-builder) have no filesystem roots
    if target.id == "docker-builder":
        from agent_roomba.adapters import get_adapter

        ad = get_adapter("docker-builder")
        if ad is None or not ad.available():
            return None
        inv = ad.inventory()
        return TargetHit(
            id=target.id,
            title=target.title,
            risk=target.risk,
            notes=target.notes,
            paths=("docker builder prune (CLI)",),
            bytes_total=0,
            file_count=0,
            dir_count=0,
            errors=tuple(),
            purge_allowed=target.purge_allowed,
            truncated=False,
        ) if inv else None

    paths = resolve_existing(target)
    if not paths:
        return None
    sizes: list[PathSize] = [
        measure_cached(p, max_files=max_files) for p in paths
    ]
    errors: list[str] = []
    for s in sizes:
        errors.extend(s.errors)
    truncated = any(s.truncated for s in sizes)
    return TargetHit(
        id=target.id,
        title=target.title,
        risk=target.risk,
        notes=target.notes,
        paths=tuple(str(p) for p in paths),
        bytes_total=sum(s.bytes_total for s in sizes),
        file_count=sum(s.file_count for s in sizes),
        dir_count=sum(s.dir_count for s in sizes),
        errors=tuple(errors[:20]),
        purge_allowed=target.purge_allowed,
        truncated=truncated,
    )


def scan_all(
    only: list[str] | None = None,
    *,
    on_progress: Callable[[str], None] | None = None,
    parallel: int = 4,
    max_files: int | None = None,
    min_bytes: int = 0,
    risks: set[str] | None = None,
    reclaimable_only: bool = False,
) -> ScanReport:
    from agent_roomba import progress as prog

    wanted = set(only) if only else None
    targets = [
        t
        for t in TARGETS
        if (wanted is None or t.id in wanted)
        and (risks is None or t.risk in risks)
    ]

    hits: list[TargetHit] = []
    missing: list[str] = []
    done_count = 0
    prog.reset(len(targets))

    def _work(t: TargetDef) -> tuple[TargetDef, TargetHit | None]:
        if on_progress is not None:
            on_progress(f"scanning {t.id}…")
        prog.update(current=t.id, message=f"scanning {t.id}")
        hit = _scan_one(t, max_files=max_files)
        return t, hit

    workers = max(1, min(parallel, len(targets) or 1))
    if workers == 1 or len(targets) <= 1:
        results = [_work(t) for t in targets]
    else:
        results = []
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = {pool.submit(_work, t): t for t in targets}
            for fut in as_completed(futs):
                results.append(fut.result())

    for target, hit in results:
        done_count += 1
        prog.update(done=done_count, current=target.id)
        if hit is None:
            missing.append(target.id)
            continue
        if reclaimable_only and not hit.purge_allowed:
            continue
        if hit.bytes_total < min_bytes:
            continue
        hits.append(hit)
        if on_progress is not None:
            trunc = " [truncated]" if hit.truncated else ""
            on_progress(
                f"  {hit.id}: {hit.human_size} ({hit.file_count} files){trunc}"
            )

    hits.sort(key=lambda h: h.bytes_total, reverse=True)
    total = sum(h.bytes_total for h in hits)
    reclaimable = sum(h.bytes_total for h in hits if h.purge_allowed)
    # Do NOT finish here — callers must publish result then finish (avoids UI race).
    prog.update(done=len(targets), message="scan complete", clear_current=True)
    return ScanReport(
        generated_at=datetime.now(timezone.utc).isoformat(),
        hits=tuple(hits),
        bytes_total=total,
        bytes_reclaimable=reclaimable,
        missing_targets=tuple(sorted(missing)),
    )


_PLAIN = {
    "ollama": "Local AI models (Ollama) — big; re-download if needed",
    "huggingface": "Downloaded HF models/datasets — re-download if needed",
    "playwright": "Browser binaries for tests — reinstall via playwright",
    "agent-logs": "Cursor/Grok agent dumps — old chats/tool files",
    "uv": "Python uv package cache — safe, refills on install",
    "pip": "pip wheel cache — safe, refills on install",
    "cargo": "Rust crate cache — safe, refills on build",
    "npm": "npm cache — safe",
    "claude-cache": "Claude app/CLI caches (not chats/settings)",
    "codex-cache": "Codex cache/tmp/logs",
    "cursor-cache": "Cursor editor Cache/GPUCache/logs",
    "docker-builder": "Docker builder cache via CLI (no volumes)",
    "docker-wsl": "Docker Desktop disk (REPORT ONLY — Roomba will not delete)",
}


def format_table(report: ScanReport) -> str:
    lines = [
        "=" * 64,
        "WHAT HAPPENED: SCAN ONLY — nothing was deleted.",
        f"Found about {report.human_reclaimable} you could free (reclaimable).",
        f"Scan time: {report.generated_at}",
        "=" * 64,
        "",
        "BIGGEST ITEMS (plain language):",
    ]
    if not report.hits:
        lines.append("  (nothing matched your filters)")
    else:
        for i, h in enumerate(report.hits[:8], 1):
            plain = _PLAIN.get(h.id, h.title)
            flag = " [Roomba will NOT delete this]" if not h.purge_allowed else ""
            lines.append(f"  {i}. {h.human_size:>9}  {h.id:<12} — {plain}{flag}")
        if len(report.hits) > 8:
            lines.append(f"  … and {len(report.hits) - 8} more (see table below)")

    lines.extend(
        [
            "",
            "NEXT STEPS:",
            "  1) See models:     agent-roomba models",
            "  2) Preview delete: agent-roomba purge --dry-run uv",
            "  3) Delete to Recycle Bin: agent-roomba purge --yes uv",
            "  4) Remove one Ollama model: "
            "agent-roomba purge --yes ollama --item NAME",
            "",
            f"{'ID':<14} {'SIZE':>10} {'FILES':>8} {'RISK':<8} TITLE",
            "-" * 72,
        ]
    )
    if not report.hits:
        lines.append("(no matching AI/agent caches found)")
    for h in report.hits:
        flag = ""
        if not h.purge_allowed:
            flag += " [report-only]"
        if h.truncated:
            flag += " [truncated]"
        lines.append(
            f"{h.id:<14} {h.human_size:>10} {h.file_count:>8} {h.risk:<8} {h.title}{flag}"
        )
        # Don't dump dozens of paths — show first 2 + count
        shown = h.paths[:2]
        for p in shown:
            lines.append(f"  → {p}")
        if len(h.paths) > 2:
            lines.append(f"  → … +{len(h.paths) - 2} more paths")
        for err in h.errors[:2]:
            lines.append(f"  ! {err}")
    lines.append("")
    lines.append("Tip: doctor = what exists; scan = sizes; purge = delete (needs --yes).")
    return "\n".join(lines)
