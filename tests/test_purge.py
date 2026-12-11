from pathlib import Path

import pytest

from agent_roomba.catalog import TargetDef
from agent_roomba.purge import PurgeError, purge_target


def test_purge_unknown():
    with pytest.raises(PurgeError, match="unknown"):
        purge_target("nope", dry_run=True, confirm_yes=False)


def test_purge_docker_blocked():
    with pytest.raises(PurgeError, match="report-only"):
        purge_target("docker-wsl", dry_run=True, confirm_yes=False)


def test_purge_requires_yes(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    cache = tmp_path / "a" / "b" / "cache"
    cache.mkdir(parents=True)
    fake = TargetDef(
        id="pip",
        title="pip",
        risk="low",
        notes="test",
        resolve=lambda: [cache],
    )
    monkeypatch.setattr("agent_roomba.purge.get_target", lambda tid: fake if tid == "pip" else None)
    monkeypatch.setattr(
        "agent_roomba.purge.iter_catalog_roots", lambda t: [cache.resolve()]
    )
    monkeypatch.setattr(
        "agent_roomba.purge.resolve_existing", lambda t: [cache.resolve()]
    )
    with pytest.raises(PurgeError, match="--yes"):
        purge_target("pip", dry_run=False, confirm_yes=False, use_adapter=False)


def test_high_risk_needs_confirm_id(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    cache = tmp_path / "a" / "b" / "models"
    cache.mkdir(parents=True)
    fake = TargetDef(
        id="comfyui",
        title="comfy",
        risk="high",
        notes="test",
        resolve=lambda: [cache],
        purge_allowed=True,
    )
    monkeypatch.setattr(
        "agent_roomba.purge.get_target", lambda tid: fake if tid == "comfyui" else None
    )
    monkeypatch.setattr(
        "agent_roomba.purge.iter_catalog_roots", lambda t: [cache.resolve()]
    )
    monkeypatch.setattr(
        "agent_roomba.purge.resolve_existing", lambda t: [cache.resolve()]
    )
    with pytest.raises(PurgeError, match="confirm-id"):
        purge_target(
            "comfyui",
            dry_run=False,
            confirm_yes=True,
            confirm_id=None,
            use_adapter=False,
        )


def test_purge_dry_run_and_real(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    cache = tmp_path / "a" / "b" / "cache"
    cache.mkdir(parents=True)
    (cache / "wheel.dat").write_bytes(b"x" * 100)

    fake = TargetDef(
        id="pip",
        title="pip",
        risk="low",
        notes="test",
        resolve=lambda: [cache],
    )
    monkeypatch.setattr("agent_roomba.purge.get_target", lambda tid: fake if tid == "pip" else None)
    monkeypatch.setattr(
        "agent_roomba.purge.iter_catalog_roots", lambda t: [cache.resolve()]
    )
    monkeypatch.setattr(
        "agent_roomba.purge.resolve_existing", lambda t: [cache.resolve()]
    )

    dry = purge_target("pip", dry_run=True, confirm_yes=False, use_adapter=False)
    assert dry.dry_run is True
    assert dry.bytes_freed_or_would == 100
    assert cache.exists()

    real = purge_target(
        "pip", dry_run=False, confirm_yes=True, use_adapter=False, force_hard=True
    )
    assert real.dry_run is False
    assert not cache.exists()
    assert real.audit_path is not None
