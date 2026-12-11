"""Markdown / text reports from scan results."""

from __future__ import annotations

from agent_roomba.scan import ScanReport
from agent_roomba.sizes import format_bytes


def to_markdown(report: ScanReport) -> str:
    lines = [
        "# Agent Roomba report",
        "",
        f"- Generated: `{report.generated_at}`",
        f"- Reported total: **{report.human_total}**",
        f"- Reclaimable: **{report.human_reclaimable}**",
        "",
        "| ID | Size | Files | Risk | Purge | Title |",
        "|----|------|-------|------|-------|-------|",
    ]
    for h in report.hits:
        purge = "yes" if h.purge_allowed else "report-only"
        trunc = " *" if h.truncated else ""
        lines.append(
            f"| `{h.id}` | {h.human_size}{trunc} | {h.file_count} | {h.risk} | {purge} | {h.title} |"
        )
    if report.missing_targets:
        lines.extend(
            [
                "",
                "## Not present",
                "",
                ", ".join(f"`{t}`" for t in report.missing_targets),
            ]
        )
    lines.extend(
        [
            "",
            "## Paths",
            "",
        ]
    )
    for h in report.hits:
        lines.append(f"### `{h.id}` ({h.human_size})")
        for p in h.paths:
            lines.append(f"- `{p}`")
        lines.append("")
    lines.append(f"_Total bytes raw: {format_bytes(report.bytes_total)}_")
    return "\n".join(lines)
