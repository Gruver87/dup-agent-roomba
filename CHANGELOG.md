# Changelog

## [0.5.15] - 2026-12-15

Target release: v0.5.15

- Cross-platform Trash: status/empty on Linux (`gio`/XDG) and macOS (Finder);
  Windows Recycle Bin unchanged; purge still via `send2trash`.
- CI matrix: ubuntu + windows + macos; `install.sh` for POSIX.
- README: Windows · Linux · macOS (no Windows-only hero).

## [0.5.14] - 2026-12-15

Target release: v0.5.14

PyPI OIDC / Release run: https://github.com/Gruver87/dup-agent-roomba/actions/runs/49561867085

- Master-prompt Stage 1 polish: README hero + never-touch list + SmartScreen note;
  Dashboard UI copy (Console → Dashboard; no ready=false/PASS chrome); safety
  details stay in `docs/SAFETY.md` / `docs/RESTORE.md`.

## [0.5.13] - 2026-12-15

Target release: v0.5.13

PyPI OIDC / Release run: https://github.com/Gruver87/dup-agent-roomba/actions/runs/49560651468

- **Product README (priority 2):** product language — what it does / what it does
  not touch / restore from Recycle Bin / why safe. Cinema / ready=false / PASS
  jargon off the main page.
- Docs: `docs/DASHBOARD.md` (from CONSOLE), `docs/SAFETY.md`, `docs/RESTORE.md`,
  `docs/MCP.md`, `docs/ADVANCED_CLI.md`.
- **MCP surface = 3 tools:** `roomba_scan`, `roomba_purge_dry_run`, `roomba_clean`
  (requires `confirm: true`; Recycle Bin only). `roomba_models` stays CLI-only.
  `agent-roomba mcp --selftest` checks the surface.

## [0.5.12] - 2026-12-15

Target release: v0.5.12

- First product-README pass + removed `docs/deliberation/` (backup under
  `%USERPROFILE%\roomba-deliberation`). Superseded by 0.5.13 MCP/docs alignment.

## [0.5.11] - 2026-12-14

Target release: v0.5.11

PyPI OIDC / Release run: https://github.com/Gruver87/dup-agent-roomba/actions/runs/49168566333

- **Console kit (Roomba skills, not Faultline/ProofPack):** Open… folder dialog,
  RU/EN/ES/PT/DE chrome, dark/light/system, density, world clocks, Help, Scratch
  map (`~/.agent-roomba`). Health keeps ``ready=false``. Frame denial headers.
  Screenshots ``docs/console/``. Deliberation ``docs/deliberation/*0.5.11*``
  (real DeepSeek API + Ollama Qwen — not Grok Task). Docs: ``docs/CONSOLE.md``.
  Purge stays catalog allow-listed. Not PASS / not soak.

## [0.5.10] - 2026-12-13

Target release: v0.5.10

- **MCP TDQS Presenter-style** — Call first / Not X sibling routing in
  `agent_roomba.mcp_tdqs` (align with dup-presenter Glama ~A pattern). MCP still
  never deletes. Not PASS / not soak.

## [0.5.9] - 2026-12-13

Target release: v0.5.9

- **MCP TDQS enrich** (`agent_roomba.mcp_tdqs`): long when/when-not descriptions,
  MCP annotations (`readOnlyHint` etc.), per-parameter schema descriptions, sibling
  routing for Glama Tool Definition Quality Score. Behavior unchanged — MCP still
  never deletes. Not PASS / not soak.

## [0.5.8] - 2026-12-13

Target release: v0.5.8

- **PyPI:** Trusted Publishing (OIDC) via `.github/workflows/release.yml` job
  `Publish to PyPI (OIDC)`. First wheel/sdist upload path. Distribution only —
  not PASS / not soak. Safety fixes from 0.5.7 unchanged.

## [0.5.7] - 2026-12-13

Target release: v0.5.7

Safety / honesty fixes from Qwen + principal audit (not PASS / not soak):

- **R02:** refuse purge when validated catalog roots are empty — adapters cannot
  bypass leaf/profile guards; pass `validated_roots` into adapters.
- **R03/R10:** `clear_tree` uses `scandir` without following junctions; 3.11
  reparse-tag shim when `os.path.isjunction` is missing; `relative_to(root)` check.
- **R01:** dashboard Origin/Referer exact host match (no `startswith`); Host
  allow-list on GET/POST; require Origin or Referer on mutations.
- **R04:** credential/junction scan before whole-root Recycle Bin.
- **R05:** adapter branch marks `partial` on recycle/skip/vendor-exit notes;
  pkgmgr `ok` no longer constant True.
- **R07:** `Clear-RecycleBin` returncode + residual count checked; no false
  «Корзина очищена.» on failure.
- **R08:** remote Docker detects `http(s)://` and non-default `DOCKER_CONTEXT`.
- **R11:** `ensure_audit_writable` before destructive purge/recycle; `append_audit`
  returns `(path, wrote_ok)`.

Tests: `tests/test_audit_r01_r08_fixes.py`, extended CSRF/fsutil guards.

Tagged at `5842c49`. CI `49032523186` green. Release exe run `49032609314`
(unsigned PyInstaller — verify SHA-256). Not on PyPI. Not PASS / not soak.
