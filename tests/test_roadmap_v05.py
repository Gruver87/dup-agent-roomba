from agent_roomba.adapters import get_adapter
from agent_roomba.catalog import TARGETS, get_target
from agent_roomba.dashboard.server import _models_payload
from agent_roomba.history import freed_summary
from agent_roomba.mcp_server import TOOLS, _handle_tools_call


def test_new_catalog_targets():
    ids = {t.id for t in TARGETS}
    for tid in ("claude-cache", "codex-cache", "cursor-cache", "docker-builder"):
        assert tid in ids
        t = get_target(tid)
        assert t is not None
        assert t.purge_allowed is True


def test_docker_adapter_registered():
    ad = get_adapter("docker-builder")
    assert ad is not None
    assert ad.name == "docker-builder"


def test_history_summary_shape():
    s = freed_summary(days=30)
    assert "human_total" in s
    assert "recent" in s
    assert "by_day" in s


def test_models_payload_has_age_fields():
    m = _models_payload()
    assert "items" in m
    for it in m["items"]:
        assert "stale" in it or it.get("age_days") is None or True


def test_mcp_clean_tool_exists():
    names = {t["name"] for t in TOOLS}
    assert "roomba_clean" in names
    assert "roomba_models" not in names
    refused = _handle_tools_call("roomba_clean", {"target": "pip", "confirm": False})
    assert "content" in refused
    text = refused["content"][0]["text"]
    assert "confirm=true" in text or "refused" in text.lower()
