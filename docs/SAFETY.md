# Почему это безопасно

## Правила

| Правило | Поведение |
|---------|-----------|
| Catalog allow-list | Нет удаления по произвольным путям |
| Корзина по умолчанию | Безвозвратно только с `--force-hard` |
| Vendor adapters | `ollama rm`, `hf cache`, `pip/uv/npm`, `docker builder prune` |
| Running-app guard | Отказ / подтверждение, если приложение может быть открыто |
| Credential deny | Отказ credential-подобных корней; пропуск credential-названных детей |
| Catalog leaves | Env-корни (`HF_HOME`, …) должны выглядеть как кэши |
| Dashboard CSRF | Localhost only; Host allow-list; Origin/Referer exact match; `X-Roomba-Token` |
| Report-only | `docker-wsl` не удаляется; удалённый `DOCKER_HOST` — отказ |
| Audit | `~/.agent-roomba/audit.jsonl` |

## Что Roomba НЕ трогает

- `.env`, `~/.ssh`, `~/.aws`, `*.pem`, `*.key`
- Рабочие файлы и конфиги вне каталога allow-list

## MCP

- `roomba_scan` / `roomba_purge_dry_run` — только чтение / preview
- `roomba_clean` удаляет **только** при `confirm: true` (в корзину, без `--force-hard`)

Очистка кэша ≠ «агент готов» / ≠ soak. Границы заявлений — [`LIMITS.md`](LIMITS.md).
