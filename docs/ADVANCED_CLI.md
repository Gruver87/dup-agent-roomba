# Advanced CLI — DUP Agent Roomba

Команды и флаги, которых нет на главном экране README.

## history

Сводка освобождённого места из локального audit-лога:

```bash
agent-roomba history --days 30
```

## worktrees

Список / удаление git worktrees агентов:

```bash
agent-roomba worktrees --root D:\path\to\repo
agent-roomba worktrees --root D:\path\to\repo --remove PATH
```

## projects

Поиск stale `node_modules` / `.venv` / `target` под корнями:

```bash
agent-roomba projects --root D:\DUP_Projects
```

## venvs

Поиск venv и дублирования watch-пакетов:

```bash
agent-roomba venvs --root D:\DUP_Projects
```

## purge — флаги

```bash
agent-roomba purge --dry-run TARGET
agent-roomba purge --yes TARGET
agent-roomba purge --yes TARGET --item MODEL_OR_BLOB_ID
agent-roomba purge --yes TARGET --force-hard          # без Корзины
agent-roomba purge --yes TARGET --no-vendor           # только path recycle
agent-roomba purge --yes TARGET --allow-running-app   # если приложение может быть открыто
```

`TARGET` — id из `agent-roomba list` (каталог allow-list).

## scan — отчёт

```bash
agent-roomba scan --reclaimable --min-mb 10 --md report.md
```

## dashboard / console

```bash
agent-roomba dashboard
agent-roomba console          # alias
agent-roomba dashboard --no-browser
```

UI: http://127.0.0.1:8788/ — см. [`CONSOLE.md`](CONSOLE.md).

## MCP

```bash
agent-roomba mcp
```

Только `roomba_scan`, `roomba_models`, `roomba_purge_dry_run`, `roomba_clean_safe`. Удаления через MCP нет.

## Сборка .exe (Windows)

```powershell
.\scripts\build_exe.ps1
# → dist\AgentRoomba.exe
```

Один клик без установленного Python: `install.bat` / `Start-Agent-Roomba.bat`.
