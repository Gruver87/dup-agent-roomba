import json

from agent_roomba.cli import main


def test_list_json(capsys):
    assert main(["list", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    ids = {row["id"] for row in data}
    assert "huggingface" in ids
    assert "ollama" in ids
    assert "cargo" in ids


def test_doctor(capsys):
    assert main(["doctor", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["catalog_count"] >= 20
    assert "audit_log" in data


def test_scan_runs(capsys):
    assert main(["scan", "--json", "--only", "pip", "uv", "--parallel", "2"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert "bytes_reclaimable" in data


def test_models_runs(capsys):
    assert main(["models", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert isinstance(data, list)


def test_purge_refuse_docker(capsys):
    assert main(["purge", "docker-wsl"]) == 2
