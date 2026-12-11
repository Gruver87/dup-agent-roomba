"""Env catalog roots must not escape into user profile folders."""

from __future__ import annotations

from pathlib import Path

import pytest

from agent_roomba.catalog import TargetDef, iter_catalog_roots, resolve_existing
from agent_roomba.safety import SafetyError, validate_catalog_root


def test_validate_refuses_documents_as_hf(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    docs = tmp_path / "Documents"
    docs.mkdir()
    monkeypatch.setattr("agent_roomba.safety.Path.home", lambda: tmp_path)
    with pytest.raises(SafetyError, match="user-profile|leaf"):
        # Even if Documents is under tmp home, leaf Documents is wrong for huggingface
        validate_catalog_root(docs, target_id="huggingface")


def test_validate_accepts_huggingface_leaf(tmp_path: Path):
    hub = tmp_path / "cache" / "huggingface"
    hub.mkdir(parents=True)
    got = validate_catalog_root(hub, target_id="huggingface")
    assert got == hub.resolve()


def test_env_hf_home_documents_dropped(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    docs = tmp_path / "Documents"
    docs.mkdir()
    monkeypatch.setenv("HF_HOME", str(docs))
    monkeypatch.delenv("AGENT_ROOMBA_ALLOW_ENV_ROOT", raising=False)

    fake = TargetDef(
        id="huggingface",
        title="hf",
        risk="medium",
        notes="t",
        resolve=lambda: [Path(docs)],
    )
    assert iter_catalog_roots(fake) == []
    assert resolve_existing(fake) == []


def test_env_allow_override_still_blocks_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setenv("AGENT_ROOMBA_ALLOW_ENV_ROOT", "1")
    monkeypatch.setattr("agent_roomba.safety.Path.home", lambda: tmp_path)
    with pytest.raises(SafetyError, match="user-profile"):
        validate_catalog_root(tmp_path, target_id="huggingface")
