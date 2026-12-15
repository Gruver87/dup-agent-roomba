# Limits — DUP Agent Roomba

Что продукт **делает** и чего **не обещает**.

## Делает

- Сканирует и чистит **только** цели из каталога allow-list.
- По умолчанию отправляет в **Корзину** (не permanent delete).
- MCP: `roomba_clean` удаляет только при явном `confirm: true` (без `--force-hard`).
- Пишет audit в `~/.agent-roomba/audit.jsonl`.
- Dashboard только на localhost с CSRF / Host allow-list.

## Не делает / не обещает

- Не удаляет произвольные пути вне каталога.
- Не чистит удалённый Docker (`DOCKER_HOST` / чужой context) — только отчёт / отказ.
- `docker-wsl` — report-only, не удаляется.
- Очистка кэша ≠ «агент готов» / ≠ soak.

См. также [`SAFETY.md`](SAFETY.md).
