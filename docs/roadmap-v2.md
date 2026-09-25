# The Sharp Edge — fix what's broken

## Context

This plan replaces the eight-stage v2 roadmap. That plan was not wrong, but one pass of
deliberate defect-hunting changed what the evidence supports.

Stage 0 was scoped as a tidy-up before the real work. It found, in a codebase written with
unusual care:

| | |
|---|---|
| A **live fail-unsafe gluten bug** | One cleared term cleared the whole ingredient line. Four recipes in the actual notebook scanned clean that should not have — every one the soy-sauce trap §1 names by name. |
| The iPad **never showed a gluten warning at all** | `GlutenAudit` ran eighteen rules and reached no view, on the surface §14 says is the one a cook acts on. |
| Non-finite amounts | Python 500s both whole-notebook exports; Swift **traps**; TypeScript renders a *plausible wrong quantity*. |
| Cook mode crashed | on a zero-step recipe. |
| Dictation cut off spoken steps | three uncoordinated owners of one audio session. |
| QR codes encoded an unreachable port | printed cards no phone could open. |
| Twelve e2e specs | had never run in CI. |
| No backup script | at all, let alone a tested restore. |

That is not a normal defect density. It is what a carefully written codebase looks like when
almost nobody has used it. 26 recipes, one household, 17 arithmetic modules on three surfaces,
and — measured — **six of seventeen features reachable by a cook**.

Two further facts set the order of what follows:

1. **The worst bug was not found by looking for bugs.** It fell out of a workflow aimed at
   something else. The safety path has never been attacked on purpose.
2. **There is a second, unreconciled gluten list.** `shopping.py` holds `GLUTEN_WATCH` —
   substring terms with no rules, no reasons and no cleared list — that has never been compared
   against `gf_audit.RULES`. The two disagree. Nobody has decided which is right.

So: three phases, in order, and a short list of things deliberately abandoned.

---

## Phase 1 — Attack the gluten path

*The one place where being wrong is not an annoyance. Days, not weeks.*

**Scope: gluten only.** Celiac is the constraint §1 calls load-bearing, the one with a real person
behind it, and the one where we already have evidence of a fail-unsafe bug. The other eight
constraints in `constraints.py` are out — not because being wrong there is fine, but because
nothing today points at them and the substitutions self-audit already swept them once.

**Outcome: properties enforced in CI, not just fixes.** The bug we caught was found by luck, in a
workflow aimed at something else. The point of this phase is that the next one of its shape goes
red on its own.

### The three laws

Each becomes a test, in the three places the parity contract already reaches, so a port cannot
drift away from them.

1. **Adding text must never remove a risk.** `scan(name) ⊆ scan(name + suffix)` for any suffix
   carrying no cleared term. This is exactly the law the clearing bug broke, stated so it cannot
   break again quietly.
2. **"Nothing checked" is not "nothing found."** Today an empty ingredient list and a clean
   recipe both return `[]`. A screen cannot tell "eighteen rules ran over eleven rows" from
   "nothing ran". The result gains that distinction, and the UI says *what it checked*, never
   the word **safe**.
3. **No model output may lower a risk.** A transcription or translation path may *raise* a risk
   and may never clear one. The repo already asserts the analogous rule for the tier firewall in
   `test_llm_tier.py`; this is the same shape, for the constraint where being wrong costs more.

### The two lists

`gf_audit.RULES` and `shopping.GLUTEN_WATCH` disagree and neither derives from the other. A
shopping list being *more* pessimistic than a recipe page is defensible — you are standing in
front of the jar — but it has to be a written decision rather than an accident. The reconciliation
produces one authoritative list plus, if a divergence survives, a stated reason per term and a
test that fails on any *new* divergence.

### And the one that cannot fire

`cross_contamination` is computed on every recipe read and rendered nowhere — and it turns out it
could not have fired anyway: `recipe_version.equipment` is empty on every seeded recipe and
**neither client can decode the field at all**. Making it real needs the model change, an editor,
and a seed backfill. All three, or the warning is theatre.

### What it actually found — 2026-09-19

The three laws are enforced. Fourteen commits. Everything below was live.

| | |
|---|---|
| **The rules were English only** | The app captures in en/fr/de/ro. Sojasauce, Weizenmehl, Gerste, Paniermehl, Bier, sauce soja, farine de blé, orge, chapelure, sos de soia, făină de grâu — every one scanned clean. The notebook already holds a German recipe and a Romanian one. |
| **One cleared term cleared the whole line** | "all-purpose flour, plus corn flour for dusting" → `[]`. Four recipes in the real notebook, every one the soy-sauce trap §1 names. |
| **An invisible beside a space broke every two-word rule** | The *earlier* invisible fix only handled single words. `"soy<ZWSP> sauce"` → `"soy  sauce"` → no match. |
| **The shopping list didn't know the rules** | panko, flour, barley, beer, couscous, seitan, shoyu carried no flag in the one place you hold the package. |
| **The equipment data erased itself** | `RecipeUpdate.equipment` defaulted to `[]` where `gf` defaults to `None`, so any edit from either client wiped the only input cross-contamination has. |
| **Both editors were silent** | Web gated its warning on the GF box being *already ticked*; iOS ran no audit at all; web cook mode had none either. |
| **Imports dropped what they computed** | Batch URL import computed `gf_risks` and discarded them; photo import never scanned. |
| **`warn` meant two opposite things** | "Marked GF but contains soy sauce" scored the same as "nobody ticked the box". Now `swap`, shaped as the instruction — the rule's own `why` already named the product to reach for. |
| **A `noscale` recipe left the sweep silently** | Reported as `reference` now. |
| **The card and the code had diverged** | Grill grates, serving utensils, coleslaw dressing and BBQ sauce were named by the owner's own reference card and known to no list. |

**Then an adversarial sweep found twelve more**, and the two worst were things the fixes above
had created or left:

| | |
|---|---|
| **The safety annotation was the suppressor** | `CLEARED` was one substring test run *before* the rules, so `"not GF"`, `"need a GF sub"`, `"nicht glutenfrei"` all silenced the warning. `evaluate` then returned `ok` and `scanned()` — added hours earlier to distinguish "nothing ran" from "nothing found" — affirmatively certified it. |
| **The splitter spoke English** | So the headline clearing fix was **still live** in the other three languages: `"Mehl und Reismehl"` was one clause. Teaching the rules a language and not the splitter is not a finished fix. |
| **The rules knew "flour" and not "bread"** | `bread`, `pasta`, `noodles`, `pastry`, `croutons`, `roux`, `crackers`, `pita`, `bulgur` — and `soya sauce` and `Worcester sauce`, the Commonwealth names. |
| **A hyphen, and an invisible inside a word** | `soy-sauce` and `bar<ZWSP>ley` both scanned clean. Same ambiguity, same answer: read both ways. |
| **Seven format characters, of 170** | `U+180E` hid soy sauce outright. |
| **The printed card asserted GF and explained nothing** | On the surface that outlives the software. |
| **Five screens lost or crashed on what they were given** | Printing hid every ingredient row; a repeated ingredient name crashed cook mode; restore and promote dropped the equipment; `/cook-together` and iOS version history scanned nothing. |
| **Three readers saw less than the scanner** | The note was never rendered; the English lens mapped the current version onto an older one; `.sharpedge` import kept the local GF flag over incoming ingredients. |

Three things are worth carrying forward past this phase:

1. **The fixtures passed green over four real divergences.** The Swift shopping port, the
   multilingual rules, the `swap` severity flowing into the menu grammar, and the invisible-space
   case. A table of well-formed single cases proves the implementations agree, not that the rule
   is right — which is why the generated property tests earn more than their count suggests.
2. **Three regex engines disagree on non-ASCII.** JavaScript's `\b` and `\w` are ASCII-only; ICU's
   are not. That is the second time this exact shape has hidden gluten. The rules are ASCII and
   the text is folded, rather than seven regexes three engines happen to agree on.
3. **I shipped four false claims into the reachability manifest** in the commit whose purpose was
   to stop false claims, because my grep searched `Features/` for a word-boundary module name.
   A checked claim is only as good as the check.
4. **Every fix in this phase needed a second pass, and the second pass was found by a machine
   attacking the first.** The clearing fix left three languages broken. The invisible fix was the
   fourth in a series, each one a hand-written enumeration of something Unicode already defines.
   `scanned()` was built to stop a silence reading as reassurance and immediately certified the
   worst bug in the phase. None of that is an argument against the fixes; it is an argument that
   **a safety path needs an adversary, not a reviewer** — and that the highest-defect code in any
   session is the code written in that session.

### Three more sweeps — 2026-09-19 to 09-22

Fourteen more commits. The first sweep's 29 confirmed findings were worked through in
full; two further sweeps followed, and every one of them found something.

| | |
|---|---|
| **A plain space is not a separator** | The clause fix only ever reached phrasings containing a comma, "or", "plus" or "and". A name and its note were joined with a space, so the row was one clause: 14/14 realistic notes on all-purpose flour and 8/8 on soy sauce scanned clean, `evaluate` said `ok`, and `scanned()` certified it. Same defect one field over, in parentheticals. |
| **`tamarind` cleared every rule beside it** | `tamari` was a bare substring, and tamarind sits next to soy sauce in exactly the recipes that use it. |
| **A cook writes "500 g rigatoni"** | The pasta rule named eight shapes. Thirty-four were silent on every surface at once, including the printed card's "· GF" over durum wheat. |
| **An invisible letter** | Hangul fillers are category *Lo*. ICU and Python treat them as word characters and JavaScript does not, so the server and the iPad said clean and the browser warned. The definition is `Default_Ignorable_Code_Point` now, with the clients' native answers proving Python's transcribed table. |
| **A gluten-free ingredient list is not a gluten-free dish** | The audit read rows and never the method. Then the method scan was wired into two screens, and fifteen consumers kept reading rows alone — including `constraints.evaluate`, so every diner check and menu card answered `ok` for a celiac on a flour-dredged braise. |
| **Paper claimed what nobody checked** | "Cooked for: Celiac" came from the guest list alone; the recipe card printed its warning last, where overflow took it first. |
| **The ports were wrong and green** | `qualifies()` was rewritten in Python and neither client got it, because the commit added no fixture case that *fails on the old logic*. A fuzz measured 670 divergences in 6000 rows. |

What the three sweeps together say, beyond the individual fixes:

5. **The highest-defect code in the session is the code written in the session, and the
   ratio is not close.** Of the five findings in the final sweep, five were mine, all from
   the same day. Of the four in the one before, three were. A fix to a safety path should
   be assumed defective until something has attacked it.
6. **A fixture is not documentation of a fix; it is the only thing that makes the fix
   travel.** The generator ports vocabulary and cannot port logic. A case that describes
   new behaviour rather than distinguishing it leaves two surfaces green and wrong, in the
   path §1 calls load-bearing. Written into `shared/fixtures/README.md`.
7. **Enumerations are fine when they fail safe, and only then.** The same shape appeared
   four times — invisible characters, pasta shapes, the filler list, the shop tier. The
   question is never "is this list complete" but "what happens to a cook when it is not".
   `qualifies` was inverted for exactly this reason: a missing filler word costs a warning
   somebody dismisses, where a missing food cost the warning entirely.

### The fourth sweep — 2026-09-24

Ten agents, one skeptic per finder, 1.6M tokens, twenty-one minutes: thirty-six findings
confirmed, seven refuted as by design. Every one of the thirty-six is fixed, fixture-pinned
with a case that fails on the old logic (28 of the new cases fail on the old TypeScript
with the new vocabulary), ported, and green on all three surfaces.

| | |
|---|---|
| **A claim cleared the whole clause it sat in** | "Add soy sauce to the gluten-free marinade": the joiner list had "with" and not "to". A claim now clears only what it stands beside, and a joiner the splitter does not know is a word that is not filler. |
| **The fold did not end in ASCII** | œ, æ, ø, ı and every letter of another script survived NFKD, and three engines disagreed about the boundary beside them. Folded, or a question mark — which is doubt. |
| **Every dash but one** | U+2011, U+2010, the en and em dashes and the minus each hid every multi-word term on all three ports. |
| **The other three languages, again** | Nineteen German compounds, sixteen Romanian article forms, seventeen French spellings — and the cleared product's `\w*` letting Buchweizen*brot* go whole. |
| **Doubt stopped at the name** | "gluten-free soy sauce" with "check the label" in the note cleared itself. |
| **Six silences** | Nothing to check read as ok; a step renumbered around a blank; a celiac guest skipped; the assistant's answer never read; a paraphrase saved clean on the iPad; a merged shopping line dropping its flag. |

Three things this sweep adds to the list the earlier ones left:

8. **An enumeration that fails unsafe is a finding even when its list is complete today.**
   The joiner list, the bracket glyphs, the product-word `\w*`, the household filter: each
   was correct for every case anyone had written down, and each was the next missing
   entry away from silence. The fix each time was to invert the question so that the
   unknown case is the reported one.
9. **The porter is code and needs the same attack.** Its Swift splice ended at the first
   `]`, and the first rule to carry a character class put thirty-one rules inside its
   own term, twice. A vocabulary generator that can corrupt a port is a fourth surface.
10. **The client that cannot be attacked directly is the one to worry about.** The Swift
    port was checked by building it standalone; the finding that mattered most for local
    notebook mode (the translate response nobody decoded) was found by reading, not
    running. Phase 2's iOS reachability work will need the simulator in the sweep.

**Status: Phase 1 is not closed — one criterion left.**

- ✅ **The two lists have one written answer.** `SHOP_ONLY` lives beside the rules, every
  divergence is declared, and the recipe page names the shop-tier rows rather than
  printing "nothing found" over them.
- ✅ **Cross-contamination fires on a real recipe** (2026-09-22), on the web. `/table`
  names the diners, `/kitchen` records the gear with a GF-only toggle, and the recipe page
  renders the server's shared-gear check for the household's celiac members. An e2e test
  walks all five links on the seeded Thai cucumber salad's step-2 colander and watches the
  warning stop when the colander is marked GF-only. The iPad cannot do any of this yet —
  that is Phase 2, and `features.toml` says so.
- ❌ **An adversarial pass has not yet come back empty.** Four ran; all four found
  things. Every finding from all four is fixed. What is missing is a clean run, not a
  known defect.

---

## Phase 2 — Make what exists reachable

*This is fixing a defect, not building a feature. Eleven features pass CI and no cook can use
one of them — the same disease as the iPad's silent gluten audit, which happened to be the one
that was load-bearing.*

The remaining cost is UI over code that is already written, ported three times, fixture-pinned
and correct. Acceptance is one line: `features_check --list` prints **17/17 reachable**, up from
6/17.

**Free first, because it is already paid for.** `POST /scale` already returns `grams`,
`grams_display` and a scale `ceiling` on every request, and *neither client decodes them* —
`web/src/lib/api.ts:56` predates the fields and discards `ceiling` at `:73`;
`ios/.../Models/Scaling.swift:49` omits all three from its `CodingKeys` while `Density.gramsDisplay`
sits ported and unused beside it. "Everything in grams" is computed and thrown away on the wire.

**Then the ordering constraint that shapes everything else: the tables are empty.** Pantry,
equipment and diners have no write path from any UI, so `?rank=pantry`, `?diners=`, `/ceiling`
and `/equipment-check` all return empty *today even if called*. Every editor must ship before
the feature that reads it, or each screen renders a blank answer and looks broken.

The order that follows from that is by how many consumers each empty table unblocks:

1. **The seam** — the `DataSource` protocol grows (≈32 methods, not the ~16 first scoped), each
   with API + Local + Sample + Caching implementations in the same commit. `LocalStore` gains
   pantry, equipment, diner and session files. **Tombstones (`removedAt`) from the first commit** —
   a physical delete is unmergeable, and it is the one thing here that is genuinely painful to
   undo later.
2. **Diners** — unblocks four consumers, including the celiac gate on cross-contamination.
3. **Pantry, then the batterie** — each editor immediately followed by its consumer.
4. **Grams, the baker's formula, pan scaling, substitutions** — no stored data at all, so
   independent of the bootstrapping problem and parallelisable.
5. **Menu structure and grammar, season** — season needs no route: it is a pure calendar whose
   answer cannot differ between client and server.
6. **The rest** — orchestration on iOS, cook history, the QR card.

**Navigation is decided, not grown:** both clients gain named sections — Cook · Kitchen · Table ·
Library — rather than one flat list that fifteen destinations would overflow.

**Knives is cuttable and pre-declared so.** It is the only gap needing a migration, a model and a
router — a vertical slice, not a tail item. Ending at 16/17 with one honest written gap is a
better outcome than a rushed table.

---

## Phase 3 — Fill it, then cook from it

*Every defect found in Stage 0 was reachable by a person using the app for a week. Nobody found
them because nobody was using it.*

- **Bulk import.** `import_url`, `photo_import` and `passage_import` all exist and have never run
  at volume. The physical notebook is 184 pages and the app knows its page allocation. Getting
  from 26 recipes to something worth living in is days of work, not weeks — and it is the input
  every ranking, menu, pantry and season feature is starved of.
- **Then cook from it, on the iPad, for a few weeks.** That is the backlog generator. It is also
  the only thing that makes Phase 2's measured-time work (deferred) meaningful later: `tempo`
  needs roughly three cooks per recipe before it can say anything.

No new code is planned here on purpose. What comes out of it decides what is next.

---

## Verification

Run after every commit; the whole set before each phase closes.

```bash
cd api && uv run --extra dev pytest && python scripts/dump_fixtures.py --check
cd web && npx vitest run && npx svelte-check && npx playwright test
DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer xcodebuild test \
  -project ios/TheSharpEdge.xcodeproj -scheme TheSharpEdge \
  -destination 'platform=iOS Simulator,name=iPad Pro 11-inch (M5)'
python shared/features_check.py && python shared/design/check.py
```

Current baseline, all green at `HEAD`: API 1420 · web 538 · iOS 258 · Playwright 54 ·
features 6/17 reachable.

**Phase 1 closes when** an adversarial pass over the gluten path finds nothing new, the two lists
have one written answer, and cross-contamination can fire on a real recipe.
**Phase 2 closes when** `features_check --list` prints 17/17 (or 16/17 with knives' gap written
down), and an iPad in local notebook mode — no server — can add to the pantry, rank recipes by
it, clamp a scale to the largest pot it owns, and warn about shared gear.
**Phase 3 has no exit criterion.** That is the point.

---

## Deliberately abandoned

Named here so the decision is visible rather than silent.

- The menu composer, cook rooms, the kitchen display, the label scanner, sync, the technique
  curriculum, the journal and the bound book.
- The 10x arc's later movements. Its first movement — laws over the safety path — is Phase 1
  and survives; the rest is good thinking aimed at an app with more use than this one has.

The honest accounting: most of these could not work yet anyway. The menu composer cannot fill a
seven-course menu from 26 recipes; measured cook times need dozens of dinners before they say
anything.
