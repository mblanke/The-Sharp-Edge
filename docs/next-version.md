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
| `GET /search` (library), cold query | **6.9–7.4 s** | ≤ 3.5 s | 2x | Needs new work. HEAD still fetches `rag_fetch_k=24`. Direct rag-api time scales with `top_k` (3.3 s at 8, 6.1 s at 20), so the reranker on Atlas is the cost. Deploying HEAD does not fix it. |
| `GET /search`, repeated query | 6.9–7.4 s | ≤ 0.05 s | **>100x** | Needs new work: result cache (slice 1). |
| `GET /search`, cold, first results on screen | 7 s | ≤ 0.7 s | **10x** | Needs an Atlas change: a rerank-off flag on rag-api, so results stream vector-first and reranked results replace them. Outside this repo. |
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

## Slice 1 — Search cache: repeat queries > 100x

**Files:** create `api/app/services/retrieval_cache.py`. Modify `api/app/services/atlas_rag.py`
(`retrieve`, around lines 64–135) and `api/app/config.py`. Test in `api/tests/test_retrieval_cache.py`.

- `RetrievalCache(ttl_s: int, max_entries: int)` with `get(key) -> list[dict] | None` and `put(key, value)`.
  It is in-process, an LRU with a TTL. No Redis: one api container, one household.
- Key: `(normalise(question), keep, tuple(sorted(books or ())), as_passages)`. `normalise` means
  casefold, collapse whitespace and strip trailing `?`.
- Config: `RETRIEVAL_CACHE_TTL_S=21600`, which matches the 6 h `rag-ingest.timer`, and
  `RETRIEVAL_CACHE_MAX=512`. Add both to `.env.example`.
- Do not cache a 502 or an empty result. An Atlas outage must not get pinned for 6 h.
- Tier: a cache entry holds corpus text. It lives only in api memory and is never written to
  disk or exposed on any route. The tier firewall in `llm.py` stays unchanged, because the cached
  chunks go down the same path to the same local model.
- [ ] Tests: hit returns the same list without calling the HTTP mock; expired entry refetches; a 502 is not cached; `"Beurre blanc?"` and `"beurre  blanc"` share a key; different `books` do not share a key; LRU evicts the oldest entry at `max+1`.
- [ ] `cd api && uv run --extra dev pytest tests/test_retrieval_cache.py tests/test_atlas_rag.py tests/test_library_api.py`
- [ ] Commit `perf(api): repeated library searches are answered from memory`.

## Slice 2 — Server-Timing on every route, then decide the web target

- [ ] FastAPI middleware emits `Server-Timing: app;dur=…, rag;dur=…`. A new SvelteKit `web/src/hooks.server.ts` (none exists yet) passes it through and adds `ssr;dur=…`.
- [ ] Take 50 samples each of `/` and `/r/goulash` when Atlas is idle and when it is loaded. Write p50 and p95 into this table.
- [ ] Only then set a web target. If `/recipes` itself is slow under load, that is Atlas contention, not app code; write it down and do not "optimise" it here.

## Slice 3 — First results in under 0.7 s (needs Atlas)

- [ ] Atlas side, in `soadmin/atlas-stack`: rag-api `/retrieve` accepts `rerank: false`. Kanzo task on that project. Atlas changes go through the `atlas-remote-exec` skill, not from here.
- [ ] App side: `/search?stage=fast` and a web/iOS client that shows vector-order results at once, then swaps in the reranked order. The swap uses the `settle` motion verb (`shared/design/motion.json`) so results do not jump.
- [ ] Lower `rag_fetch_k` from 24 to 12. Do this only after the eval harness (`api/evalkit`) shows no recall loss on its query set. Measured: about 2x on cold queries.

## Slice 4 — Reach: 7/18 → 18/18 (roadmap-v2 Phase 2, unchanged)

Use the order roadmap-v2 already gives: the `DataSource` seam with tombstones, then diners,
pantry and batterie, then grams / baker's % / pans / substitutions, then menu structure and
season, then the rest. Screens are designed with the `impeccable` skill against
`docs/design-language.md`. The section is done when `features_check.py --list` prints 18/18,
and an iPad in local notebook mode can add to the pantry, rank recipes by it, clamp a scale
to the largest pot, and warn about shared gear.

## Slice 5 — Content: 26 → 260 recipes (roadmap-v2 Phase 3)

- [ ] Batch paste and photo import on the iPad: a queue screen over `passage_import` / `photo_import`, with every draft reviewed before it is saved (never auto-saved, §6).
- [ ] Every imported draft passes the GF audit before it can go active. The import screen names its warnings, so a GF tag never comes in unchecked.
- [ ] Cook from it for some weeks. That decides what comes after v3.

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
