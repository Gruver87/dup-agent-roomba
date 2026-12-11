from pathlib import Path

from agent_roomba.ageutil import age_days, newest_mtime, stale_label
from agent_roomba.guards import assert_not_credential, looks_like_credential, running_guard_for


def test_stale_label_buckets():
    assert stale_label(None) == "unknown"
    assert stale_label(2) == "recent"
    assert stale_label(14) == "aging"
    assert stale_label(40) == "stale"


def test_age_days_basic(tmp_path: Path):
    f = tmp_path / "a.txt"
    f.write_text("x", encoding="utf-8")
    mt = newest_mtime(tmp_path)
    assert mt is not None
    days = age_days(mt)
    assert days is not None
    assert days < 1.0


def test_credential_deny():
    assert looks_like_credential(Path("/home/u/.ssh/id_rsa"))
    assert looks_like_credential(Path("C:/Users/x/.env"))
    assert not looks_like_credential(Path("C:/Users/x/.cache/pip"))
    try:
        assert_not_credential(Path("/tmp/.env"))
        raised = False
    except PermissionError:
        raised = True
    assert raised


def test_running_guard_shape():
    g = running_guard_for("pip")
    assert "blocked" in g
    assert g["blocked"] is False
