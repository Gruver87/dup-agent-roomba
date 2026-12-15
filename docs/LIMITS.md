# Limits & honesty — DUP Agent Roomba

Что продукт **делает** и чего **не обещает**.

## Делает

- Сканирует и чистит **только** цели из каталога allow-list.
- По умолчанию отправляет в **Корзину** (не permanent delete).
- MCP-инструменты — только чтение / dry-run; **никогда не удаляют**.
- Пишет audit в `~/.agent-roomba/audit.jsonl`.
- Dashboard только на localhost с CSRF / Host allow-list.

## Не делает / не обещает

- Не удаляет произвольные пути вне каталога.
- Не чистит удалённый Docker (`DOCKER_HOST` / чужой context) — только отчёт / отказ.
- `docker-wsl` — report-only, не удаляется.
- Очистка кэша ≠ «агент готов» / ≠ готовность продукта / ≠ soak.
- Health пульта всегда с `ready=false` — это маркер честности UI, не баг.

## Связанные продукты

- [`dup-blackbox`](https://github.com/Gruver87/dup-blackbox) — flight recorder MCP-сессий (отдельный продукт, без merge MCP).
- [`dup-chronoforge`](https://github.com/Gruver87/dup-chronoforge) — детерминированный симулятор багов агента.
- [`dup-presenter`](https://github.com/Gruver87/dup-presenter) — cinema / deck для ролика Roomba.
