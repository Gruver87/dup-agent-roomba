"""Credential + junction skips in clear_tree."""

from __future__ import annotations

from pathlib import Path

from agent_roomba.fsutil import clear_tree_best_effort


def test_skips_env_file_child(tmp_path: Path):
    root = tmp_path / "agent-tools"
    root.mkdir()
    secret = root / ".env"
    secret.write_text("KEY=1", encoding="utf-8")
    (root / "ok.txt").write_text("x", encoding="utf-8")
    notes = clear_tree_best_effort(root, force_hard=True)
    assert any("credential" in n for n in notes)
    assert secret.exists()


def test_root_credential_refused(tmp_path: Path):
    env_dir = tmp_path / ".env"
    env_dir.mkdir()
    notes = clear_tree_best_effort(env_dir, force_hard=True)
    assert notes and "credential" in notes[0]
    assert env_dir.exists()


def test_default_mode_skips_credential_child(tmp_path: Path):
    root = tmp_path / "agent-tools"
    root.mkdir()
    secret = root / ".env"
    secret.write_text("KEY=1", encoding="utf-8")
    (root / "ok.txt").write_text("x", encoding="utf-8")
    notes = clear_tree_best_effort(root, force_hard=False)
    assert any("credential" in n or "refused" in n for n in notes)
    assert secret.exists()
