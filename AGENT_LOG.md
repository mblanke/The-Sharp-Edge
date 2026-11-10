# Agent log

Handoff notes between machines. Newest entry last. No secrets.

## 2026-11-10 — Mac (branch `claude/app-server-connectivity-1e1497`)

**Done**
- Diagnosed "app can't see the server": Atlas is healthy; the iPhone's Tailscale node key has expired (`tailscale status` shows it offline). Owner has to re-login in the Tailscale app.
- iOS: GET requests time out after 10 s instead of 60 s (`APIClient.readTimeout`); search keeps 60 s.
- API: `POST /recipes/parse-text` (pasted recipe text → draft, public tier). `passage_import.parse_passage` now reads bullets, `INGREDIENTS/STEPS/NOTES` labels and trailing `(15 minutes)` timers.
- Parser fix, Python + Swift + fixtures: the `c à s` shorthand no longer eats into "casings"/"cashews"/"cacao".
- iOS: Add recipe → Paste recipe text (`PasteCaptureView`), server mode only.
- Suites: api 1949 passed / 2 skipped, iOS 273 passed / 1 skipped, fixtures `--check` clean, features manifest in step. Web suites not run here (no web change).

**Not done / next**
- Harvest Baked Rigatoni is not on the server: the `API_TOKEN` in the Mac's local `.env` is not the one Atlas runs with (401). Payload is ready; it needs the Atlas token.
- Ship order: merge to `main` → Atlas (`git pull --ff-only`, `scripts/backup.sh`, `scripts/restore_drill.sh`, compose build, owner runs `up -d`) → `./ios/release.sh` → update from TestFlight on the phone.
