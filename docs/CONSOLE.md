# Agent Roomba console

Локальный веб-пульт: `agent-roomba-ui` / `agent-roomba dashboard` → http://127.0.0.1:8788/

| Русский | English |
|---------|---------|
| ![пульт RU](console/console-ru.png) | ![console EN](console/console-en.png) |

## Порядок работы

1. **Open…** — выбор папки (Windows dialog). Purge по каталогу allow-list не разблокирует произвольные удаления.
2. **Scan** → зелёный **Clean** (кэши) / модели и логи / report-only строки.
3. Doctor / Models / History / Recycle по необходимости.
4. Chrome: RU/EN/ES/PT/DE, dark/light/system, regular/compact, world clocks.
5. **Scratch** — `~/.agent-roomba` (audit/history), не дерево исходников проекта.

Зелёный Clean = подтверждённое действие по каталогу. Границы заявлений — [`LIMITS.md`](LIMITS.md).

В CLI остаются: `mcp` (без удаления), тонкие флаги purge, сборка exe — [`ADVANCED_CLI.md`](ADVANCED_CLI.md).
