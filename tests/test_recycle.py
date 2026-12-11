import sys

from agent_roomba.recycle import RecycleError, empty_recycle_bin, recycle_status


def test_recycle_status_runs():
    st = recycle_status()
    assert st.platform
    assert st.note_ru


def test_empty_requires_confirm():
    if sys.platform != "win32":
        try:
            empty_recycle_bin(dry_run=False, confirm_yes=False)
            assert False, "expected error"
        except RecycleError:
            return
    try:
        empty_recycle_bin(dry_run=False, confirm_yes=False)
        assert False, "expected error"
    except RecycleError as exc:
        assert "confirm" in str(exc)


def test_empty_dry_run():
    if sys.platform != "win32":
        try:
            empty_recycle_bin(dry_run=True, confirm_yes=False)
        except RecycleError:
            return
        return
    out = empty_recycle_bin(dry_run=True, confirm_yes=False)
    assert out["ok"] is True
    assert out["dry_run"] is True
