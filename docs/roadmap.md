# Roadmap — The Sharp Edge as the household kitchen system

## Context

Today the app is a very good calculator and library beside a paper notebook. The owner asked for
something a hundred times bigger. The reframe: **stop being a recipe app and become the
household's kitchen system** — a live, talking, seeing, remembering sous-chef that runs on the
home lab, whose paper notebook is one of its outputs rather than its ceiling.

Decisions already made: Faïence palette everywhere; iOS first, web second; photos in; Live
Activity + widget + Siri. Public read-only mode is out of scope.

Hard constraints (CLAUDE.md): slugs immutable; corpus chunks never reach Anthropic (tier
firewall, unit-tested); any new kitchen arithmetic gets a `shared/fixtures/` case and Swift + TS
ports (§14); local notebook mode keeps working; photos never enter `master.md`, `cards.pdf` or
`.sharpedge`; no owner name, no editorializing in user-facing strings.

## Superseded — 2026-09-18

**The seven pillars below are history; `docs/roadmap-v2.md` is the live plan.** What moved:
the organising idea is no longer "add the next act" but *everything built must reach a cook's
hands, and the app stops guessing where it could observe*. The trigger was measuring the thing
this file assumed: thirteen of seventeen parity-guarded features were on all three surfaces and
**three** were reachable by a cook. The unfinished acts are absorbed there, reordered so that
delivery comes before new capability and measurement before the conductor.

Keep reading this file for the pillar reasoning and the per-act detail, which v2 references
rather than repeats. The status below is accurate as of the day it was written.

## Status — 2026-09-18

The plan below is the original. This section is what is actually true, and it is the part
to trust when the two disagree.

**Foundations: done.** The version service, the kitchen event log with a websocket and SSE
hub, the uploads volume with an image service, the iOS App Group with widget and watch
targets, the iOS design-system pass, the Faïence retint with the first-paint fix and a
Tailwind `@theme`, the design language as a checked file, on-device speech on both clients,
and the spec reconciliation.

**The kitchen arithmetic is now sixteen features, not four.** Each landed as Python plus the
ports it needs, with generated fixtures, in one commit — never as a server-only feature with
ports "to follow": menu structure, menu grammar, pantry, density (grams, baker's percentages,
pan scaling), diner constraints, the pinned gluten audit, the batterie, substitutions, the
season calendar, knives, and the tile seed. `shared/features.toml` records which surface
carries which, and CI fails on a claim that stops being true. Twelve of the sixteen are on all
three surfaces; the four that are not now say why.

**Over HTTP:** menu structure, the pantry with `?rank=pantry`, diners and `?diners=`, grams on
scale plus the baker's formula and pan scaling, cover / cook / step photos, cook history that
knows its version with promote-to-version, the batterie with a scale ceiling and a
cross-contamination check, and substitutions. Migrations 0010–0015.

**The eval loop is a package.** `evalkit` imports no app code, so CI now exercises the
classification, the ratchet, the clustering and the promotion rule against fakes — all of it
was previously gated behind a tailnet — and the same ratchet can be pointed at another corpus
by writing three adapters.

**Shipped since:** the iOS Live Activity for cook timers with lock-screen Pause and +1 min,
App Intents for Siri and Shortcuts (start a timer, open a recipe, add to the list), Handoff
carrying the scale, the step and the running timers in one URL shape all four ways, and the six
motion verbs with the tile and a DEBUG design gallery. On the web: the inline SVG icon set, the
component layer with the same six verbs, the iPad two-column recipe and cook mode, the living
style guide at /admin/design, and the edit page collapsed onto RecipeForm. Plus the menu
composer, the event row and the tasting-menu card; photos, cook history with promote-to-version,
the batterie and substitutions over HTTP; `evalkit`; and `shared/features.toml`.

**In flight:** the iOS Live Activity, App Intents and richer Handoff (Act 1); the web component
layer, iPad two-column layouts and the design gallery (Craft); the menu composer with its
event row and tasting-menu card (Act 4). The web half of the handoff contract
(`web/src/lib/handoff.ts` and `timerStore.adopt`) is already on main and pins the URL shape
both clients must speak.

**Not started:** cook rooms and the conductor (the arithmetic is ready — `orchestrate` is now on
all three surfaces), the kitchen display, the watch app beyond its scaffold, house announcements,
pantry-from-a-photo, the notebook memory, the technique graph, Ask proposing edits, GF
conversion, plan-my-week, dinner-party mode, the notebook map, the commonplace book, sync, the
journal, and the nightly eval dashboard.

**Known, from the adversarial review (2026-09-18).** Fixed: the two GF findings, the slot-category
drift. Outstanding and worth a session: `Ingredient.amount` accepts NaN and Infinity, which
persist and then permanently 500 scale, formula and both exports; `Speech` deactivates the shared
audio session out from under cook mode's recogniser; cook mode subscripts `steps` unguarded so a
zero-step recipe crashes it; `timerStore.adopt` gives a paused handoff `total == left`, which
`isIdle` hides from the tray; migrations 0013 and 0015 declare `created_at` nullable where the
models say NOT NULL; `parity.yml` does not run Playwright and its path filter omits `seed/`; and
eight settings added to `config.py` have no `.env.example` entry.

## Verified starting state

- API head migration `0009_message_feedback`; `RecipeVersion(` built inline at
  `api/app/routers/recipes.py:229,258,287` and `api/app/services/batch_import.py:60`.
- No uploads volume (`docker-compose.yml` has only `pgdata`); Pillow present via `qrcode[pil]`.
- No server-side transient state at all: no WebSocket, SSE only on `/ask`; timers live in
  `web/src/lib/timers.ts` (localStorage) and `ios/.../Features/Cook/TimerCenter.swift`
  (`UserDefaults.standard`, line 60). `/cook-together` is single-device.
- Web: `tokens.css` is washi with Faïence aliases; `app.html:42-43` ignores OS dark on "system";
  no `@theme`; four components; zero `svelte/transition`; emoji as icons; edit page duplicates
  `RecipeForm.svelte`.
- iOS: target 17.0; two targets, no entitlements; Handoff carries only `slug`; 19 fixed font
  sizes; nine default `List`/`Form` screens; voice in `Capture/SpeechRecognizerService.swift`
  and `Cook/CookVoiceControl.swift` (recognition only, no speech output).
- Voice on web: `lib/voice.ts`, `lib/voice-control.ts` (Web Speech recognition only).
- `orchestrate.ts` already computes a multi-recipe timeline client-side (`DEFAULT_STEP_SECONDS`).
- Eval: `harvest_questions.py`, `promote_golden.py`, `test_retrieval_eval.py` coupled to
  `app.db`, `models.chat.Message`, `services.shelf`, `services.coverage`.
- Parity: `test_parity_fixtures.py` `CONSUMED` and `ScalingParityTests.swift` `consumed` reject
  orphan fixtures.

---

## The vision in seven pillars

### I. The kitchen is alive (real-time layer)
One event stream underneath everything. A cook on the iPad, a timer on the phone, a partner
checking the list, the wall display, the watch, the house speakers: all views of the same
state, within a second of each other.
- **Kitchen event log**: `kitchen_event(id, at, kind, payload jsonb, device, actor)` is the
  spine. Timers, cook steps, list ticks, plan changes, pantry changes are events first, tables
  second.
- **Live hub**: FastAPI WebSocket `/api/v1/live` (fallback SSE) fed by Postgres LISTEN/NOTIFY.
  Clients subscribe by topic (`cook:<room>`, `timers`, `list`, `plan`, `kitchen`).
- **Cook rooms**: a real shared cook session. Two people, one meal, steps assignable, one taps
  done and the other's screen advances, timers shared. Multi-recipe rooms use the existing
  `orchestrate.ts` maths moved server-side: a *conductor* says "start the rice now, sauce in
  four minutes" and re-plans when a step runs long.
- **Kitchen display** `/kitchen`: an always-on wall iPad. Clock, tonight's plan, oven and hob
  schedule, running timers as big rings, active cook rooms, pantry alerts, "who's cooking".
  Ambient Faïence tile design; dims after dark.
- **watchOS app**: timers on the wrist with haptic completion, crown to advance steps, "next"
  by voice, ingredient glance. Kitchen-perfect because your hands are wet.
- **The house answers**: timers and "dinner's ready" announced through Home Assistant / HomePod
  (webhook from the hub; Shortcuts automation as the zero-infra fallback). Oven preheat
  reminders scheduled from the step timeline.
- Live Activity, home-screen widget, Siri intents (already decided) are the iOS face of this.

### II. The sous-chef (voice, memory, teaching)
- **Hands-free conversation in cook mode**: recognition already exists; add speech output
  (`AVSpeechSynthesizer` on iOS, Web Speech synthesis on web, both on-device). "How much
  garlic?", "what can I use instead of shallots?", "read the next step" — answered aloud, with
  library citations when the answer came from the shelf. A push-to-talk hardware path (AirPods
  stem) and an opt-in on-device wake phrase on iOS.
- **The notebook remembers**: cook sessions become retrievable memory. At cook start: "last two
  times you made this you halved the salt and it still ran long on step 4." Ask answers "what
  did we change last time?" from history, not the shelf. Stored notes get embedded on Atlas via
  the same rag-ingest (drop a generated `cook-notes.md` per recipe into a `Notebook` folder on
  the NAS; zero embedding code in this app, per §9).
- **Technique graph**: extract techniques from the shelf (emulsion, braise, beurre blanc,
  tempering) into a `technique` table with citations; link recipe steps to techniques; browse
  recipes by technique; "teach me this" opens the pages. This is the library becoming a
  curriculum instead of a search box.
- **Proposals**: Ask returns a structured version diff, reviewed in the editor, never
  auto-saved. GF conversion is a special proposal built from `gf_audit.RULES`, the gf-reference
  card and library citations. A **substitution engine** (`services/substitutions.py`, table +
  fixtures, Swift and TS ports) answers the common swaps instantly and offline; the LLM handles
  the long tail.
- **Every answer grades itself**: evalkit nightly on Atlas, a dashboard in `/admin`, and a
  ratchet that turns thumbs-up into golden questions automatically.

### III. Sight (the camera as an input)
- **Photos everywhere**: cover per recipe, a photo per cook, optional photo per step (the
  owner's own plating, not stock). Covers become the hero of every card, widget and print
  index.
- **Pantry from a photo**: point the phone at the fridge shelf or the pantry; the local vision
  model (already used for photo import) lists what it sees; the user confirms chips; pantry
  updates; "what can I make" refreshes. Receipts work the same way.
- **Plate log**: the finished-dish photo is the cook log's thumbnail; a year later it is the
  journal.

### IV. The table (planning that thinks)
- **Diners and constraints as first-class**: household profiles and guests, each with
  constraints (celiac, vegetarian, allergies). "Dinner for six, two celiac, one vegetarian"
  filters, warns and scales in one move. GF stops being a boolean on a recipe and becomes a
  check against who is eating.
- **Menu composer**: two steps, structure then dishes. **Structure:** you enter the number of
  courses (3, 5, 7, 12…) and the app lays out a service from a course-type vocabulary in
  classical order — amuse-bouche, appetizer, soup, salad, fish, intermezzo/sorbet, main, cheese,
  dessert, mignardises — proposing a default for that N (3 = appetizer · main · dessert; 5 =
  amuse · appetizer · main · salad-or-cheese · dessert; 7 adds soup and fish) which you then
  quantify per type: two appetizers, no soup, add a cheese course, one amuse. The total always
  equals N and the order is enforced; you can also name a slot ("birthday cake" as the dessert).
  **Dishes:** "for eight, two celiac, one vegetarian, in October, mostly make-ahead" → a
  proposed dish per slot with a one-line reason, from the notebook first and the library second
  (a library dish arrives as a reviewable draft via the existing passage import). *Menu grammar*
  sits between the model and the result: progression by slot type (light → rich → sweet),
  portion sizing per slot (an amuse is one bite, a soup at 7 courses is a cup), no protein or
  technique repeated, every course passes every diner's constraints, oven and burner contention
  checked against the batterie, make-ahead ratio and season honoured. Swap any dish and the rest
  re-balances. Output: a tasting-menu card for the table and the input to dinner-party mode.
- **Dinner party mode**: multi-course events with a prep timeline across days ("brine Thursday,
  sauce Friday morning, plate at 19:30"), mise en place list, oven schedule, guest constraints,
  and a printable run sheet. The conductor from Pillar I runs the evening.
- **Plan my week**: one tap. Local model + pantry + season + what was cooked recently + who is
  home which night → a week grid and a merged list. Editable, explainable ("chose goulash:
  beef chuck in the pantry, not cooked in six weeks").
- **Season**: a produce calendar for the owner's region drives suggestions and a "what's good
  now" shelf on Home.
- **Arithmetic that shows off**: baker's percentages view for doughs, weight↔volume via an
  ingredient density table ("give me everything in grams"), pan-size scaling by area. All
  fixture-pinned, all three languages.
- **The batterie (equipment inventory)**: pots, pans, ovens, burners, appliances, tools and
  knives with capacities and dimensions. It makes four other things honest: a **scaling
  ceiling** ("4× needs 9 L, your largest pot is 6 L"), a **conductor that knows one oven and
  four burners**, **"can I make this"** covering equipment as well as pantry (imports flagged
  "needs a stand mixer" before you shop), and **celiac cross-contamination**: equipment marked
  GF-dedicated (toaster, colander, board, wooden spoons) so cook mode warns on the step that
  uses shared gear. Method variants (pressure cooker, sous-vide) become versions gated on owning
  the device; the substitution engine covers equipment too ("no Dutch oven: heavy lidded pot,
  +20 min").
- **Knives, because it is The Sharp Edge**: each knife with steel, edge angle and grind; a
  sharpening and honing log with whetstone grits; "due for sharpening" from cook count since the
  last session; a maintenance page that reads like the rest of the notebook.

### V. The notebook (paper as a first-class object)
- **Notebook map**: a screen showing the physical 184 pages, which recipe sits where, which
  cards are stale because the current version postdates the last print, and the overflow
  section. Per-recipe `card.pdf`, print records, "reprint stale cards" in one click.
- **Commonplace book**: highlights and margin notes on library pages (`SourcePageView` exists)
  that feed retrieval and can be drafted into the notebook. The library becomes something you
  read and annotate, not just query.
- **Share extension on iOS** so a URL in Safari lands as a draft, and a `.sharpedge` bundle that
  carries photos alongside recipes.
- **Sync instead of modes**: local notebook and server converge through an append-only
  version log with last-writer-wins on scalar fields. Local mode stops being an island; a device
  can work offline for a week and reconcile.
- **Journal and year in review**: streaks, most cooked, seasonality, cooks per category, the
  plate photos. Generated as a page and as a printable insert for the back of the notebook.

### VI. Craft (design as identity, not cleanup)
The polish is a product in its own right: the app should feel like a single object made by one
hand, on every surface, in both schemes. Concretely, a **design language named and specified in
`docs/design-language.md`**, and every commit in Acts 1–6 built from it.
- **Faïence, for real.** Blue-and-white tile is the *material*, not just the palette. A
  procedural tile motif (one SVG, two colours, seeded per recipe slug) becomes the placeholder
  hero when there is no photo, the widget background, the Live Activity edge, the print card
  eyebrow, and the loading state. Ochre is the only warm thing on screen and is reserved for
  *change*: a scaled quantity, a running timer, a stale card, a GF warning.
- **Typography as the signature.** Fraunces optical sizes (`opsz` axis) for titles from 12 to
  64 px, Work Sans for reading, Spline Sans Mono for every number. A named type scale (`label,
  body, lead, title, display, cook`) in `@theme` and `Typography.swift`, no arbitrary sizes
  anywhere. Dotted leaders between ingredient and quantity on all surfaces (they already exist
  on web; port to iOS and the widget).
- **A motion vocabulary with six verbs**, shared by web, iOS, watch and the Live Activity:
  `settle` (content arriving: 160 ms fade + 6 px rise), `ripple` (scale change: the ochre flash
  sweeps down the ingredient list with a 20 ms stagger, mono digits roll with `numericText`),
  `advance` (cook step: crossfade + slide in the swipe direction), `ring` (timers: the tile-blue
  arc that drains, turns ochre in the last minute, pulses on done), `slide` (drawers and
  sheets), `lift` (pressable cards). Every verb has a reduced-motion form. Nothing else animates.
- **Sound and touch.** A tiny sound set (timer done, step advance, list tick) recorded once,
  opt-in, played on-device; a haptic vocabulary (`tap, select, success, warning, done`) in
  `Haptics.swift` and, on web, `navigator.vibrate` where available. The watch uses the same five.
- **Photos change the page.** A cover photo tints its recipe page: extract two colours
  on-device (iOS `CIAreaAverage`, web canvas) and use them at low alpha behind the hero and on
  the widget, clamped to stay inside the Faïence contrast rules.
- **Cook mode is cinematic.** One step fills the screen, the current ingredients ride along in a
  bottom strip, step photos crossfade behind the text at 12% opacity, the timer ring sits in the
  corner, and the whole surface goes to evening mode by itself after sunset.
- **Kitchen display is a poster.** `/kitchen` is designed like a printed menu board: tile
  border, the day's plan set in Fraunces display, timers as rings, presence as small avatars.
- **iPad is the primary surface, on both clients.** Breakpoints in the design language:
  phone < 640 px single column; iPad portrait keeps the 680 px column with larger type; iPad
  landscape and Split View ≥ 900 px go two-column on the recipe page (ingredients left, method
  right) and in cook mode (step left, live ingredients right); the kitchen display targets
  1024–1366 px landscape. Pointer hover states everywhere (trackpad and Magic Keyboard),
  keyboard shortcuts (⌘K search, ⌘N new, ←/→/space in cook mode), home-indicator safe areas,
  PWA `orientation: any`, Stage Manager multi-window on the native app, iPad widget families
  and lock-screen Live Activities on iPadOS 17. Every act's acceptance check runs on the iPad
  first.
- **iOS feels native-plus.** `paperList()/paperForm()` on every List/Form,
  `contentTransition(.numericText())` on every number, crossfade on load, redacted skeletons, no
  fixed font sizes, `ContentUnavailableView` everywhere, Stage Manager multi-window (two recipes
  side by side), Dynamic Type through the widget, `.sensoryFeedback` through `Haptics`.
- **Web feels like an app.** A component layer (Button, Chip, Card, Field, Select, Checkbox,
  Skeleton, Drawer, Icon, Ring) with hover, focus and reduced motion; an inline SVG icon set
  drawn on one 24-grid with 1.75 px strokes; Svelte transitions for every verb; `@theme`
  type/space/radius scales; view transitions between recipe → cook → back; the edit page
  collapsed onto `RecipeForm`; the header a 48 px `logo.svg` mark, not a JPEG.
- **Print and screen agree.** `cards.py` uses the same type scale, tile eyebrow and leader
  rules, so a printed card and its screen look like siblings.
- **A living style guide** at `/admin/design` (web) and a DEBUG `DesignGalleryView` (iOS)
  render every component, verb and token, in both schemes, on one page. Playwright screenshots
  the web gallery per PR; a snapshot XCTest does the same for iOS.

### VII. Self-improving (engineering that compounds)
- `evalkit` as a package with a CLI, nightly on Atlas, results in Postgres, an `/admin/evals`
  dashboard with the ratchet history.
- Feature-parity manifest: a YAML of features × platform (web/iOS/watch/local) checked in CI,
  so drift like the 14-vs-23 gluten list cannot recur at the feature level either.
- Spec reconciliation (CLAUDE.md, README, DECISIONS) as a per-phase commit, not a cleanup.

---

## Foundations (land first, one commit each)

**F1 `feat(api): version service`** — `api/app/services/versions.py` (`append_version`,
`apply_recipe_fields`, `current_version`); refactor the four inline sites. Test
`test_versions_service.py`. Done when `grep "RecipeVersion(" api/app/routers/recipes.py` is empty.

**F2 `feat(api): kitchen event log + live hub`** — migration **0010_kitchen_event**
(`kitchen_event(id, at, kind, payload jsonb, device text, actor text)` + index on `(kind, at)`).
`services/events.py` `emit(kind, payload, device)` writes the row and `NOTIFY kitchen, <id>`.
`routers/live.py`: WebSocket `/api/v1/live?topics=` with SSE fallback `/api/v1/live/sse`, a
per-process listener on `LISTEN kitchen` fanning out to subscribers by topic. Bearer token on
connect. Tests with the ASGI websocket client: emit → receive, topic filter, reconnect resume via
`?since=<event id>`. Done when two browser tabs see the same tick within a second.

**F3 `feat(api): uploads volume + image service`** — `config.py` (`uploads_dir`,
`uploads_url_prefix`, `image_max_px`, `thumb_px`); compose volume `uploads:/srv/uploads`;
`StaticFiles` mount at `/api/v1/uploads`; `services/images.py` `store_image` (EXIF-orient,
downscale, JPEG, sha name + thumb, 415/413). Migration **0011_photos**: `recipe.cover_path`,
`cook_session.photo_path`, new `step_photo(recipe_version_id, step_index, path)`.

**F4 `feat(ios): App Group, entitlements, widget + watch targets, shared module`** —
entitlements with `group.com.blanke.thesharpedge`; targets **`TheSharpEdgeWidgets`** (widgetkit
extension) and **`TheSharpEdgeWatch`** (watchOS app, companion) added by hand to `project.pbxproj`
as synchronized groups; shared folder `ios/TheSharpEdgeShared/` (Codable types and constants
only: `AppGroup`, `CookTimerAttributes`, `WidgetSnapshot`, `Route`). `TimerCenter` → App Group
defaults with one-time migration, `TimerCenter.shared`. `Info.plist`: `NSSupportsLiveActivities`,
URL scheme `sharpedge`. Verify with the §14 `xcodebuild test` before opening Xcode; DECISIONS
entry for the pbxproj exception.

**F5 `feat(ios): design-system pass`** — `Haptics.swift`; `paperList()/paperForm()` across the
nine screens; `RecipeSkeleton/ListSkeleton`; remove the 19 fixed font sizes; numericText
transitions on `ScaleStepper`, `MonoQuantity`, countdown; crossfade on detail load; row
transitions; `ContentUnavailableView` sweep; `GhostButtonStyle`; a shared `TimerRing` view (also
used by the Live Activity and watch).

**F6 `feat(web): Faïence tokens, first-paint fix, @theme, cards.py retint`** — rewrite
`tokens.css` to §7 light + dark; temporary reverse aliases then grep-replace and delete;
`app.html` honours `prefers-color-scheme` when no explicit pref; `resolveTheme()` in `prefs.ts`
with a vitest that pins the inline expression; `app.css` `@theme` (colors, fonts,
`--radius-card`, `--radius-chip`, `--text-label`, spacing base); `cards.py` constants to Faïence.
Playwright dark-first-paint spec.

**F7 `docs(design): the design language`** — `docs/design-language.md`: tokens, the six
motion verbs with timings and reduced-motion forms, type scale, tile motif spec, ochre-means-
change rule, haptic and sound vocabulary, icon grid. `shared/design/motion.json` and
`shared/design/type.json` are the machine-readable versions read by `tokens.css`,
`Theme.swift`/`Typography.swift` and the widget, checked by a parity script so a timing cannot
drift between platforms. `shared/design/tile.svg` is the procedural motif (seeded by slug via a
tiny shared hash, fixture-pinned).

**F8 `feat(web): component layer, icons, verbs`** — `lib/components/ui/*` (Button, Chip, Card,
Field, Select, Checkbox, Skeleton, Drawer, Icon, Ring, Tile) and `lib/icons.ts` on a 24-grid;
`lib/motion.ts` exporting the six verbs as Svelte transition functions built from
`motion.json`; migrate layout/home → recipe → cook → shopping/plan → ask/library → settings →
forms; view transitions recipe ↔ cook; edit page onto `RecipeForm`; `/admin/design` gallery
with a Playwright screenshot per scheme. Done when `grep -rn 'style="' web/src/routes | wc -l`
< 20 and no emoji remain in `.svelte`.

**F8b `feat(ios): verbs, Ring, Tile, gallery`** — `DesignSystem/Motion.swift` (the six verbs as
`Animation`/`AnyTransition` from `motion.json`), `TimerRing`, `TileView`, `DesignGalleryView`
(DEBUG) with a snapshot XCTest per scheme; `Haptics` gains `done`; optional sound set in
`Resources/Sounds/` behind a Settings toggle.

**F9 `feat(ios): iOS voice output + web speech synthesis`** — `Support/Speech.swift`
(`AVSpeechSynthesizer`, language from the recipe lens, interrupts on "stop"), `lib/speech.ts`
on web. Used by every voice feature below.

**F10 `docs: reconcile`** — README palette, host-port note in §2, §7 keeps the web toggle
(iOS follows the OS), §4 tree, §6 endpoints appended per phase, DECISIONS for F1/F4/F6.

---

## Acts (each act is shippable; commits are one feature each)

### Act 1 — Alive (Pillar I, iOS-first)
1. `feat(ios): Live Activity for cook timers` — `CookTimerAttributes` (`timerId, slug, title,
   step, stepCount, total`; `ContentState {endAt?, left, fired}`); `TimerActivityBridge` seam in
   `TimerCenter`; lock-screen banner + Dynamic Island with `TimerRing`; `PauseTimerIntent`,
   `ExtendTimerIntent` (`TimerCenter.extend`). Fonts in the extension's `UIAppFonts` with a
   `.monospacedDigit()` fallback.
2. `feat(ios): tonight widget` — `WidgetSnapshot` written by `PlanStore` and `TimerCenter.save()`;
   small/medium/accessory families; deep links via `Route.parse(url:)` in `RootView.onOpenURL`.
3. `feat(ios): App Intents` — `RecipeEntity`/`RecipeQuery`, `OpenRecipeIntent`,
   `StartTimerIntent` (in-process on `TimerCenter.shared`), `AddToShoppingIntent`,
   `SharpEdgeShortcuts` phrases.
4. `feat(api): timers as kitchen events` — `timer.start/pause/extend/done` events; `GET
   /api/v1/timers` (live view); web `timers.ts` and iOS `TimerCenter` publish and subscribe over
   the hub (local mode: no hub, unchanged behaviour). Timers now follow you between devices.
5. `feat(handoff): scale, step and timers travel with the recipe` — `HandoffPayload` in
   `userInfo` and in the web URL (`/r/<slug>/cook?yield=6&step=3&t=…`); `sharpedge://` "Open in
   app" link on web (tailnet is HTTP, no AASA); `TimerCenter.adopt`, `timerStore.adopt`.
6. `feat(cook): cook rooms` — migration **0012_cook_room** (`cook_room(id, created_at,
   recipes jsonb, yields jsonb, status)`, `cook_room_member(room_id, device, name, joined_at)`,
   step state as events `room.step.done {room, slug, step, by}`); `POST /cook-rooms`, `POST
   /cook-rooms/{id}/join` (QR/short code), `POST .../steps/{slug}/{i}/done`; conductor:
   `services/orchestrate.py` (port of `orchestrate.ts`, fixture-pinned) recomputes the timeline
   on every event and emits `room.plan`. Web `/cook-together` becomes the room UI; iOS
   `CookRoomView`. Done when two devices advance the same goulash and both see each other's ticks.
7. `feat(web): /kitchen display` — full-screen route for the wall iPad: clock, tonight, oven and
   hob lanes from the conductor plan, timer rings, room presence, pantry warnings. Subscribes to
   `kitchen` topic; auto-dark after sunset; `?display=1` hides nav; wake lock.
8. `feat(watch): timers and steps on the wrist` — watch target shows `TimerRing`s from the App
   Group snapshot (and the hub when reachable), crown/next advances the phone's cook step through
   `WatchConnectivity`, haptic on done, "next" by voice.
9. `feat(home): announcements` — `services/announce.py` posts `timer.done`/`room.ready` to a
   configurable webhook (`ANNOUNCE_WEBHOOK_URL`, Home Assistant-shaped payload); iOS Shortcuts
   automation as the zero-infra fallback documented in `docs/`.

### Act 2 — Sight (Pillar III)
1. `feat(api): cover, cook and step photos` — `POST/DELETE /recipes/{slug}/cover`, `POST
   /recipes/{slug}/sessions/{id}/photo`, `PUT /recipes/{slug}/steps/{i}/photo` (per current
   version). Exports ignore photos.
2. `feat(ios): PhotosPicker everywhere` — `DataSource` upload methods (extract a `multipart`
   helper from `parsePhoto`); `LocalDataSource` stores under `Notebook/photos/` with
   `LocalRecipe.coverFile`/`stepPhotos` decoding to defaults; hero on detail, thumbs in the
   sidebar and widget; step photos in cook mode.
3. `feat(web): photos` — `RecipeForm` cover field via a `?/cover` action; hero and home thumbs;
   cook log photo with `capture="environment"`; service worker caches `*.thumb.jpg` only.
4. `feat(pantry): pantry from a photo` — `POST /pantry/from-photo` runs the local vision model
   (reuse `photo_import.parse_photo`'s client) with a "list groceries as one per line" prompt →
   candidate names → `normalise_name` chips the user confirms. Receipt path shares it.

### Act 3 — The sous-chef (Pillar II)
1. `feat(api): cook history timeline + promote` — migration **0013_session_version**
   (`recipe_version_id`, `promoted_version_id`); `POST /recipes/{slug}/sessions/{id}/promote` via
   `append_version`, label `from cook YYYY-MM-DD`, 409 if promoted or empty.
2. `feat(ios)/(web): timeline on the recipe page, log-a-cook sheet with photo, promote`.
3. `feat(memory): the notebook remembers` — `services/memory.py` renders each recipe's sessions
   to `cook-notes/<slug>.md` in a `Notebook` folder on the NAS share (`MEMORY_EXPORT_DIR`) so
   Atlas's `rag-ingest.timer` embeds it; `/ask` with `scope.recipe_slug` retrieves with
   `source_folder=Notebook` first and puts "last time" ahead of the shelf; cook mode's first
   screen shows the last two cooks' notes. Tier: owner-authored → public tier, but stays
   `RouterProvider` anyway (boring). DECISIONS entry.
4. `feat(voice): talk to the sous-chef mid-cook` — cook mode gets a conversational loop:
   recognition → `/ask` scoped to the recipe → `Speech` reads the answer; "how much X" answered
   locally from the scaled ingredient list without a model round trip; iOS push-to-talk on the
   AirPods stem; opt-in on-device wake phrase using `SFSpeechRecognizer` on iOS only.
5. `feat(api): substitution engine` — `services/substitutions.py` table (ingredient → options
   with ratio, GF flag, note) with `shared/fixtures/substitutions.lookup.json`, Swift and TS
   ports; used by voice, Ask (as context) and the editor ("swap" menu on an ingredient row).
6. `feat(api): proposals` — migration **0014_message_proposal**; `AskScope.propose_edits`;
   `schemas/proposal.py` `VersionProposal` with a `difflib` diff and `gf_risks`;
   `services/proposals.py` `PROPOSAL_INSTRUCTION` + `extract_proposal`; SSE `proposal` event;
   `GET /conversations/{id}/messages/{mid}/proposal`. Tier test: proposal messages with corpus
   chunks raise `TierViolation` on `AnthropicProvider`.
7. `feat(api): make this gluten-free` — `POST /recipes/{slug}/convert/gf` in
   `services/gf_convert.py`: `scan_ingredients` (400 if clean) → gf-reference lines (extract
   `_gf_guard`'s read into `services/gf_context.py`, `/ask` prompt bytes asserted unchanged) +
   substitution table + up to 6 library retrievals → one local-model call → `extract_proposal` →
   post-check sets `gf`. Saves nothing.
8. `feat(ios)/(web): proposals land in the editor` — diff card in Ask, "Review in editor",
   editor prefilled with label and `GFRiskBanner`; "Make this gluten-free" on the recipe page.
9. `feat(library): technique graph` — migration **0015_technique** (`technique(id, name, slug,
   summary, citations jsonb)`, `recipe_technique(recipe_id, technique_id, step_index)`);
   `scripts/extract_techniques.py` (local model over shelf chunk headings, review-first into a
   draft list); `GET /techniques`, `/techniques/{slug}` with recipes and pages; step chips in
   cook mode ("emulsion ▸ teach me") open the pages; Library gets a Techniques tab.

### Act 4 — The table (Pillar IV)
1. `feat(api): diners and constraints` — migration **0016_diner** (`diner(id, name, constraints
   jsonb)`, `meal_plan.diners jsonb`); `services/constraints.py` evaluates a recipe against a
   set of constraints (celiac uses `gf` + `gf_audit`; vegetarian/allergen via ingredient rules
   with fixtures); `GET /recipes?diners=` returns per-recipe verdicts.
2. `feat(pantry): pantry + what can I make` — migration **0017_pantry**; router `/pantry`;
   `services/pantry.py` `missing_ingredients` (fixture-pinned, Swift + TS ports); `GET
   /recipes?rank=pantry`; iOS `PantryView` (works in local mode), web `/pantry`, home toggle.
3. `feat(plan): plan my week` — `POST /plan/suggest {week, diners, nights_home}` → local model
   with pantry, season, recency, constraints → a week grid with one-line reasons; accept per
   slot; merged list. Season table `services/season.py` (region from `SEASON_REGION` env).
4. `feat(menu): menu structure` — `services/menu_structure.py`, pure and fixture-pinned
   with Swift + TS ports (local mode gets it): `COURSE_TYPES` in service order (`amuse,
   appetizer, soup, salad, fish, intermezzo, main, cheese, dessert, mignardises`) with per-type
   portion class and defaults; `default_structure(n) -> [slot]` (3 → appetizer·main·dessert;
   4 → +soup-or-salad; 5 → amuse·appetizer·main·salad/cheese·dessert; 7 → +soup +fish; 9+ →
   +intermezzo +cheese +mignardises; beyond that repeats appetizers/fish before mains);
   `validate(slots) -> [issue]` (count equals N, service order, at most one main unless N ≥ 9,
   dessert last unless mignardises); `portion_for(type, n)` (an amuse is one bite; soup at 7
   courses is a cup) feeding scaling per slot. Schema `MenuStructure {n, slots: [{type,
   label?, portion}]}`; `GET /menus/structure?n=5` returns the default; the client edits counts
   per type through steppers and the server re-validates on compose. Migration **0018_event**
   (`event(id, title, at, occasion, structure jsonb, courses jsonb, diners jsonb,
   menu_proposal jsonb)`). Web `/menu/new` step one and iOS `MenuStructureView`: an N
   stepper, then one row per course type with a count stepper and a live service-order strip
   that re-flows as counts change (the `ripple` verb), named slots inline ("birthday cake").
5. `feat(menu): menu composer` — `POST /menus/compose {occasion, structure, diners: [ids],
   date, make_ahead: "mostly", adventurousness, from: ["notebook", "library"]}` →
   `MenuProposal {courses: [{slot, recipe_slug | library_draft, reason, portion, make_ahead,
   oven, burners}], warnings}`. Two layers, model second: `services/menu_grammar.py` is pure
   and fixture-pinned (`progression(slots)`, `no_repeat(protein|technique)`,
   `constraints_pass(diners)`, `contention(courses, equipment)`, `make_ahead_ratio`,
   `season_ok`, `portion_scale(slot, diners)`) with Swift + TS ports; the local model
   (`RouterProvider`) proposes candidates per slot from notebook cards + library retrieval
   (`atlas_rag.retrieve` with slot type, occasion and constraints in the query), the grammar
   rejects or re-ranks, and the model writes one line of reason per course. A library dish
   arrives through `passage_import.passage_to_draft` as a draft to review, never auto-saved.
   `POST /menus/{id}/swap {slot}` re-balances the rest; `POST /menus/{id}/structure` re-runs
   compose keeping dishes whose slot type survived. Web `/menu/new` step two and iOS
   `MenuComposerView`: result as a tasting-menu card in Fraunces with swap buttons; printable
   menu card via `cards.py` for the table.
6. `feat(event): dinner party mode` — builds on the event row: prep timeline across days from
   step timers + a `prep_ahead_hours` field on steps (editor gets it); mise en place list merged
   across courses; oven schedule from the batterie; run sheet PDF via `cards.py` primitives; the
   conductor runs the evening in a cook room; guests' constraints shown per course.
7. `feat(arith): baker's percentages, density conversions, pan scaling` —
   `services/density.py` table + `to_weight`/`to_volume`, `bakers_percent(ingredients)`,
   `pan_factor(from, to)`; three fixture files; Swift + TS ports; "everything in grams" toggle on
   the recipe page; formula view for `category` Baking.
8. `feat(equipment): the batterie` — migration **0022_equipment** (`equipment(id, kind
   pot|pan|oven|burner|appliance|tool|knife, name, capacity_ml, width_mm, depth_mm, count,
   gf_dedicated bool, notes)`, `recipe_version.equipment jsonb` = `[{kind, name?, min_capacity_ml?,
   step_index?}]`, editable in both editors). `services/equipment.py`: `scale_ceiling(recipe,
   equipment) -> {max_factor, limiting}` (largest vessel vs total scaled volume, using the
   density table), `missing_equipment(version, inventory)`, `cross_contamination(version,
   inventory) -> [{step_index, item}]` for GF cooks; fixture-pinned, Swift + TS ports so local
   mode honours the ceiling. `GET/POST/DELETE /equipment`; `GET /recipes?rank=pantry` gains
   `missing_equipment`; the conductor reads oven/burner counts from the inventory; the scale
   stepper clamps to `max_factor` with the limiting vessel named in the bar; cook mode shows a
   GF warning chip on steps that use shared gear when a celiac diner is present. Import
   pipelines (`import_url`, `photo_import`, `passage_import`) extract equipment mentions into
   the draft. iOS `EquipmentView` (local mode included), web `/equipment`.
9. `feat(knives): the sharp edge` — migration **0023_knife** (`knife(id, equipment_id fk,
   steel, edge_angle, grind, length_mm)`, `knife_session(id, knife_id, at, kind
   sharpen|hone|strop, grits jsonb, notes)`); `services/knives.py` `due_for_sharpening(knife,
   sessions, cooks_since)` (fixture-pinned); `GET /knives`, `POST /knives/{id}/sessions`;
   "due" nudge on Home and in the widget; a maintenance page on web and iOS styled like a
   notebook reference card, plus an optional printable card via `cards.py`.

### Act 5 — The notebook (Pillar V)
1. `feat(print): per-recipe card, print records, stale chip` — migration **0019_print_record**;
   `recipe_card_pdf` split out of `build_card_pages`; `GET /recipes/{slug}/card.pdf` (records
   `card` on download, DECISIONS), `POST /recipes/{slug}/printed`; `RecipeFull.printed`,
   `card_stale`; AirPrint on iOS, proxy route on web.
2. `feat(notebook): notebook map` — `/notebook` route and iOS `NotebookMapView`: the 184 pages
   from `PAGE_ALLOCATION` and `notebook_page`, stale cards highlighted, "reprint stale" builds a
   combined PDF, overflow section tracked.
3. `feat(library): commonplace book` — migration **0020_annotation_note** (`library_note(id,
   source_path, page, quote, note, created_at)`); highlight on `SourcePageView` and the web book
   page; notes rendered to `Notebook/library-notes.md` for Atlas ingestion (same path as memory);
   "draft into notebook" already exists for passages.
4. `feat(ios): share extension` — target `TheSharpEdgeShare` posting the URL to
   `/import/batch` (server) or queuing it in the App Group for local mode.
5. `feat(sync): local notebook converges with the server` — append-only version log per recipe
   is already the model; add `device_id` + `origin_version_id` to `recipe_version`, a `POST
   /sync {since, changes}` endpoint, `LocalStore` keeps an outbox; conflicts resolve by appending
   both versions (the switcher shows them). Modes become "primary server" with offline-first
   everywhere. DECISIONS entry; the biggest single risk in the plan, sequenced last.
6. `feat(journal): year in the kitchen` — `GET /journal?year=` aggregates sessions, photos,
   categories, streaks; a page on web and iOS and a printable insert via `cards.py`.

### Act 6 — Self-improving (Pillar VII)
1. `feat(eval): evalkit package + CLI` — `api/evalkit/` with `Shelf`/`Retriever`/`MessageSource`
   protocols, adapters in `app/eval_adapters.py`, `evalkit harvest|promote|ratchet`; scripts
   become wrappers; tests against fakes.
2. `feat(eval): nightly on Atlas + dashboard` — migration **0021_eval_run**; a systemd timer on
   Atlas runs `evalkit ratchet --record`; `/admin/evals` shows hit rate over time and the
   questions that moved.
3. `ci: feature-parity manifest` — `shared/features.yml` (feature × web/ios/watch/local) checked
   by a script in `parity.yml`; every Act commit updates it.

---

## Migration ledger

`0010_kitchen_event` · `0011_photos` · `0012_cook_room` · `0013_session_version` ·
`0014_message_proposal` · `0015_technique` · `0016_diner` · `0017_pantry` · `0018_event` ·
`0019_print_record` · `0020_annotation_note` · `0021_eval_run` · `0022_equipment` · `0023_knife` (+ sync columns in Act 5.5)

## Order of work

Foundations F1–F10 → Act 1 (1–9) → Act 2 → Act 3 → Act 4 → Act 5 → Act 6. Web component work
(F8) can run in parallel with Act 1 since Act 1 is iOS-heavy. Sync (Act 5.5) is deliberately
last.

## Cross-cutting guards

- **Local notebook mode:** every new `DataSource` method ships `LocalDataSource` and
  `SampleDataSource` implementations in the same commit; server-only features throw
  `APIError.localOnly` and hide. Pantry, history, photos, widgets, intents, handoff, watch timers,
  substitutions and arithmetic all work locally. A `LocalNotebookTests` case decodes a
  schemaVersion-1 notebook.
- **Tier firewall:** proposals, GF conversion, memory, techniques and week planning all go
  through `RouterProvider`; `test_llm_tier.py` gains a case per feature that carries chunks.
- **GPU contention (§9):** no batch embedding here, ever. Memory and commonplace notes are
  written as markdown for Atlas's own timer to embed. Technique extraction is a reviewed script,
  run by hand, on `cluster`.
- **Slugs:** never minted or renamed by any feature; proposals and conversions are versions.
- **Parity:** new arithmetic = `pantry`, `orchestrate`, `substitutions`, `constraints`, `menu_structure`, `menu_grammar`, `equipment`, `knives`,
  `density`, `bakers_percent`, `pan_factor`. Each gets a fixture file, `CONSUMED` entries, and
  Swift + TS ports before its UI ships. `normalise_name` untouched.
- **pbxproj:** hand-edited for widget, watch and share targets; `xcodebuild test` from the CLI
  before Xcode touches it.
- **Photos:** never in `master.md`, `cards.pdf` (except the journal insert, which is a separate
  export), or `.sharpedge` text transfer; the photo bundle is a separate, explicit export.
- **Backups:** `uploads` volume documented beside `pgdata` in `docs/atlas-runbook.md`.

## Verification

- API: `cd api && uv run --extra dev pytest`; `python api/scripts/dump_fixtures.py --check`.
- Web: `cd web && npx vitest run && npx svelte-check && npx playwright test`.
- iOS: the §14 `xcodebuild test` command; Live Activity, widget, Siri, watch and AirPods
  push-to-talk verified on real devices via `release.sh`/TestFlight.
- Kitchen acceptance, one line per act: **Alive** = two people cook goulash in one room from
  iPad and phone, timers on the lock screen and the watch, the wall display shows the evening,
  the house says "goulash is ready". **Sight** = a cover shot on the phone is on the iPad, the
  widget and the web offline; a fridge photo fills the pantry. **Sous-chef** = "what did we
  change last time" is answered from history, "what can I use instead of shallots" is answered
  aloud with a page cited, and a GF conversion of spaghetti-sauce lands as v2 through the editor.
  **Table** = "dinner for six, two celiac" filters and scales; "seven courses" lays out a service you reshape to two appetizers and no soup, then "birthday for eight, two celiac" fills every slot with a dish that passes every constraint and re-balances on a swap; "plan my week" fills the grid with
  reasons; a dough shows baker's percentages. **Notebook** = the notebook map shows stale cards
  and reprints them; a week offline reconciles without losing a version. **Self-improving** =
  `evalkit ratchet` runs nightly and the dashboard shows the trend.
