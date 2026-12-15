# DUP Agent Roomba

[![CI](https://github.com/Gruver87/dup-agent-roomba/actions/workflows/ci.yml/badge.svg)](https://github.com/Gruver87/dup-agent-roomba/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/dup-agent-roomba.svg)](https://pypi.org/project/dup-agent-roomba/)
[![Glama](https://glama.ai/mcp/servers/Gruver87/dup-agent-roomba/badges/card.svg)](https://glama.ai/mcp/servers/Gruver87/dup-agent-roomba)
[![Serverdex](https://serverdex.io/brand/badge.svg)](https://serverdex.io/server/io-github-gruver87-dup-agent-roomba?utm_source=badge)

**Освободи место на диске от мусора AI/агентов: pip/uv/npm, HuggingFace, Ollama, Docker. Сначала покажет, что удалит, потом спросит. Без облака, без API-ключей, без аккаунтов. Windows-first.**

## Что делает

- **Сканирует** кэши pip/uv/npm, HuggingFace, Ollama, Docker builder.
- **Показывает**, сколько места можно освободить (типовой разработчик с Ollama + HuggingFace + Docker: ~15–40 ГБ).
- **Dry-run по умолчанию**: сначала покажет, что удалит, потом спросит.
- **Удаляет в корзину** (не безвозвратно). Восстановление из корзины — стандартное.
- **Не трогает**: `.env`, `~/.ssh`, `~/.aws`, `*.pem`, `*.key`, рабочие файлы, конфиги.

## Установка (Windows)

### Вариант A — один клик (есть Python 3.11+)

1. Дважды кликни `install.bat` в папке проекта.
2. На рабочем столе появится **Agent Roomba**.
3. Кликни ярлык → откроется http://127.0.0.1:8788/

Или после установки: `Start-Agent-Roomba.bat`.

### Вариант B — один `.exe` (Python на ПК не нужен)

```powershell
.\scripts\build_exe.ps1
```

Потом скопируй `dist\AgentRoomba.exe` куда угодно и запускай двойным кликом.

### Вариант C — pip

```bash
pip install dup-agent-roomba
agent-roomba dashboard
```

## Быстрый старт (3 команды)

```bash
agent-roomba scan --reclaimable --min-mb 10
agent-roomba purge --dry-run pip
agent-roomba purge --yes pip
```

## Что Roomba НЕ трогает

- `.env`
- `~/.ssh`
- `~/.aws`
- `*.pem`, `*.key`
- Рабочие файлы и конфиги

## Как отменить удаление

1. Открой корзину Windows.
2. Найди файлы, удалённые Agent Roomba.
3. Восстанови.

Подробнее: [`docs/RESTORE.md`](docs/RESTORE.md).

## Почему это безопасно

- Catalog allow-list: нет удаления по произвольным путям.
- Корзина по умолчанию: `--force-hard` для безвозвратного удаления.
- Vendor adapters: `ollama rm`, `hf cache`, `pip/uv/npm`, `docker builder prune`.
- Running-app guard: отказ/подтверждение, если приложение может быть открыто.
- Credential deny: отказ от credential-подобных корней и пропуск credential-названных детей.
- CSRF-защита: localhost only, Host allow-list, Origin/Referer exact match, `X-Roomba-Token`.
- Audit: `~/.agent-roomba/audit.jsonl`.

Подробнее: [`docs/SAFETY.md`](docs/SAFETY.md).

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

3 инструмента: `roomba_scan`, `roomba_purge_dry_run`, `roomba_clean` (нужен `confirm: true`).

## Ключевые CLI-команды

| Команда | Что делает |
|---------|------------|
| `agent-roomba dashboard` | Открыть Dashboard |
| `agent-roomba scan` | Сканировать кэши |
| `agent-roomba purge --dry-run` | Показать, что удалит |
| `agent-roomba purge --yes` | Удалить в корзину |
| `agent-roomba history` | История удалений |
| `agent-roomba mcp` | MCP-сервер |

Остальные команды (`doctor`, `list`, `models`) — [`docs/ADVANCED_CLI.md`](docs/ADVANCED_CLI.md).

## Документация

- [`docs/DASHBOARD.md`](docs/DASHBOARD.md) — Dashboard
- [`docs/SAFETY.md`](docs/SAFETY.md) — почему это безопасно
- [`docs/RESTORE.md`](docs/RESTORE.md) — как отменить удаление
- [`docs/ADVANCED_CLI.md`](docs/ADVANCED_CLI.md) — остальные CLI-команды
- [`docs/MCP.md`](docs/MCP.md) — MCP-сервер

## Лицензия

MIT — [`LICENSE`](LICENSE).
