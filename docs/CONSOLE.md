# Agent Roomba console — how to use

**Never PASS. Not soak. localhost only.** `agent-roomba-ui` → http://127.0.0.1:8788/

| Русский | English |
|---------|---------|
| ![пульт RU](console/console-ru.png) | ![console EN](console/console-en.png) |

## Order

1. **Open…** — native folder dialog (Windows). On POSIX paste/show focus path by hand.
   Catalog **purge** stays allow-listed — Open does not unlock free-form deletes.
2. **Scan** → green **Clean** (caches) / review models & logs / report-only rows.
3. Doctor / Models / History / Recycle as needed.
4. Chrome: RU/EN/ES/PT/DE, dark/light/system, regular/compact, world clocks.
   Scan/purge row text stays mostly RU/EN data.
5. **Scratch** — `~/.agent-roomba` audit/history — not `D:\DUP_Projects`.

Green Clean = confirmed catalog action, **not PASS**. `ready` is always false.

Stays in CLI: `mcp` (never deletes), fine-grained purge flags, build_exe.
