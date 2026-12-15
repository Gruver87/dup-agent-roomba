from agent_roomba.dashboard.server import _doctor_payload, _models_payload, _purge_payload, _scan_payload


def test_doctor_payload():
    d = _doctor_payload()
    assert d["catalog_count"] >= 20
    assert "version" in d


def test_scan_payload_smoke():
    s = _scan_payload(min_mb=0)
    assert "human_reclaimable" in s
    assert "hits" in s
    assert "note_ru" in s
    assert "legend_ru" in s
    if s["hits"]:
        assert "calm_ru" in s["hits"][0]
        assert "action_label" in s["hits"][0]



def test_models_payload_smoke():
    m = _models_payload()
    assert "items" in m


def test_purge_requires_confirm():
    body, code = _purge_payload({"target": "pip", "dry_run": False, "confirm_yes": False})
    assert code == 400
    assert body["ok"] is False


def test_purge_dry_run_ok():
    body, code = _purge_payload({"target": "pip", "dry_run": True})
    assert code == 200
    assert body["ok"] is True
    assert body["dry_run"] is True


def test_purge_dry_run_ok_when_nothing_on_disk(monkeypatch):
    """Fresh macOS CI often has no pip cache roots — dry-run must stay 200."""
    import agent_roomba.purge as purge_mod

    monkeypatch.setattr(purge_mod, "resolve_existing", lambda _t: [])
    body, code = _purge_payload({"target": "pip", "dry_run": True})
    assert code == 200
    assert body["ok"] is True
    assert body["dry_run"] is True
    assert "nothing on disk" in " ".join(body.get("removed") or []).lower()
