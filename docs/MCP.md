# MCP — DUP Agent Roomba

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

## Инструменты (3)

| Tool | Назначение |
|------|------------|
| `roomba_scan` | Скан каталожных кэшей (read-only) |
| `roomba_purge_dry_run` | Preview одного target (никогда не удаляет) |
| `roomba_clean` | Удаление в корзину **только** если `confirm: true` |

Пример `roomba_clean`:

```json
{
  "target": "pip",
  "confirm": true
}
```

Без `confirm: true` инструмент откажется удалять (можно сначала вызвать `roomba_purge_dry_run`).

Инвентарь моделей Ollama/HF — CLI: `agent-roomba models` (не в MCP `tools/list`).

Проверка:

```bash
agent-roomba mcp --selftest
```
