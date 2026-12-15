from agent_roomba.recycle import RecycleError, empty_recycle_bin, recycle_status


def test_recycle_status_runs():
    st = recycle_status()
    assert st.platform
    assert st.supported is True
    assert st.note_ru


def test_empty_requires_confirm():
    try:
        empty_recycle_bin(dry_run=False, confirm_yes=False)
        assert False, "expected error"
    except RecycleError as exc:
        assert "confirm" in str(exc)


def test_empty_dry_run():
    out = empty_recycle_bin(dry_run=True, confirm_yes=False)
    assert out["ok"] is True
    assert out["dry_run"] is True
    assert "note_ru" in out
