<p align="center">
  <a href="https://github.com/Gruver87/dup-agent-roomba">
    <img src="https://raw.githubusercontent.com/Gruver87/Gruver87/main/assets/card-dup-agent-roomba.png" alt="dup-agent-roomba — Universal Local Cleaner for AI Disk Junk" width="880" />
  </a>
</p>

# DUP Agent Roomba

[![CI](https://github.com/Gruver87/dup-agent-roomba/actions/workflows/ci.yml/badge.svg)](https://github.com/Gruver87/dup-agent-roomba/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/dup-agent-roomba.svg)](https://pypi.org/project/dup-agent-roomba/)
[![Glama](https://glama.ai/mcp/servers/Gruver87/dup-agent-roomba/badges/card.svg)](https://glama.ai/mcp/servers/Gruver87/dup-agent-roomba)
[![Serverdex](https://serverdex.io/brand/badge.svg)](https://serverdex.io/server/io-github-gruver87-dup-agent-roomba?utm_source=badge)

**Безопасная очистка диска от кэша локальных AI-моделей и dev-инструментов (Ollama, Hugging Face, pip, uv, npm, Docker). Dry-run по умолчанию; удаление в Корзину / Trash (`send2trash`). Без облака, без API-ключей. Windows · Linux · macOS.**

### Cinema (Presenter)

[![Watch Roomba cinema EN](https://raw.githubusercontent.com/Gruver87/dup-presenter/main/docs/media/dup-agent-roomba-cinema-en-thumb.jpg)](https://github.com/Gruver87/dup-presenter/releases/download/media-dup-agent-roomba-cinema/dup-agent-roomba-cinema-en.mp4)

Flagship trailer (EN/RU, 1080p) — [`dup-presenter`](https://github.com/Gruver87/dup-presenter) · [**`media-dup-agent-roomba-cinema`**](https://github.com/Gruver87/dup-presenter/releases/tag/media-dup-agent-roomba-cinema).  
**Honesty:** cleaning ≠ readiness / ≠ PASS. Dry-run first.

## Что Roomba НИКОГДА не трогает

- `.env`
- `~/.ssh`
- `~/.aws`
- `*.pem`, `*.key`
- Рабочие репозитории, рабочие файлы и конфиги

## Что делает

- **Сканирует** кэши pip/uv/npm, HuggingFace, Ollama, Docker builder.
- **Показывает**, сколько места можно освободить.
- **Dry-run по умолчанию** — сначала preview, потом подтверждение.
- **Удаляет в Корзину / Trash** (не безвозвратно; `send2trash`).

## Установка

### pip (Windows / Linux / macOS)

```bash
pip install dup-agent-roomba
agent-roomba dashboard
# → http://127.0.0.1:8788/
```

| Русский | English |
|---------|---------|
| ![пульт RU](docs/console/console-ru.png) | ![console EN](docs/console/console-en.png) |

### Windows — один клик / exe

1. Дважды кликни `install.bat` → ярлык **Agent Roomba**, или `Start-Agent-Roomba.bat`.
2. Или: `.\scripts\build_exe.ps1` → `dist\AgentRoomba.exe` (SmartScreen: Подробнее → Выполнить в любом случае).

## Быстрый старт

```bash
agent-roomba doctor
agent-roomba scan --reclaimable --min-mb 10
agent-roomba purge --dry-run pip
agent-roomba purge --yes pip
```

## Как отменить удаление

1. Открой **Корзину** Windows.
2. Найди файлы, удалённые Agent Roomba.
3. Восстанови.

Подробнее: [`docs/RESTORE.md`](docs/RESTORE.md). Если был `--force-hard` — через Корзину не восстановить.

## Почему это безопасно (кратко)

Allow-list каталога, Корзина по умолчанию, отказ от credential-путей, CSRF на localhost, audit-лог. Детали — [`docs/SAFETY.md`](docs/SAFETY.md).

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

3 инструмента: `roomba_scan` (read-only), `roomba_purge_dry_run` (preview), `roomba_clean` (Корзина только при `confirm: true`).

## Ключевые CLI-команды

| Команда | Что делает |
|---------|------------|
| `agent-roomba dashboard` | Dashboard |
| `agent-roomba scan` | Скан кэшей |
| `agent-roomba purge --dry-run` | Preview |
| `agent-roomba purge --yes` | В Корзину |
| `agent-roomba history` | История |
| `agent-roomba mcp` | MCP |

Остальное — [`docs/ADVANCED_CLI.md`](docs/ADVANCED_CLI.md).

## Документация

- [`docs/DASHBOARD.md`](docs/DASHBOARD.md)
- [`docs/SAFETY.md`](docs/SAFETY.md)
- [`docs/RESTORE.md`](docs/RESTORE.md)
- [`docs/ADVANCED_CLI.md`](docs/ADVANCED_CLI.md)
- [`docs/MCP.md`](docs/MCP.md)

## Лицензия

MIT — [`LICENSE`](LICENSE).
