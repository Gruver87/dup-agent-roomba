from pathlib import Path

from agent_roomba.fsutil import remove_path


def test_force_hard_file(tmp_path: Path):
    f = tmp_path / "x.bin"
    f.write_bytes(b"abc")
    assert remove_path(f, force_hard=True) == "hard"
    assert not f.exists()


def test_force_hard_dir(tmp_path: Path):
    d = tmp_path / "d"
    d.mkdir()
    (d / "a").write_text("1", encoding="utf-8")
    assert remove_path(d, force_hard=True) == "hard"
    assert not d.exists()
