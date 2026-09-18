# The Sharp Edge v2 — everything built reaches a cook's hands

## Context

Two things are wrong, and the second one is bigger than the first.

**The app declares where it should observe.** "30 minutes" is whatever the author typed. "Start
the rice now" is `DEFAULT_STEP_SECONDS = 180`, a constant somebody made up, guarded by three ports
and a fixture file. "You have flour" is a pantry row with no expiry and a date nothing reads.
Worst of all, `cook_session.started_at` is the *page-mount timestamp* — a cook who opened the page
and answered the door has logged a longer cook. That is not an absent measurement, it is a number
that looks measured and isn't.

**And most of what has been built cannot be reached by a cook.** Grepping every consumer of every
parity-guarded module:

| | reachable from a view |
|---|---|
| iOS: Pantry, Equipment, Knives, Season, MenuStructure, MenuGrammar, Substitutions, Density, Orchestrate | **0 each** |
| Web: eleven of sixteen features | no route |
| `kitchen_event` + WS + SSE | no subscriber |
| `?rank=pantry`, `/equipment-check`, `/formula`, `/pan-scale`, `/sessions`, `/menus` | no client |
| `knives.py` | no table at all |

Eleven of sixteen parity-guarded features exist on all three surfaces, are fixture-pinned, pass
CI — and no cook can use one of them.

The sharpest instance is the repo's own rule turning on itself. `shared/features.toml` records
which surface "carries" which feature, and `features_check.py` fails when a claim stops being
true — but `carries` is checked as `path.exists()` (`shared/features_check.py:67`). Twelve of
sixteen green, CI passing, and **the iPad warns nobody about hidden gluten**, on the surface §14
calls load-bearing. `features.toml` is itself a declaration that has never been measured.

So, two layers:

> **Everything built must reach a cook's hands. "Shipped" means a cook can act on it, not that a
> file exists and a fixture is green.**
>
> **And the app stops guessing where it could observe.**

They compose, and the composition sets the order: the buried capabilities stay boring until they
have something real to say, and measurement is what makes them real. A pantry screen is a shopping
list until it knows the cream has been open four days. A conductor is a toy until it knows the
braise takes 2h40, not 3 × 180 s.

Scope agreed: all four directions at once, no ceiling. Celiac work ships private — **no public
App Store release**. Label data from Open Food Facts (ODbL) plus a hand-maintained override table.
This supersedes the unfinished Acts in `docs/roadmap.md`.

---

## Stage 0 — Ground truth *(in progress)*

*You cannot measure on a broken instrument.*

**Safety** — a load-bearing warning no surface renders is the same as not having one.
- ✅ **iOS renders hidden gluten** — recipe detail and cook mode. *(pending in this stage)*
- ✅ **Cross-contamination becomes visible** — computed at `api/app/routers/recipes.py:518`,
  rendered nowhere. Only when a celiac diner is present, per the existing DECISIONS rule.

**Correctness**
- ✅ **Finite, non-negative amounts.** `1e999` is *valid RFC-8259 JSON*, so this arrives from any
  compliant client. Python raised (one bad row hid every recipe in both exports), Swift **trapped**
  on `Int(Double.nan)`, TypeScript rendered `"0"` for a NaN cup — a plausible wrong quantity, the
  only one of the three a cook could act on. Bounded `Amount` type at the schema; a `?` guard
  inside `format_amount` and `to_grams` in all three ports; fixtures for negative and (string-
  encoded, because JSON has no NaN) non-finite values.
- ✅ **Zero-step cook mode** — one `currentStep` accessor; `canCook` gates all six routes in.
- **One audio-session owner** — three today; the recognizer clobbers the category and deactivates
  unconditionally, and `CookModeView.swift:399` exists only to undo it, racing it.
- **Migration nullability** — `0013`, `0015`, `0016` declare `created_at` nullable against NOT NULL
  models. Backfill, then `SET NOT NULL`; must land before any new migration.
- **`timerStore.adopt`** — `total == left` makes `isIdle` hide a paused handoff. No production
  caller yet, so fix it before the receiving end is built. Carry `total` in the payload.

**Guards**
- **`features_check.py` grows teeth.** `features.toml` gains `web_route` / `ios_view` per feature,
  and the checker fails on arithmetic with no named surface unless a written `surface_gap` says
  why. The first run writes down eleven honest gaps — that is Stage 1's backlog, in the repo's own
  file, enforced by the repo's own CI.
- `.env.example` — the eight missing settings plus a drift test. Resolve `BASE_URL` first
  (`config.py:8` says 3000, `.env.example:9` says 3010; one is stale).
- `parity.yml` — add itself to the `pull_request` filter (a PR editing CI cannot run CI today),
  add `shared/features.toml` + `features_check.py` to both filters, add `seed/`, and run the
  twelve Playwright specs that have never executed.
- **A restore drill**, not a documented backup: restore `pgdata` + `uploads` into a scratch stack
  and assert a known recipe and its cover photo come back.

---

## Stage 1 — Delivery

*The largest stage in the plan. Almost no new arithmetic — every module below is already written,
ported three times and fixture-pinned. What is missing is a screen.*

**Scope agreed: all fourteen gaps, both clients, no ceiling.** `features_check --list` must end at
**17/17 reachable**, with no `surface_gap` left except `merge-key`'s, which is infrastructure and
has no screen of its own by nature.

**Local mode owns its state.** `LocalStore` today holds recipe JSON files and nothing else. It
gains pantry, equipment, diner and session files beside them, so an iPad with no server can still
answer "what can I make", clamp a scale to the largest pot it owns, and warn a celiac about shared
gear. This is also the decision Stage 7 inherits: every one of those files is append-friendly and
carries `(device_id, created_at, id)` from the first commit, so sync is later a transport problem
and not a semantics one.

**The surface is darker than the manifest shows.** Counted route by route: **~41 endpoints have no
UI caller on either client**, and seven routers are entirely dark — `/pantry`, `/equipment`,
`/diners`, `/substitutions`, `/menus`, `/events` and `/live`. The photo routes from Act 2 landed
server-side and never got a client either: cover, cook-session and step photos are all
unreachable, as is `/recipes/{slug}/qr` (iOS builds the URL; no view renders it).

**Two already-built things are being thrown away, which is cheaper to fix than anything else here:**
- **`POST /scale` already returns `grams`, `grams_display` and `ceiling`, and neither client decodes
  them.** Web's `ScaledIngredient` (`web/src/lib/api.ts:56`) predates the fields and `scaleRecipe`
  discards `ceiling` outright (`:73`); Swift's `ScaleResponse` (`ios/TheSharpEdge/Models/Scaling.swift:49`)
  omits all three from its `CodingKeys`, while `Density.gramsDisplay` sits ported and unused beside
  it. "Everything in grams" and the scale ceiling are both implemented, computed on every request,
  and thrown away on the wire. This is the cheapest work in the stage and it lands in 1a.
- The same under-decode on `CookSession` — the web type omits `photo_url`, `version` and
  `promoted_version`, so even the one session route it calls is half-read.

**The ordering constraint that shapes the whole stage: the tables are empty.** Pantry, equipment
and diners have no write path from any UI, so `?rank=pantry`, `?diners=`, `/ceiling` and
`/equipment-check` all return empty or null *today even if called*. The editors have to precede the
features that consume them — and `cross_contamination` is populated **only** when `?diners=` names
a celiac, by deliberate design, so the diner editor gates the GF warning that Stage 0 deferred.

**Two gaps need a backend before a screen is even possible**, so Stage 1 absorbs work the earlier
draft had parked in Stage 6:
- **knives** has fixtures on three surfaces and *no model, migration or router at all*.
  `knives.status(knife, sessions, today, cooks_since_sharpen)` takes plain dicts, so it needs
  `knife` + `knife_session` tables and a router. `cooks_since_sharpen` comes from the existing
  `cook_session` count since the last sharpening — available today, no dependency on Stage 2.
- **season** has no HTTP route at all. `GET /season?month=&region=` over the existing
  `whats_good`/`score`, which today only `menu_compose` calls internally.

### 1a — The seam, and the grams already paid for *(no new screens)*
`DataSource` grows ~16 methods, each landing with **API + Local + Sample + Caching implementations
in the same commit** — never server-first. `LocalStore` gains its non-recipe stores, a
`schemaVersion` bump, and a `LocalNotebookTests` case per new file. **And both clients start
decoding `ScaleResponse` fully**, which turns on grams and the ceiling with no new endpoint.

### 1b — Who is eating *(load-bearing, §1; gates 1c)*
Diner editors on both clients; `?diners=` and `?constraints=` on the list; the per-recipe verdict
on the recipe page. This comes first among the editors because nothing downstream works without
rows in the table — and **cross-contamination, deferred out of Stage 0, renders only once a celiac
diner exists to ask about.**

### 1c — What the kitchen has
Pantry editor, then the first client for `?rank=pantry`; the batterie, then the scale stepper
clamped to `ceiling.max_factor` naming the limiting vessel, missing gear on a ranked card, and the
GF cross-contamination chip on the step that uses shared gear. **Editor before consumer, in that
order, or every screen renders an empty answer and looks broken.**

### 1d — Arithmetic that shows off
The grams toggle and the baker's formula view (both now just rendering what 1a decodes), pan
scaling, and a swap menu on every ingredient row.

### 1e — The table
`/menu/new` two-step on web and `MenuStructureView` + `MenuComposerView` on iOS; the event row and
its tasting-menu card; `GET /season` — a new route — and a "what's good now" shelf on Home.

### 1f — The rest
Orchestration on iOS (the iPad cannot plan two dishes onto one plating time at all today); the
tile motif on iOS; the photo routes from Act 2 that never got a client — cover, cook and step; the
local shopping-merge and ingredient-parsing paths that make capture and list-building work offline;
knives end to end.

### Navigation, decided rather than grown
Both clients gain named sections rather than one flat list — roughly **Cook** (recipes, plan,
cook-together), **Kitchen** (pantry, the batterie, knives), **Table** (diners, menus) and
**Library** (library, ask). iOS extends the `Section` its sidebar already uses for "Tools"; the web
header's six chips become a grouped two-row nav. New shortcuts must avoid
⌘, ⌘⇧P ⌘⇧L ⌘N ⌘F ⌘← ⌘→, which are taken.

**Also here, because it is the same class of defect:** `docs/design-language.md`'s "Owed" list
still names the two-column recipe layout, the regular type scale, `orientation: any` and ⌘N —
all four shipped. A spec that lies about what is built is the same problem as a manifest that
lies about reachability.

### The shape of one closed gap

Every screen follows the same path; these are the seams that already exist, not new ones.

**iOS — seven files, then four registration points.** `Networking/DataSource.swift` (35 methods
today, four conformers, no default implementations, so a new method breaks all four at compile
time — that is the design) → `Endpoints.swift` → `APIClient.swift` (`run(request(…, authed:),
as:)`) → `LocalDataSource.swift` → `CachingDataSource.swift` (one-line passthrough unless it truly
caches) → `SampleDataSource.swift` (`private static var` state running *the same Domain code*) →
`LocalStore.swift` if it persists. Then `Features/<Name>/<Name>Store.swift` +`<Name>View.swift`,
and registration in **four** places — the `SidebarRoute` case, its `storageKey` + `init?(storageKey:)`
(skip this and per-window restoration and the UI-test hook break silently), the `detailView` switch,
and a `navRow` in `SidebarView`. No `pbxproj` edit: the project uses synchronized file groups.

Three rules worth stating because they are easy to get wrong:
- **A read with a sane empty answer returns it; only an impossible action throws `localOnly`.**
  `translation(_:lang:)` returns `available: false` rather than throwing. Decide per method.
- A server-only screen needs **both** the throw *and* a sidebar gate — `config.hasLibrary` is the
  precedent, and its comment says why: "a greyed-out row advertises it".
- `Route` (shared, deep links) already reserves a `pantry` case that resolves to the shopping list
  at `RootView.apply(_:)`. That line is what a real pantry screen changes.

**Web — three files, then four gates.** `lib/api.ts` (server-only; every function takes `fetchFn`
first; reads `throw error(404|502)`, writes `throw new ApiError(problemDetail(res), status)`) →
`+page.server.ts` (`load` + `actions`, a local `guarded`, `fail(status >= 500 ? 502 : status)`) →
`+page.svelte` (`use:enhance` with a `pending` flag and a `notify` toast; `form?.message` in a
`Card tone="warning"`). Then `navLinks` in `+layout.svelte`, any new glyph in `lib/icons.ts`
(`icons.test.ts` fails on an unknown `Icon name`), a branch in `service-worker.ts`'s `offlinePage()`
so the offline fallback names the page, and an e2e spec.

**The `/api` proxy forwards no token.** Anything browser-initiated that needs one gets its own
`+server.ts`, modelled on `routes/book/+server.ts`. Everything else goes through a form action.

**Two things the stage will strain, worth deciding rather than discovering:** the iOS sidebar's
flat "Tools" section and the web's six nav chips both run out of room at this many screens — one
of them needs grouping. And ⌘, ⌘⇧P ⌘⇧L ⌘N ⌘F ⌘← ⌘→ are taken already.

### One addition beyond the fourteen, flagged so you can strike it
The **photo routes from Act 2 have no client either** — cover, cook-session and step photos are all
server-side and unreachable, as is `/recipes/{slug}/qr`. They are not parity features, so
`features_check` says nothing about them and closing them is scope you did not explicitly ask for.
I have put them in 1f because they are the same disease. Say the word and they move to a later
stage.

**Acceptance:** `features_check --list` prints 17/17 reachable. On an iPad in local notebook mode,
with no server: add a jar to the pantry, see what you can make, be told 4× needs a bigger pot than
you own, and get a gluten warning on the step that uses the shared colander.

**Verification for the stage:** `cd api && uv run --extra dev pytest` · `python api/scripts/dump_fixtures.py --check`
· `cd web && npx vitest run && npx svelte-check && npx playwright test` · the §14 `xcodebuild test`
on an iPad simulator · `python shared/features_check.py` (must print 17/17) · `python shared/design/check.py`.
Every sub-stage's acceptance runs on the iPad first, and on an iPad in **local notebook mode**
second — that is the surface these ports were written for and the one that has never exercised them.

---

## Stage 2 — The cook that happened

**Migration `0018_cook_step`** — `(session_id, step_index, seconds, timer_seconds,
timer_ran_seconds, skipped, device, created_at)`, unique on `(session_id, step_index)`; plus
`cook_session.step_count` and `source`.

- **The client owns an append-only local mark log** — written on step change only (~15 writes a
  cook), one POST at the end. Events (`cook.step`) are *advisory presence signals*, deliberately
  lossy, never the source of the numbers. Local mode writes `sessions/<slug>.json` and emits
  nothing.
- **`started_at` becomes the first mark**, not the mount. The misleading number goes away.
- **iOS logs a cook session for the first time** — today `CookModeView.swift:303` just dismisses.
- **Failure capture** — an outcome (`good · ran long · too salty · flat · split · failed`).
- **`services/tempo.py`** — pure, fixture-pinned, three surfaces. Median of the last N cooks per
  step, `min_samples=3`, **clamped to [0.25×, 4×] of declared-or-default** so an iPad left on a
  step overnight cannot poison a plan, and only where the step count matches.
- **`step_durations` gains `observed`.** Precedence **`timer_seconds` > `observed` > default** — a
  measurement beats the *guess*, never the *instruction*. `timed` is untouched; a new `estimate:
  "timer" | "measured" | "default"` is what lets the timeline say "≈14 min, from your last 5
  cooks" instead of "estimated at 3 minutes". Take this fixture churn **now**, while `orchestrate`
  has one production consumer, not in Stage 5 when it has four. Delete the dead `start_offsets`.
- **"Stated 30 min · your median 1 h 12 (5 cooks)"** on the recipe page — the spine made visible in
  one line.
- **The notebook remembers** — sessions rendered to `cook-notes/<slug>.md` on the NAS for Atlas's
  own timer (§9: no embedding code here, ever).

---

## Stage 3 — The label that was scanned

**Migrations `0019_product`, `0020_pantry_perishable`.**

- **`services/labels.py` — pure, fixture-pinned, three surfaces, and no LLM anywhere in the verdict
  path.** A hallucinated "safe" is the worst failure this app can have; a pure function is the only
  kind §14 can pin and the iPad can answer offline. Precedence: **override > `gf_audit` rules over
  the ingredients text > `unknown`**. Absence is never a pass.
- **`off_product`** — a *column projection* of the OFF dump filtered by country (~1–2 GB, btree on
  barcode, GIN on a generated tsvector). **Nothing goes into pgvector.** Imported by a CLI on a
  systemd timer, outside the API process, mirroring `rag-ingest.timer` — §9's letter is about
  embeddings, but its spirit is "no heavy batch work from this app on the shared box." Fetch-through
  on a miss, cached permanently.
- **`gf_override`** — the hand-maintained layer that always wins, with `source` and `checked_at`
  shown to the cook, and an admin queue for overrides that have aged.
- **`recipe.gf` stays.** It is the owner's claim about their own recipe and a legitimate input. The
  cook is shown **the worst of three sources with its reason named**: the claim, the rules, the
  scanned label. Measurement without demolishing a working contract.
- **Pantry perishability** — `opened_at`, `best_before`, `location`, `location_at`, `source`,
  `barcode`, and **`last_seen_at`**, which is the important one: bumped whenever the item is
  *confirmed*, it is staleness, and it merges across devices by `max()`. **No `quantity` field** —
  a quantity nobody updates is a second declaration sitting beside the first. **Never auto-remove**;
  a past item is a prompt, not a deletion. `rank_recipes` is untouched; `use_it_up` sits beside it
  with its own fixture.
- **ODbL:** share-alike triggers on redistributing a derived database, which the deferred public
  read-only mode (§2) would be. DECISIONS entry so that is decided on purpose later.

---

## Stage 4 — The paper that was printed

**Migration `0021_print_record`** — append-only. A card is stale when
`recipe_version.created_at > max(print_record.printed_at)`: a *derived* fact, not a flag anyone has
to remember to clear. The spine applied to paper, and the gentlest rehearsal for Stage 6's merges.

`recipe_card_pdf` split out of `build_card_pages`; the notebook map over the 184 pages; "reprint
stale" as one button; the commonplace book; the journal and the bound year book. Photos stay out of
`master.md`, the default `cards.pdf` and `.sharpedge` — the journal insert is a separate route, never
a flag on the existing export.

---

## Stage 5 — The kitchen that is alive

*Three sub-phases, because the hub has never had a single subscriber.*

- **5a — one writer, many readers.** Timer tray and `/kitchen` wall display subscribe over SSE;
  `TimerCenter` publishes. A dropped event is invisible here. **Run it a week before 5b** — debugging
  reconnection while two people cook dinner is the worst possible first test of a transport.
- **5b — rooms** (`0022_cook_room`). **Extend `/cook-together`, don't rebuild it**: keep the route,
  the `?slugs=` contract and the client-side `orchestrate` render (it is the declared reference
  implementation); add `?room=XXXX` beside it. What is genuinely new is membership, the short-code
  join, `room.step.done`, and the subscription.
- **5c — the conductor and dinner party** (`0023_prep`). The conductor is **not a new algorithm**:
  it is `orchestrate(recipes, observed=tempo_medians)` re-run with actual elapsed seconds
  substituted for finished steps. The prep timeline is the same function on a day-scale clock with
  `prep_ahead_hours` as the offset floor — which is what `orchestrate.py`'s own docstring already
  says it is for.
- Plus the watch beyond its scaffold, and `services/announce.py`.

---

## Stage 6 — Teaching, and the name

Knives get a table, a sharpening log, "due for the stones", and a maintenance card. The technique
graph scoped to **knife cuts first** — bounded, public-domain, independent of the copyrighted shelf.
Guest cook mode: hand the iPad to someone who doesn't live here.

## Stage 7 — Sync, and self-improving

`device_id` + `origin_version_id`, `POST /sync`, an outbox in `LocalStore`; conflicts append both
versions. evalkit nightly with `/admin/evals`.

**The constraint that makes this a transport problem instead of a semantics problem, held from
Stage 2 onward:** every new device-local write is append-only and carries `(device_id, created_at,
id)`. No mutable scalar two devices can both change. Pantry's `last_seen_at` is the single
exception and merges by `max()`, which cannot conflict.

---

## Cross-cutting guards

- **§14 parity:** `tempo`, `labels`, `perishable` and any change to `orchestrate`, `scaling`,
  `pantry`, `gf_audit`, `equipment` ship Python + Swift + TS with regenerated fixtures **in the same
  commit**. `features.toml` now also claims a *reachable surface*.
- **§9 tier firewall:** nothing in Stages 2–4 calls a model at all. GF conversion, memory, week
  planning and techniques go through `RouterProvider`; `test_llm_tier.py` gains a case each.
- **§5 slugs** never minted or renamed; products key on barcode.
- **§1:** no owner name, no editorializing, and the app never renders "safe" — only *no known risk
  found*, naming what it checked and when.
- **Local notebook mode:** every new `DataSource` method ships Local + Sample twins in its commit.
- **pbxproj:** one target change per commit, `xcodebuild test` from the CLI before Xcode opens it.
- **Naming hazard:** `models/event.py` (a dinner) and `models/events.py` (a timer tick) are one
  character apart and Stage 5 puts both in the same files. Don't rename — migrations reference the
  tables — but alias locally and flag it in review.

## Migration ledger

`0017_created_at_notnull` · `0018_cook_step` · `0019_product` · `0020_pantry_perishable` ·
`0021_print_record` · `0022_cook_room` · `0023_prep` · `0024_sync` (+ knives/technique in Stage 6)

## Verification

- API `uv run --extra dev pytest` · `dump_fixtures.py --check` · Web `vitest && svelte-check &&
  playwright` · iOS the §14 `xcodebuild test` on an iPad simulator · `features_check.py` ·
  `design/check.py`
- Every stage's acceptance line runs on the iPad first. TestFlight at the end of each stage that
  touches iOS.

## Order of work

0 → 1 → 2 → 3 → 4 → 5 → 6 → 7. Stages 3, 4 and 6 are independent of each other and can be
reordered; 2 must precede 5; 7 is last because Stages 2–4 each add a class of device-local write,
and sync designed before they exist gets designed twice.
