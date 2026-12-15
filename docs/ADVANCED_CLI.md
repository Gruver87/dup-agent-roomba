# Advanced CLI

Эти команды не нужны для базового использования. Они для узкоспециализированных задач.

## `agent-roomba doctor`

Проверить окружение:

```bash
agent-roomba doctor
```

## `agent-roomba list`

Показать список известных кэшей (catalog target ids):

```bash
agent-roomba list
```

## `agent-roomba models`

Показать модели Ollama / Hugging Face (и partial blobs):

```bash
agent-roomba models
```

## `agent-roomba history --days 30`

Показать историю удалений за 30 дней:

```bash
agent-roomba history --days 30
```

## `worktrees` / `projects` / `venvs`

```bash
agent-roomba worktrees --root D:\path\to\repo
agent-roomba projects --root D:\DUP_Projects
agent-roomba venvs --root D:\DUP_Projects
```

## `purge` — флаги

```bash
agent-roomba purge --dry-run TARGET
agent-roomba purge --yes TARGET
agent-roomba purge --yes TARGET --item MODEL_OR_BLOB_ID
agent-roomba purge --yes TARGET --force-hard
agent-roomba purge --yes TARGET --no-vendor
agent-roomba purge --yes TARGET --allow-running-app
```

`TARGET` — id из `agent-roomba list`.

## `scan` — отчёт

```bash
agent-roomba scan --reclaimable --min-mb 10 --md report.md
```

## Dashboard

```bash
agent-roomba dashboard
agent-roomba console          # alias
agent-roomba dashboard --no-open
```

UI: http://127.0.0.1:8788/ — см. [`DASHBOARD.md`](DASHBOARD.md).

## MCP

```bash
agent-roomba mcp
agent-roomba mcp --selftest
```

Инструменты: `roomba_scan`, `roomba_purge_dry_run`, `roomba_clean` (`confirm: true` для удаления в корзину).  
`agent-roomba models` остаётся в CLI; в MCP `tools/list` его нет.

## Сборка `.exe` (Windows)

```powershell
.\scripts\build_exe.ps1
# → dist\AgentRoomba.exe
```
