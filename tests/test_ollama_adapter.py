from agent_roomba.adapters.ollama import OllamaAdapter


def test_partial_only_does_not_rm_all_models(monkeypatch, tmp_path):
    blobs = tmp_path / "blobs"
    blobs.mkdir()
    partial = blobs / "sha256-abc-partial"
    partial.write_bytes(b"x" * 50)

    monkeypatch.setattr(
        "agent_roomba.adapters.ollama._models_root", lambda: tmp_path
    )
    monkeypatch.setattr(
        "agent_roomba.adapters.ollama.shutil.which", lambda _n: None
    )

    ad = OllamaAdapter()
    result = ad.clean(dry_run=True, item_ids=["__partial_blobs__"])
    assert result.ok
    assert any("partial" in d.lower() for d in result.details)
    assert not any("ollama rm" in d for d in result.details)
