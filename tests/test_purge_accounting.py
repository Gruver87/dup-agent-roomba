"""Honest before/after byte accounting + partial flag."""

from __future__ import annotations

from pathlib import Path

import pytest

from agent_roomba.adapters.base import AdapterResult
from agent_roomba.catalog import TargetDef
from agent_roomba.purge import purge_target


class _FakeAdapter:
    name = "pip"

    def available(self) -> bool:
        return True

    def inventory(self) -> list:
        return []

    def clean(
        self,
        *,
        dry_run: bool,
        item_ids=None,
        force_hard: bool = False,
        validated_roots=None,
    ) -> AdapterResult:
        _ = validated_roots
        return AdapterResult(
            ok=True,
            dry_run=dry_run,
            message="fake",
            freed_hint_bytes=999_999_999,  # dishonest huge hint
            details=("ollama rm one-model: ok",),
            used_vendor_cli=True,
        )


def test_adapter_uses_measured_delta_not_hint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    cache = tmp_path / "a" / "b" / "cache"
    cache.mkdir(parents=True)
    (cache / "x.bin").write_bytes(b"12345")

    fake = TargetDef(
        id="pip",
        title="pip",
        risk="low",
        notes="t",
        resolve=lambda: [cache],
    )
    monkeypatch.setattr(
        "agent_roomba.purge.get_target", lambda tid: fake if tid == "pip" else None
    )
    monkeypatch.setattr("agent_roomba.purge.get_adapter", lambda tid: _FakeAdapter())
    monkeypatch.setattr(
        "agent_roomba.catalog.iter_catalog_roots", lambda t: [cache.resolve()]
    )
    monkeypatch.setattr(
        "agent_roomba.catalog.resolve_existing", lambda t: [cache.resolve()]
    )
    # Adapter "clean" does not delete; measured delta ~0
    result = purge_target("pip", dry_run=False, confirm_yes=True, use_adapter=True)
    assert result.bytes_freed_or_would < 999_999_999
    assert result.bytes_before == 5
    assert result.bytes_after == 5
    assert result.bytes_freed_or_would == 0


def test_path_purge_partial_on_skip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    cache = tmp_path / "a" / "b" / "cache"
    cache.mkdir(parents=True)
    (cache / ".env").write_text("x=1", encoding="utf-8")
    (cache / "ok.bin").write_bytes(b"hello")

    fake = TargetDef(
        id="pip",
        title="pip",
        risk="low",
        notes="t",
        resolve=lambda: [cache],
    )
    monkeypatch.setattr(
        "agent_roomba.purge.get_target", lambda tid: fake if tid == "pip" else None
    )
    monkeypatch.setattr(
        "agent_roomba.catalog.iter_catalog_roots", lambda t: [cache.resolve()]
    )
    monkeypatch.setattr(
        "agent_roomba.catalog.resolve_existing", lambda t: [cache.resolve()]
    )
    result = purge_target(
        "pip", dry_run=False, confirm_yes=True, use_adapter=False, force_hard=True
    )
    assert result.partial is True
    assert any("credential" in e for e in result.errors)
    assert (cache / ".env").exists()
