from pathlib import Path

from agent_roomba.sizes import format_bytes, measure_path


def test_format_bytes():
    assert format_bytes(0) == "0 B"
    assert format_bytes(512) == "512 B"
    assert "KB" in format_bytes(2048)


def test_measure_path_file(tmp_path: Path):
    f = tmp_path / "a.bin"
    f.write_bytes(b"hello-world")
    m = measure_path(f)
    assert m.bytes_total == 11
    assert m.file_count == 1


def test_measure_path_dir(tmp_path: Path):
    (tmp_path / "x").write_bytes(b"12345")
    sub = tmp_path / "d"
    sub.mkdir()
    (sub / "y").write_bytes(b"abcd")
    m = measure_path(tmp_path)
    assert m.bytes_total == 9
    assert m.file_count == 2
    assert m.dir_count >= 1


def test_measure_truncates(tmp_path: Path):
    for i in range(10):
        (tmp_path / f"f{i}").write_bytes(b"x")
    m = measure_path(tmp_path, max_files=3)
    assert m.truncated is True
    assert m.file_count == 3
