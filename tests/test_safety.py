from pathlib import Path

import pytest

from agent_roomba.safety import SafetyError, assert_purgeable, drop_nested


def test_drop_nested(tmp_path: Path):
    parent = tmp_path / "hf"
    child = parent / "hub"
    parent.mkdir()
    child.mkdir()
    kept = drop_nested([parent, child])
    assert kept == [parent.resolve()]


def test_assert_purgeable_ok(tmp_path: Path):
    # Need depth >= 3 parts — tmp_path usually deep enough
    target = tmp_path / "cache" / "pip"
    target.mkdir(parents=True)
    got = assert_purgeable(target, allowed_roots={target})
    assert got == target.resolve()


def test_assert_purgeable_escape(tmp_path: Path):
    a = tmp_path / "a"
    b = tmp_path / "b"
    a.mkdir()
    b.mkdir()
    with pytest.raises(SafetyError, match="allow-list"):
        assert_purgeable(b, allowed_roots={a})
