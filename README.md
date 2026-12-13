# DUP Agent Roomba

<p align="center">
  <a href="https://github.com/Gruver87/dup-agent-roomba">
    <img src="https://raw.githubusercontent.com/Gruver87/Gruver87/main/assets/card-dup-agent-roomba.png" alt="dup-agent-roomba — Universal Local Cleaner for AI Disk Junk" width="880" />
  </a>
</p>

**Universal local cleaner for AI/agent disk junk.**  
Discover → explain risk → dry-run → Recycle Bin (or vendor CLI).  
No accounts. No API keys. No cloud. Windows-first.

[DUP Labs](https://github.com/Gruver87) · MIT · v0.5.11  
[![CI](https://github.com/Gruver87/dup-agent-roomba/actions/workflows/ci.yml/badge.svg)](https://github.com/Gruver87/dup-agent-roomba/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/dup-agent-roomba.svg)](https://pypi.org/project/dup-agent-roomba/)
[![DUP Agent Roomba MCP – card on Glama](https://glama.ai/mcp/servers/Gruver87/dup-agent-roomba/badges/card.svg)](https://glama.ai/mcp/servers/Gruver87/dup-agent-roomba)
[![DUP Agent Roomba MCP – quality score on Glama](https://glama.ai/mcp/servers/Gruver87/dup-agent-roomba/badges/score.svg)](https://glama.ai/mcp/servers/Gruver87/dup-agent-roomba)
[![DUP Agent Roomba MCP on mcprush](https://mcprush.com/badge/dup-agent-roomba-mcp/score.svg)](https://mcprush.com/to/dup-agent-roomba-mcp?ref=badge)
[![DUP Agent Roomba — listed on Serverdex](https://serverdex.io/brand/badge.svg)](https://serverdex.io/server/io-github-gruver87-dup-agent-roomba?utm_source=badge)


Repo: https://github.com/Gruver87/dup-agent-roomba

### Cinema (Presenter)

[![Watch Roomba cinema EN](https://raw.githubusercontent.com/Gruver87/dup-presenter/main/docs/media/dup-agent-roomba-cinema-en-thumb.jpg)](https://github.com/Gruver87/dup-presenter/releases/download/media-dup-agent-roomba-cinema/dup-agent-roomba-cinema-en.mp4)

Flagship trailer (EN/RU, 1080p, Media QA `hard_fails=0`) rendered by [`dup-presenter`](https://github.com/Gruver87/dup-presenter):  
[**`media-dup-agent-roomba-cinema`**](https://github.com/Gruver87/dup-presenter/releases/tag/media-dup-agent-roomba-cinema).  
**Honesty:** cleaning ≠ readiness grade / ≠ PASS. Dry-run first.

Sibling flight recorder for MCP agent runs: [`dup-blackbox`](https://github.com/Gruver87/dup-blackbox) — separate product, no MCP merge.

## Простая установка (Windows)

### Вариант A — один клик (есть Python 3.11+)

1. Дважды кликни **`install.bat`** в папке проекта  
2. На рабочем столе появится **Agent Roomba**  
3. Кликни ярлык → откроется http://127.0.0.1:8788/

Или после установки:

```bat
Start-Agent-Roomba.bat
```

### Вариант B — один `.exe` (Python на ПК не нужен)

На машине разработчика:

```powershell
.\scripts\build_exe.ps1
```

Потом скопируй `dist\AgentRoomba.exe` куда угодно и запускай двойным кликом.

### Вариант C — pip

```bash
pip install dup-agent-roomba
agent-roomba dashboard
# alias: agent-roomba-ui
# contributors: pip install -e ".[dev]"
```

## Simple install (EN)

- **A:** double-click `install.bat` → Desktop shortcut **Agent Roomba**  
- **B:** `.\scripts\build_exe.ps1` → run `dist\AgentRoomba.exe` anywhere  
- **C:** `pip install -e .` then `agent-roomba dashboard`

UI: RU/EN/ES/PT/DE · theme · clocks · Open… · Scratch. Localhost only. `ready=false`.  
[`docs/CONSOLE.md`](docs/CONSOLE.md)

| Русский | English |
|---------|---------|
| ![пульт RU](docs/console/console-ru.png) | ![console EN](docs/console/console-en.png) |

## Commands

```bash
agent-roomba doctor
agent-roomba list
agent-roomba scan --reclaimable --min-mb 10
agent-roomba models
agent-roomba purge --dry-run pip
agent-roomba purge --yes pip
agent-roomba history --days 30
agent-roomba mcp
```

## Safety

| Rule | Behavior |
|------|----------|
| Catalog allow-list | No free-form path deletes |
| Recycle Bin default | `--force-hard` for permanent |
| Vendor adapters | `ollama rm`, `hf cache`, `pip/uv/npm`, `docker builder prune` |
| Running-app guard | Refuse / confirm while app may be open |
| Credential deny | Refuse credential-like roots and skip credential-named children |
| Catalog leaves | Env roots (`HF_HOME`, …) must look like caches; profile folders refused |
| Dashboard CSRF | Localhost only; Host allow-list; Origin/Referer exact match; `X-Roomba-Token` |
| Report-only | `docker-wsl` never deleted; remote `DOCKER_HOST` refused |
| Audit | `~/.agent-roomba/audit.jsonl` |

## MCP

```json
{
  "mcpServers": {
    "agent-roomba": {
      "command": "agent-roomba",
      "args": ["mcp"]
    }
  }
}
```

Tools: `roomba_scan`, `roomba_models`, `roomba_purge_dry_run`, `roomba_clean_safe` (dry-run only).

## License

MIT — see `LICENSE`.
