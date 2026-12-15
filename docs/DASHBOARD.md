# Agent Roomba Dashboard

Локальный веб-пульт: `agent-roomba dashboard` / `agent-roomba-ui` → http://127.0.0.1:8788/

| Русский | English |
|---------|---------|
| ![пульт RU](console/console-ru.png) | ![console EN](console/console-en.png) |

## Порядок работы

1. **Open…** — выбор папки (Windows dialog). Purge по каталогу allow-list не разблокирует произвольные удаления.
2. **Scan** → зелёный **Clean** (кэши) / модели и логи / report-only строки.
3. Doctor / Models / History / Recycle по необходимости.
4. Chrome: RU/EN/ES/PT/DE, dark/light/system, regular/compact, world clocks.
5. **Scratch** — `~/.agent-roomba` (audit/history), не дерево исходников проекта.

Зелёный Clean = подтверждённое действие по каталогу. Безопасность — [`SAFETY.md`](SAFETY.md).

В CLI остаются: `mcp`, тонкие флаги purge, сборка exe — [`ADVANCED_CLI.md`](ADVANCED_CLI.md).
