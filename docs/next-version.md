# The Sharp Edge — next version (v3): 10x where it is real

Written 2026-12-12. Proposal, not yet agreed.

## Read this first: it reverses a written decision

`docs/roadmap-v2.md` lists "the 10x arc's later movements" under **Deliberately abandoned**.
It also gives Phase 3 no new code on purpose. This plan does not bring back the abandoned
pillars (menu composer, cook rooms, kitchen display, sync, curriculum). It sets a 10x target
on each measurable thing where 10x is possible, and it says plainly where it is not.
The owner confirms or rejects that before slice 1 starts.

## Measured baseline (2026-12-12, from the Mac over Tailscale)

Atlas still runs the **2026-09-06 containers (schema 0009)**. Every live number below is for
September code unless it is marked as HEAD.

| Metric | Now | v3 target | Factor | How |
|---|---|---|---|---|
| `GET /search` (library), cold query, reranked | **6.9–7.4 s** | ≤ 3.5 s → **2.0–3.1 s measured** | 2–3x | Slice 3: no query expansion, fetch_k 12. |
| `GET /search`, repeated query | 6.9–7.4 s | ≤ 0.05 s | **>100x** | Needs new work: result cache (slice 1). |
| `GET /search`, cold, first results on screen | 7 s | ≤ 0.7 s → **0.19–0.30 s measured** | **~25x** | Slice 3: rag-api `rerank: false` fast stage. |
| `/ask` time to first token | not measured | — | — | Not measured: no GPU load test from this app (CLAUDE.md §9). |
| `GET /recipes`, `/recipes/{slug}`, `/healthz` | 77–100 ms when Atlas is idle | — | **none available** | Mostly network. There is no 10x here. |
| `GET /library/books` | 0.28–1.17 s | ≤ 0.1 s | ~10x | Needs new work: cache the coverage facet per ingest pass. |
| Web home `/` (SSR) | 0.2 s → 8.5 s (9 samples) | p95 ≤ 0.5 s | — | **Unexplained.** `/recipes` swung from 0.08 s to 2.3 s over the same minutes, so Atlas was under outside load. Needs server-side timing (slice 2) before any target. |
| Features a cook can reach | **7 / 18** | 18 / 18 (or 17 with knives written down) | 2.6x | roadmap-v2 Phase 2. |
| Recipes in the app | **26** | **260** | **10x** | roadmap-v2 Phase 3 bulk import, with the notebook's 184 pages as the frame. |

Suite counts are the last recorded ones from `AGENT_LOG.md` (2026-11-10), not runs from today:
api 1949 / 2 skipped, iOS 273 / 1 skipped.

## Slice 0 — Deploy what is already built (owner, no code)

- [ ] `scripts/backup.sh` on Atlas, then the restore drill.
- [ ] `docker compose -f docker-compose.yml -f docker-compose.atlas.yml up -d` in `/opt/stacks/sharp-edge`.
- [ ] Check: `/api/v1/healthz`, alembic at 0017, `POST /recipes/parse-text` answers 401 (it exists) instead of 405.
- [ ] Measure the table again against HEAD. Every number above becomes a HEAD number.

## Slice 1 — Search cache: repeat queries > 100x ✅ built 2026-12-12

A dict on `AtlasRag` in `api/app/services/atlas_rag.py`. No new module, setting or dependency.
`retrieve` checks it first; the old body is `_retrieve`, unchanged.

- Key: normalised question (casefold, whitespace collapsed, trailing `?` dropped), `top_k`, sorted `books`, `as_passages`.
- TTL 6 h, which matches `rag-ingest.timer`. At most 512 entries; the oldest goes first.
- Empty results and 502s are never stored, so an Atlas outage is not pinned.
- Both `/search` and `/ask` get it. Cached chunks stay in api memory and follow the same local-only path, so the tier firewall is unchanged.
- Known limit: one cache per process, emptied on restart. That is fine at one worker.
- Tests in `api/tests/test_atlas_rag.py`. The live 7 s → <50 ms check waits on slice 0.

## Slice 2 — Server-Timing on every route, then decide the web target

- [x] api: `Server-Timing: app;dur=<ms>` from a plain ASGI middleware in `api/app/main.py` (not `@app.middleware`, which mishandles the streamed `/ask` and `/live` responses; for a stream the figure is time to first byte). Built 2026-12-12.
- [x] web: `web/src/hooks.server.ts` appends `ssr;dur=<ms>` to every rendered page. Static assets skip the hook. Built 2026-12-12.
- [ ] After slice 0, take 50 samples each of `/` and `/r/goulash`, when Atlas is idle and during an ingest sweep. Write p50 and p95 here:
  `curl -s -o /dev/null -D - -w "total=%{time_total}\n" http://100.110.190.10:3010/ | grep -iE "server-timing|total"`.
  `ssr` minus the api's `app` time (curl the api route directly) is render time; `total` minus `ssr` is network.
- [ ] Only then set a web target. If `/recipes` itself is slow under load, that is Atlas contention, not app code; write it down and do not "optimise" it here.

## Slice 3 — First results in under 0.7 s ✅ built 2026-12-13

Where the 7 s went, measured inside rag-api on Atlas: query expansion (an LLM call per
search, at temperature 0.7) took about 1 s, and it tripled the passages to rerank, at about
45 ms each. Embedding plus search took 0.1 s.

- [x] Atlas: rag-api `/retrieve` accepts `expand` and `rerank`, both defaulting to on (built by the RAG session, Atlas commit `380ec98`).
- [x] App: every search sends `expand: false`. The evalkit ratchet scored 25/26 with expansion on, with it off, and with off plus fetch_k 12: the same single miss each time (Kanzo the-sharp-edge#155, which predates this change).
- [x] `rag_fetch_k` 24 → 12. **Atlas's `/opt/stacks/sharp-edge/.env` still sets `RAG_FETCH_K=24` and overrides this; change it to 12 at the slice 0 deploy.**
- [x] `/search?fast=true`: hybrid order, no rerank, no named-book or neighbour round trips. The web library page and the iPad library both request fast and full together, show the fast results at once, and swap in the reranked ones with `settle`. `/ask` stays on the full path.

Measured live with the new code (Mac → Atlas, top_k 20, three questions):

| Stage | Before | Now |
|---|---|---|
| First results on screen | ~7 s | **0.19–0.30 s** |
| Reranked results | ~7 s | 2.0–3.1 s |
| Repeated question | ~7 s | ~0 ms (slice 1) |

## Slice 4 — Reach: 7/18 → 15/18 ✅ built 2026-12-13 (owner chose 15/18)

Use the order roadmap-v2 already gives: the `DataSource` seam with tombstones, then diners,
pantry and batterie, then grams / baker's % / pans / substitutions, then menu structure and
season, then the rest. Screens are designed with the `impeccable` skill against
`docs/design-language.md`. The section is done when `features_check.py --list` prints 18/18,
and an iPad in local notebook mode can add to the pantry, rank recipes by it, clamp a scale
to the largest pot, and warn about shared gear.

Built (commits `d17e5bd`…, local only):
- **iPad:** a Kitchen screen (Table, Pantry, Batterie) on the same `DataSource` seam in all four
  implementations. Local mode marks deletions instead of erasing them. The recipe page gets a
  verdict for everyone on the list, a shared-gear warning, a scale stepper clamped to the
  largest pot, a grams toggle, a hydration line and per-ingredient swaps. Kitchen adds "what you
  can make" and what's in season. Plan days with two or more dishes open a cook-together timeline.
- **Web:** `/kitchen` gains the pantry, litres on gear, "what you can make" and season. The
  recipe page gets the verdict, the ceiling, grams, hydration and swaps, and loads in two
  batches instead of four serial calls.
- A table that can't be read now says so on both clients, instead of showing nothing.
- `features_check --list`: **15/18 reached**. menu-structure, menu-grammar and knives are recorded as
  decisions, not gaps.

Cut or moved, still owed:
- The pan sheet (density's pan scaling) has no screen. Grams and baker's % reach density without it.
- Missing gear isn't listed before shopping.
- "Home sorted by pantry" shipped as a list on Kitchen; home order is unchanged.
- Pantry matching is literal: "salmon" in the pantry does not cover "salmon fillet" (seen in the
  simulator; the rule is fixture-pinned on all three surfaces).
- Web Playwright not run (Docker still holds :8001). The web half was checked by hand instead,
  against the seeded e2e API on :8011: verdict, ceiling, shared colander, grams, baker's %, swaps
  filtered for a celiac, and the pantry add/remove/rank on /kitchen.
- Pantry "missing" names from the server can come out mangled ("1 3 cup fresh raspberrie"); this
  predates slice 4.

## Slice 5 — Content: 26 → 260 recipes (roadmap-v2 Phase 3) — ✅ built 2026-12-13

- [x] Batch import on the iPad: a **Drafts** screen (sidebar → Drafts) with the review queue, an
  "Import links" box (`/import/batch`) and "Import photos" (multi-select, `/import/batch/photos`).
  Server mode only; on a local notebook the screen says why and still lists local drafts.
- [x] Web `/drafts` gets the photo batch (the first client of that endpoint) and shows each new
  draft's hidden-gluten lines. Before this the endpoint returned them and the page dropped them.
- [x] **The GF gate (hard, transition).** Nothing *becomes* live and tagged gluten-free while the
  audit flags a line. That covers being created as active, a draft or archived recipe going active,
  and the GF tag being added to a live recipe. It runs on the server (422 naming the lines) and in
  the local notebook alike, so no sequence of steps gets around it. There is no override: write the
  line honestly ("gluten-free tamari") or untick GF. A recipe that is already live and tagged edits
  freely (owner's decision, 2026-12-13). Five GF seed recipes carry flagged lines today
  (cucumber-dressing, both flank marinades, cucumber-salad-thai, tequila-lime); their warnings still
  show on every other surface. Restoring an old flagged version into a live GF recipe is not refused.
- [x] Draft cards carry `gf_risks` (only on `?status=draft`), so the queue shows the count without
  opening each draft (web and iPad).
- [ ] Cook from it for some weeks. That decides what comes after v3 (owner).

Not built: splitting one long paste into several recipes. Paste and library-passage import stay
one recipe at a time.
Checked by hand against the seeded API on :8011: the web queue count and the gate refusing in the
editor, and the iPad queue with its count. The iPad could not open a recipe page on that server,
because SQLite returns dates without a timezone. Postgres sends the offset, so this does not
happen in production. The iPad gate is covered by XCTest, not seen on screen. Playwright not run.

## Skills used and skipped

- Used: `superpowers:writing-plans` (this document), the `verifier` agent (DoD gate, every slice).
- Planned: `impeccable` (slice 4 screens), `archify` (one search-path diagram after slice 3, when the path has two stages), `atlas-remote-exec` (slice 3 Atlas side).
- Skipped: `ponytail` is off by default. `grilling` is the owner's to call; this plan is a good candidate for it. Superpowers brainstorming was skipped, because roadmap-v2 already did that work.

## Verification (each slice)

```bash
cd api && uv run --extra dev pytest && uv run python scripts/dump_fixtures.py --check
cd web && npx vitest run && npx svelte-check && npx playwright test
cd api && uv run python ../shared/features_check.py && uv run python ../shared/design/check.py
```

Add iOS `xcodebuild test` (CLAUDE.md §14) to any slice that touches `ios/`.
