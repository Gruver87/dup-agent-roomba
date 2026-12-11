"""Find virtualenvs and rough package duplication (torch etc.)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from agent_roomba.sizes import format_bytes, measure_path

WATCH = ("torch", "torchvision", "torchaudio", "transformers", "tensorflow", "numpy")


@dataclass(frozen=True)
class VenvHit:
    path: str
    bytes_total: int
    packages: tuple[str, ...]

    @property
    def human(self) -> str:
        return format_bytes(self.bytes_total)


def _is_venv(path: Path) -> bool:
    return (path / "pyvenv.cfg").exists() or (
        (path / "Scripts" / "python.exe").exists() or (path / "bin" / "python").exists()
    )


def _site_packages(venv: Path) -> Path | None:
    for cand in (
        venv / "Lib" / "site-packages",
        venv / "lib",
    ):
        if cand.is_dir():
            if cand.name == "site-packages":
                return cand
            # lib/python3.x/site-packages
            for child in cand.glob("python*/site-packages"):
                if child.is_dir():
                    return child
    return None


def _packages_present(site: Path) -> list[str]:
    found = []
    for name in WATCH:
        if (site / name).exists() or (site / f"{name}.dist-info").exists():
            found.append(name)
            continue
        # dist-info folders
        if any(site.glob(f"{name}-*.dist-info")):
            found.append(name)
    return found


def scan_venvs(roots: list[Path], *, max_depth: int = 5) -> dict:
    hits: list[VenvHit] = []
    for root in roots:
        if not root.is_dir():
            continue
        root = root.resolve()
        for dirpath, dirnames, _ in os.walk(root):
            rel = Path(dirpath).relative_to(root)
            if len(rel.parts) > max_depth:
                dirnames.clear()
                continue
            base = Path(dirpath).name
            if base in {".git", "node_modules", ".tox"}:
                dirnames.clear()
                continue
            p = Path(dirpath)
            if not _is_venv(p):
                continue
            site = _site_packages(p)
            pkgs = tuple(_packages_present(site)) if site else ()
            m = measure_path(p, max_files=20000)
            hits.append(VenvHit(path=str(p), bytes_total=m.bytes_total, packages=pkgs))
            dirnames.clear()

    # duplication map
    dup: dict[str, list[str]] = {w: [] for w in WATCH}
    for h in hits:
        for pkg in h.packages:
            dup[pkg].append(h.path)
    duplicates = {
        k: v for k, v in dup.items() if len(v) > 1
    }
    return {
        "venvs": [
            {
                "path": h.path,
                "bytes": h.bytes_total,
                "human": h.human,
                "packages": list(h.packages),
            }
            for h in sorted(hits, key=lambda x: x.bytes_total, reverse=True)
        ],
        "duplicates": duplicates,
        "note_ru": (
            f"Найдено venv: {len(hits)}. "
            + (
                "Дубли пакетов: " + ", ".join(f"{k}×{len(v)}" for k, v in duplicates.items())
                if duplicates
                else "Явных дублей watch-пакетов нет."
            )
        ),
    }
