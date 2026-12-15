# DUP Agent Roomba

[![CI](https://github.com/Gruver87/dup-agent-roomba/actions/workflows/ci.yml/badge.svg)](https://github.com/Gruver87/dup-agent-roomba/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/dup-agent-roomba.svg)](https://pypi.org/project/dup-agent-roomba/)
[![Glama](https://glama.ai/mcp/servers/Gruver87/dup-agent-roomba/badges/card.svg)](https://glama.ai/mcp/servers/Gruver87/dup-agent-roomba)
[![Serverdex](https://serverdex.io/brand/badge.svg)](https://serverdex.io/server/io-github-gruver87-dup-agent-roomba?utm_source=badge)

**Безопасная очистка диска от кэша локальных AI-моделей и dev-инструментов (Ollama, Hugging Face, pip, uv, npm, Docker). Освобождает 15–40 ГБ в режиме Dry-run по умолчанию с удалением только в Корзину. Без облака, без API-ключей, без аккаунтов. Windows-first.**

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
- **Удаляет в Корзину** (не безвозвратно).

## Установка (Windows)

### Вариант A — один клик (есть Python 3.11+)

1. Дважды кликни `install.bat` в папке проекта.
2. На рабочем столе появится **Agent Roomba**.
3. Кликни ярлык → http://127.0.0.1:8788/

Или: `Start-Agent-Roomba.bat`.

### Вариант B — один `.exe`

```powershell
.\scripts\build_exe.ps1
```

Скопируй `dist\AgentRoomba.exe` куда угодно. Если Windows SmartScreen спросит «неизвестный издатель» — **Подробнее → Выполнить в любом случае** (unsigned build; сверяй SHA-256 релиза при желании).

### Вариант C — pip

```bash
pip install dup-agent-roomba
agent-roomba dashboard
```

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
