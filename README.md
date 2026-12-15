# DUP Agent Roomba

[![CI](https://github.com/Gruver87/dup-agent-roomba/actions/workflows/ci.yml/badge.svg)](https://github.com/Gruver87/dup-agent-roomba/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/dup-agent-roomba.svg)](https://pypi.org/project/dup-agent-roomba/)
[![Glama](https://glama.ai/mcp/servers/Gruver87/dup-agent-roomba/badges/card.svg)](https://glama.ai/mcp/servers/Gruver87/dup-agent-roomba)
[![Serverdex](https://serverdex.io/brand/badge.svg)](https://serverdex.io/server/io-github-gruver87-dup-agent-roomba?utm_source=badge)

**Очисти локальный диск от AI-мусора (Ollama, Hugging Face, pip/npm-кэши, Docker build) — сначала dry-run, потом Корзина.**

Roomba — локальный очиститель для разработчиков AI-агентов. Каталог известных целей, без облака и без API-ключей. Windows-first.

## Что чистит

- **Модели и кэши** — Ollama, Hugging Face (включая partial blobs)
- **Пакетные кэши** — pip, uv, npm, cargo и соседние каталожные цели
- **Docker builder** — локальный prune через vendor CLI (WSL/remote — только отчёт)
- **Хвосты агентов** — worktrees, venvs, stale `node_modules` (см. расширенный CLI)

## Установка

```bash
pip install dup-agent-roomba
agent-roomba doctor
```

Windows без pip-ритуала:

- **`install.bat`** → ярлык **Agent Roomba** на рабочем столе → http://127.0.0.1:8788/
- или `.\scripts\build_exe.ps1` → `dist\AgentRoomba.exe`

## Быстрый старт

```bash
agent-roomba doctor
agent-roomba scan --reclaimable --min-mb 10
agent-roomba purge --dry-run pip
agent-roomba dashboard
```

Пульт: RU/EN/ES/PT/DE · тема · часы · Open… · Scratch. Только localhost.  
Скриншоты и UX — [`docs/CONSOLE.md`](docs/CONSOLE.md).

| Русский | English |
|---------|---------|
| ![пульт RU](docs/console/console-ru.png) | ![console EN](docs/console/console-en.png) |

## Безопасность (коротко)

| Правило | Поведение |
|---------|-----------|
| Каталог allow-list | Нет удаления произвольных путей |
| Корзина по умолчанию | Постоянное удаление только с `--force-hard` |
| MCP | Только scan / models / dry-run — **никогда не удаляет** |
| Audit | `~/.agent-roomba/audit.jsonl` |

Подробности и границы — [`docs/LIMITS.md`](docs/LIMITS.md).

## MCP (Cursor / Claude Desktop)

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

4 инструмента: `roomba_scan`, `roomba_models`, `roomba_purge_dry_run`, `roomba_clean_safe` (все dry-run / read-only).

## Ключевые CLI-команды

| Команда | Что делает |
|---------|------------|
| `agent-roomba doctor` | Самопроверка каталога и адаптеров |
| `agent-roomba list` | Список известных target id |
| `agent-roomba scan` | Замер кэшей |
| `agent-roomba models` | Инвентарь Ollama / HF |
| `agent-roomba purge` | Очистка (без `--yes` — только dry-run) |
| `agent-roomba dashboard` | Локальный веб-пульт |
| `agent-roomba mcp` | MCP stdio-сервер |

Остальное (`history`, `worktrees`, `projects`, `venvs`, флаги purge) — [`docs/ADVANCED_CLI.md`](docs/ADVANCED_CLI.md).

## Документация

- [`docs/CONSOLE.md`](docs/CONSOLE.md) — веб-пульт
- [`docs/ADVANCED_CLI.md`](docs/ADVANCED_CLI.md) — расширенный CLI
- [`docs/LIMITS.md`](docs/LIMITS.md) — границы и честность заявлений
- Cinema-ролик (Presenter): [media-dup-agent-roomba-cinema](https://github.com/Gruver87/dup-presenter/releases/tag/media-dup-agent-roomba-cinema)

## Лицензия

MIT — [`LICENSE`](LICENSE).
