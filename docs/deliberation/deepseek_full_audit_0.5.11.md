# DeepSeek — полный аудит Agent Roomba console 0.5.11

**Runner (honest):** `deepseek-chat` @ `https://api.deepseek.com/v1` via env key (not printed).
**Not PASS. Not soak.**

# Аудит консоли dup-agent-roomba 0.5.11

Runner: **неизвестен** — в присланном материале нет метаданных о модели/endpoint, которая сформировала этот ответ. Утверждать конкретную модель/endpoint было бы выдумкой. Fail-closed: **Runner: не подтверждён**.

## Вердикт (не PASS / не soak)

**Не PASS. Не soak. Не ops-ready.** Это аудит по фрагментам исходников и BRIEF/CHANGELOG/CONSOLE.md, а не по живому прогону. Ни один пункт ниже не является подтверждением работоспособности в реальной среде.

## Что есть

- **Заявленный скоуп 0.5.11** (BRIEF + CHANGELOG): Open folder, chrome RU/EN/ES/PT/DE, тема dark/light/system, density, часы, Help, Scratch, `ready=false`, CSRF `X-Roomba-Token`, Host allow-list, frame-deny, purge только по каталогу allow-list.
- **Scratch map** (`scratch_map()`): возвращает `ok:true`, `ready:false`, пути `~/.agent-roomba`, `audit.jsonl`, флаг `audit_exists`. Явно помечено «Not DUP_Projects. Not PASS.»
- **CSRF-токен**: `_DASH_TOKEN = secrets.token_urlsafe(24)`, инжектится в `index.html` через `__ROOMBA_TOKEN__` (meta `roomba-token`). Токен per-process.
- **Host allow-list**: `_loopback_host_header()` — разбор `[::1]:port`, `host:port`, отказ при не-loopback, проверка порта.
- **Origin/Referer**: `_loopback_origin()` — точное сравнение scheme+host, отказ при userinfo, отказ при пустом значении (мутации обязаны слать Origin/Referer). Комментарий «never prefix startswith (R01)» — заявлено как фикс.
- **Open folder** (`browse_folder()`): PowerShell `FolderBrowserDialog`, `-STA`, таймаут 180с, экранирование `'`, `resolve()`, проверка `is_dir()`. Возвращает `ready:false` и пометку «Catalog purge still allow-listed».
- **UI-оболочка** (`index.html`): тема/плотность через `data-theme`/`data-density`, `color-scheme`, `notranslate`, `prefers-color-scheme` для `system`, `.seg`, `.clocks`, `.help`, `.pill`, `.path-read`.
- **Локализация**: `PLAIN_RU/EN`, `CALM_RU/EN` — покрывают перечисленные цели (ollama, hf, playwright, agent-logs, uv, pip, cargo, npm, poetry, yarn, pnpm, torch, whisper, lmstudio, gpt4all, comfyui, claude/codex/cursor-cache, docker-builder, docker-wsl, conda-pkgs, go-mod, tiktoken, nltk, hf-hub-cache).
- **Документация**: CONSOLE.md явно говорит «Never PASS. Not soak. localhost only», «Green Clean = confirmed catalog action, not PASS», «`ready` is always false».
- **CLI-скоуп**: `mcp` (never deletes), fine-grained purge flags, build_exe — вынесены из консоли.

## Дыры

1. **Нет живого прогона.** Всё выше — чтение кода и текста. Ни одного реального запроса к `127.0.0.1:8788`, ни одного реального `Scan`/`Clean`/`Doctor`/`History`/`Recycle`, ни одного реального `browse_folder` на Windows. Поведение не подтверждено.
2. **`server.py` обрезан.** Не видно: обработчика POST, проверки `X-Roomba-Token` на сервере, frame-deny заголовков (`X-Frame-Options`/`CSP frame-ancestors`), реального вызова `purge_target` с проверкой allow-list, обработки `Host` на каждом запросе (функция есть — вызов не показан), обработки `Origin` на мутациях (функция есть — вызов не показан). Fail-closed: **не подтверждено, что эти проверки реально применяются**.
3. **`index.html` обрезан.** Не видно: реального `fetch` с заголовком `X-Roomba-Token`, реальной кнопки Open, реального вызова `/api/browse`, реальной блокировки free-form purge в UI, реальной работы Help/Scratch/часов.
4. **`browse_folder` — Windows-only по факту.** На POSIX возвращает `ok:false` (по коду — только `powershell`). CONSOLE.md это признаёт («On POSIX paste/show focus path by hand»), но в BRIEF `has_browse:true` без оговорки — читать как «есть на Windows», не «есть везде».
5. **`browse_folder` не проверяет allow-list.** Возвращает любой выбранный каталог. Это ок только если purge отдельно проверяет каталог — но эта проверка в присланном фрагменте **не видна**. Fail-closed: **не подтверждено, что Open не расширяет purge**.
6. **`_loopback_origin` не проверяет порт.** Сравнивает только scheme+host. Origin `http://127.0.0.1:9999` пройдёт, если сервер на 8788. Для CSRF это обычно приемлемо (loopback), но заявленный «exact scheme+host(+port) match» в комментарии **не соответствует коду** — комментарий врёт.
7. **`_loopback_host_header`**: при `raw.count(":") == 1` и невалидном порте (`p` не цифры) `host_port=None` → порт не проверяется. Т.е. `Host: 127.0.0.1:abc` пройдёт allow-list. Мелочь, но заявленный allow-list не строгий.
8. **`_DASH_TOKEN` — per-process, не per-session.** Один токен на весь процесс; при multi-user loopback (редко, но) — общий. Не дыра сама по себе, но «CSRF» здесь = «same-process token», не «per-client».
9. **`scratch_map` возвращает `ok:true` при `audit_exists:false`.** Т.е. «ok» не значит «audit есть». Читать буквально: `ok` = «функция отработала», не «всё хорошо».
10. **`ready:false` везде — это правильно, но не доказательство.** Отсутствие `ready:true` не доказывает, что нет другого пути, который его выставит. В присланном коде `ready` только `False` — но код обрезан.
11. **CHANGELOG 0.5.11 датирован 2026-12-14** — будущая дата относительно «сейчас». Либо артефакт, либо часы среды. Не PASS-критерий, но флаг на «не выдумано ли».
12. **Нет тестов, нет CI-логов, нет `pytest`-вывода, нет `curl`-сессии.** Ни одного артефакта исполнения.

## Риски / как нельзя читать

- **Нельзя читать «есть в BRIEF» как «работает».** BRIEF — это декларация, не доказательство.
- **Нельзя читать «есть в коде» как «применяется».** Функции `_loopback_origin`/`_loopback_host_header` есть, но вызовы в обрезанном `server.py` не видны. Fail-closed: считать, что **не применяются**, пока не показан вызов.
- **Нельзя читать «Open…» как «безопасно».** `browse_folder` возвращает произвольный каталог; безопасность зависит от проверки в `purge_target`, которая не показана.
- **Нельзя читать «CSRF X-Roomba-Token» как «CSRF-защита».** Токен в meta-теге `index.html` — любой, кто может прочитать страницу (same-origin), получит токен. Это защита от cross-origin POST, не от XSS. Заявлено корректно, но не переоценивать.
- **Нельзя читать «frame-deny» как «подтверждено».** Заголовки в присланном фрагменте не видны.
- **Нельзя читать «RU/EN/ES/PT/DE» как «5 языков работают».** В коде видны `PLAIN_RU/EN` и `CALM_RU/EN`; ES/PT/DE в присланном фрагменте **не видны**. BRIEF говорит `has_es:true` — но кода ES нет в материале. Fail-closed: **ES/PT/DE не подтверждены**.
- **Нельзя читать «Scratch ok:true» как «Scratch работает».** Это map путей, не проверка записи/чтения audit.
- **Нельзя читать «0.5.11» как «релиз».** CHANGELOG говорит «Target release», дата в будущем. Это заявка, не факт.
- **Нельзя читать «green Clean» как «PASS».** CONSOLE.md сам это запрещает.
- **Нельзя читать «localhost only» как «изолировано».** Loopback — не граница безопасности против локальных процессов.

## Отказные формулировки

- «PASS» — **не заявляю**. Нет живого прогона, нет артефактов исполнения.
- «Soak / 48h / ops-ready» — **не заявляю**. Нет ни одного часа наблюдения.
- «Безопасно удаляет» — **не заявляю**. Allow-list purge в присланном коде не виден.
- «Open не открывает произвольные удаления» — **не подтверждаю**. Виден только выбор каталога; проверка на purge не показана.
- «CSRF защищён» — **не подтверждаю**. Токен есть, серверная проверка не видна.
- «Frame-deny работает» — **не подтверждаю**. Заголовки не видны.
- «5 языков» — **не подтверждаю**. Видны RU/EN; ES/PT/DE в материале отсутствуют.
- «Host allow-list строгий» — **не подтверждаю**. `_loopback_host_header` пропускает `Host: 127.0.0.1:abc`.
- «Origin exact match» — **не подтверждаю**. Комментарий врёт: порт не сравнивается.
- «Runner: <модель>» — **не заявляю**. Метаданных нет.
- «Готово к использованию» — **не заявляю**. Максимум: «фрагменты кода и документации согласуются с заявленным скоупом 0.5.11; поведение не проверено».

## Итог одной строкой

**0.5.11 — это заявка на консольный kit с правильными намерениями (ready=false, allow-list purge, loopback, CSRF-токен, локализация RU/EN), но по присланным фрагментам нельзя подтвердить ни одной защиты в работе: нет живого прогона, нет серверных проверок токена/Host/Origin/frame-deny, нет ES/PT/DE, `browse_folder` не ограничен allow-list'ом — не PASS, не soak, не ops-ready.**