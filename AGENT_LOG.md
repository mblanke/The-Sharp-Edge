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

**Shipped**
- Pushed to `origin/main` and `origin/claude/goofy-franklin-c0443e` (the branch Atlas runs; its five ops fixes are now in main too).
- Atlas checkout pulled to the new tip; backup `backups/20261110T152052Z` taken and restore drill passed; api + web images built.
- Migration rehearsal on a scratch copy of that backup: 0009 → 0017 clean, 23 recipes / 29 versions intact.
- TestFlight build `2611101023` uploaded. `ios/release.sh` needed two fixes first: executable bit, and the empty `AUTH` array under `set -u` on bash 3.2.

**Not done / next**
- **Owner runs on Atlas:** `docker compose -f docker-compose.yml -f docker-compose.atlas.yml up -d` in `/opt/stacks/sharp-edge`. The running api/web containers date from 2026-09-07 (schema 0009), so this applies migrations 0010–0017 and two months of changes, not only parse-text.
- After that: check `/api/v1/healthz` and `POST /api/v1/recipes/parse-text`.
- Harvest Baked Rigatoni is not on the server: the `API_TOKEN` in the Mac's local `.env` is not the one Atlas runs with (401). It needs the Atlas token, or paste it through the new screen once the phone is updated.
- iPhone: re-login to Tailscale (node key expired), then update the app from TestFlight.

### 2026-11-10 (later) — Mac — Atlas restart check
- Owner reported `up -d` done; checked from the Mac and it has **not** taken effect: api and web containers still created 2026-09-06, alembic at 0009, `POST /recipes/parse-text` answers 405, route absent from openapi. New images (built 2026-11-10 10:22) are present and unused.
- `/api/v1/healthz` timed out at 10 s while `/recipes` answered in 5 s; not diagnosed (old container).
- Next step: owner runs `docker compose -f docker-compose.yml -f docker-compose.atlas.yml up -d` in `/opt/stacks/sharp-edge` (both `-f` flags), then re-verify healthz, alembic 0017, parse-text.

### 2026-11-10 (evening) — Mac — paste import runs on the device
- Correction to the entry above: the owner had **not** run `up -d`; Atlas restart is deferred by choice. Atlas still serves the 2026-09-06 containers at schema 0009. Take a fresh `scripts/backup.sh` before restarting.
- Done: `ios/TheSharpEdge/Domain/PassageParse.swift` (Swift port of `parse_passage`), fixture `passage_import.parse_passage` + Python and Swift consumers, `features.toml` entry `paste-import`, local and sample data sources parse on device, `CachingDataSource.parseText` is device-first, "Paste recipe text" shows in both notebook modes.
- Not shipped: this is not in TestFlight build 2611101023 (that build still needs the server route). Needs a new `ios/release.sh` run.
- Not on the server: Harvest Baked Rigatoni (local write token is not the Atlas one).
- Known, pinned not fixed: section title "Chef'S", "4 fl oz" read as a count (see DECISIONS.md).
- Shipped after the entry above: `885be33` pushed to `main`, the deploy branch and this branch; TestFlight build **2611101604** uploaded (device-side paste import). Atlas checkout not pulled, stack not restarted.

### 2026-12-12 — Mac — next-version (v3) plan
- Wrote `docs/next-version.md`: measured baseline + 10x targets per metric, six slices. It reverses roadmap-v2's "10x arc abandoned" line on purpose and says so; needs owner yes.
- Measured live (Atlas still on 2026-09-06 containers): `/search` 6.9–7.4 s (rag-api rerank-bound: 3.3 s at top_k 8, 6.1 s at 20); recipe reads ~80 ms idle; web `/` 0.2–8.5 s, unexplained (Atlas under load).
- No code changed. Next step: owner approves, then slice 1 (in-process retrieval cache in `atlas_rag.py`).

### 2026-12-12 (later) — Mac — slice 1: search cache
- `AtlasRag.retrieve` now answers repeated questions from an in-process cache (6 h TTL, 512 entries, empties and 502s never stored). Six tests added; api suite 1966 passed / 2 skipped.
- Not verified live: Atlas still runs the September containers. Next step: owner runs slice 0 (backup → `up -d`), then time a repeated `/search`.

### 2026-12-12 (later) — Mac — slice 2: Server-Timing
- api responses carry `Server-Timing: app;dur=`; web pages carry `ssr;dur=` (new `web/src/hooks.server.ts`). api 1968 passed / 2 skipped; vitest 770; svelte-check 0 errors (17 old warnings in RecipeForm.svelte); production build checked by curl.
- **Playwright not run:** Docker's port forward holds 127.0.0.1:8001, so the e2e API cannot bind. Free that port, then `cd web && npx playwright test`.
- Next step: slice 0 (owner deploy), then the 50-sample measurement in `docs/next-version.md` slice 2.

### 2026-12-13 — Mac — slice 3: two-stage library search
- rag-api `/retrieve` got `expand` and `rerank` flags from the RAG session (Atlas commit 380ec98, restarted 08:30 EST).
- App: searches send `expand: false`; `rag_fetch_k` 24 → 12; `/search?fast=true` skips rerank; web library and iPad library show fast results first, then the reranked ones. Live: first results 0.19–0.30 s (was ~7 s), reranked 2.0–3.1 s.
- Ratchet: 25/26 in all three configurations; the one miss (GF flour substitution) predates this change → Kanzo the-sharp-edge#155.
- Suites: api 1972 / 2 skipped, vitest 773, svelte-check 0 errors, iOS 281 / 1 skipped, fixtures/features/design checks clean. Playwright not run (Docker holds :8001).
- **Owner, at slice 0:** set `RAG_FETCH_K=12` in `/opt/stacks/sharp-edge/.env` (it pins 24 and overrides the new default).

### 2026-12-13 (later) — Mac — slice 4: reach 15/18
- Six local commits from `d17e5bd` on: iPad Kitchen (diners, pantry, gear) on the DataSource seam; recipe page verdict, shared gear, pot-clamped stepper, grams, hydration, swaps; Kitchen "what you can make" and season; iPad cook-together from Plan. Web: pantry, litres, can-make and season on /kitchen; verdict, ceiling, grams, hydration and swaps on the recipe page.
- `features_check --list`: 15/18. menu-structure, menu-grammar and knives are recorded as decisions.
- Suites: api 1972 / 2 skipped, vitest 773, svelte-check 0 errors, iOS 291 / 1 skipped, fixtures/features/design clean. Simulator pass (sample data): pantry, ranking, season, 2 L pot clamp, verdict, grams, swaps and cook-together all seen working.
- Review fixes: local mode kept equipment needs off new versions and imports (the shared-gear warning could never fire on a local iPad), now carried and tested; swaps hidden when the table can't be read; "too much for the pot as written" copy; 0 g rows keep their measure. iOS 294 / 1 skipped.
- Web checked by hand against the seeded e2e API on :8011 (PORT env, config untouched). Playwright itself not run (Docker holds :8001).
- Owed (in docs/next-version.md slice 4): pan sheet, missing-gear list, pantry-ranked home, literal pantry matching.
- Next step: owner runs slice 0 deploy; then slice 5 (content) or the owed items.

## 2026-12-13 — Mac — slice 5 (content intake)
- Built: iPad Drafts screen (queue with GF counts, batch links + photos), web /drafts photo batch and GF warnings, `gf_risks` on draft cards, and the hard GF gate on *becoming* live and GF-tagged (create active, going active, tagging a live recipe), on the server (422) and in the local notebook. Owner chose this over the wide gate, which would have locked 5 flagged GF seed recipes. Safety tests that need such rows use the `rows_past_the_gate` fixture.
- Tests: api 1976 / 2 skipped, vitest 773, iOS 298 / 1 skipped. Web gate and queues checked by hand on :8011. Playwright not run (Docker holds :8001).
- Next: owner cooks from it; Atlas deploy (slice 0) still the owner's.

## 2026-12-13 (evening) — Mac — merges, GitHub catch-up, CI green, archived UX port
- Slices 1–5 merged (Forgejo PR 1). GitHub `main` was 10 commits apart from Forgejo; the owner chose to overwrite it. The old GitHub main is kept on `archive/github-main-2026-09-26` (`20fa2df`). Both remotes now track Forgejo: merge there, then fast-forward GitHub `main` to the same commit.
- Archived commits reviewed (Kanzo #161). Ported: the CI `prepare` script (vitest failed on every clean checkout), the web `?` shortcut sheet + `g`-jumps, the shopping list in two columns from 900 px, and the iPad notebook grid (one grid in glue-in order, not per category). The rest was superseded by main.
- CI fixed (#162, #163): the Playwright job installs WebKit (the iphone/ipad projects need it), and the iOS job ad-hoc signs instead of disabling signing, so the App Group test stays real. Parity is green on all five jobs for the first time.
- Both mains at `48517ab`. Suites: vitest 773, svelte-check 0 errors, iOS 298 / 1 skipped, e2e 71 locally + CI green.
- Local e2e on this Mac: start the API on :8011 with a scratchpad Playwright config (`PORT=8011`). `cook.spec.ts` and `versions.spec.ts` hardcode :8001 and fail locally only.
- Next (owner): Atlas redeploy (slice 0) and `RAG_FETCH_K=12` in the Atlas `.env`; close Kanzo #161–#163.
