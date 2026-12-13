# The design language

What every surface of The Sharp Edge is built from: the web app, the iPad and iPhone
app, the widget and Live Activity, the kitchen display, and the printed cards. The
palette is CLAUDE.md §7 ("C · Faïence"); this document is the rest. The parts a build
can check live in `shared/design/` (`type.json`, `motion.json`, `tile.svg`) and
`shared/design/check.py` holds the web implementation to them in CI.

The iPad on the counter is the primary surface — the PWA and the native app both.
Phone layouts derive from it, not the other way round.

## Material

Faïence is blue-and-white kitchen tile. The ground is cool porcelain (`--paper`); a card
is the glaze (`--card`); rules and dashed dividers are the grout (`--line`); the blue
draws structure — `--primary` for section rules and labels, `--primary-deep` for filled
buttons and the current nav pill, `--ink-accent` for blue text such as quantities and
links. A faint grain sits over the paper at 35 % in both schemes.

Ochre (`--accent`) is reserved for **change**:

- a quantity in the moment it is rescaled (the `ripple` flash),
- a running timer's arc in its last minute, and "done",
- a card that is stale or unreachable (offline, server not answering),
- a GF warning — `gf?` on an ingredient, the hidden-gluten banner,
- the focus ring.

Ochre never decorates. Ochre text on porcelain is 5.1:1; that is why the accent is
darker than a decorative ochre. Nothing else on screen is warm.

## Tokens

| Token | Light | Dark | Role |
|---|---|---|---|
| `--paper` | `#F2F3F5` | `#101319` | page ground |
| `--card` | `#FBFCFD` | `#171B22` | cards, inputs, sheets |
| `--line` | `#DCDEE3` | `#2A2F39` | borders, rules, leaders |
| `--ink` | `#14161C` | `#E6E9EE` | text |
| `--faint` | `#5F6570` | `#98A0AD` | secondary text |
| `--primary` | `#1F4A8F` | `#7BA6E2` | section rules, eyebrow labels, GF badge fill |
| `--primary-deep` | `#14315F` | `#2F5F9E` | **fill** — filled buttons, current nav pill |
| `--ink-accent` | `#14315F` | `#8FB6EE` | **text** — quantities, links, outline-button text |
| `--off-white` | `#F7F8FA` | `#E6E9EE` | text on a `--primary-deep` fill |
| `--accent` | `#8A5E17` | `#D9A441` | change (above) |
| `--accent-wash` | `#F4EFE6` | `#2A2113` | quiet ochre panel behind `--accent` text |
| `--btn-ghost` | `rgba(255,255,255,.14)` | same | translucent chip on a `--primary-deep` fill |
| `--btn-outline` | `rgba(255,255,255,.4)` | same | outline on a `--primary-deep` fill |
| `--scrim` | `rgba(20,22,28,.35)` | `rgba(0,0,0,.55)` | behind a sheet or drawer |

Rules:

- `--primary-deep` is a fill and carries `--off-white` text. `--ink-accent` is that same
  blue used as text. They are identical in light and diverge in dark, so a `color:` never
  uses `--primary-deep` and a `background:` never uses `--ink-accent`.
- `--btn-ghost` and `--btn-outline` only ever sit on a `--primary-deep` fill.
- No colour literal outside `tokens.css`. The one exception is the service worker's
  offline page, which cannot load the stylesheet and carries the same values inline.
- Both schemes follow the OS. The web app additionally stores a choice (system /
  daylight / evening kitchen) and paints it before first paint; iOS follows the OS only.
- Tailwind utilities map one-to-one to the tokens (`bg-paper`, `text-ink-accent`,
  `border-line`, `rounded-chip`, `text-label`…), declared in `app.css` `@theme`.

## Type

| Role | Family | Weight | Notes |
|---|---|---|---|
| display | Fraunces | 650 | `opsz` axis follows the size (`font-optical-sizing: auto`); titles and headings |
| body | Work Sans | 400 / 600 | everything that is read |
| mono | Spline Sans Mono | 500 | **every number** — quantities, counts, times, page numbers — and every label |

Numbers are always mono. A proportional digit anywhere in the app is a bug. A quantity
renders in `--ink-accent`; "to taste" is an em dash and never scales.

The scale, compact width (`shared/design/type.json`, `app.css` `@theme`):

| Name | Size | Line height | Letter-spacing | Family |
|---|---|---|---|---|
| `label` | 11 px | 1.3 | 0.12 em, uppercase | mono |
| `body` | 15 px | 1.55 | — | body |
| `lead` | 17 px | 1.5 | — | body |
| `title` | 22 px | 1.25 | — | display |
| `display` | clamp(24 px, 5.6 vw, 32 px) | 1.15 | — | display |
| `cook` | clamp(22 px, 4.6 vw, 34 px) | 1.3 | — | body |

Regular width (a window 744 px and wider — an iPad read at arm's length) raises `body`
to 16 px, `lead` to 18 px and `title` to 24 px; `label`, `display` and `cook` are
unchanged. iOS scales every role with Dynamic Type, capped at accessibility 3.

Dotted leaders: a list row is `amount · leader · name`. The amount is mono and
right-aligned in its column; the leader is `1px dotted var(--line)`, at least 12 px wide,
0.6 rem from its neighbours, raised 4 px to sit on the baseline. The recipe page, the cook
ingredients panel, the shopping list, the widget and the print card all use the same
leader.

## Motion

Six verbs (`shared/design/motion.json`). Each has a reduced-motion form and the
implementation carries a `/* verb:name */` marker where the duration lives.

| Verb | Use | Timing | Reduced |
|---|---|---|---|
| `settle` | a page, sheet or card's content arriving | 160 ms ease-out, fade from 0 and a 6 px rise | appears in place |
| `ripple` | quantities after a yield change | an ochre flash sweeps the list top to bottom, 20 ms stagger, 450 ms per item; the digits roll to the new value | the flash stays, no sweep, no roll |
| `advance` | next or previous step in cook mode | 220 ms ease-out crossfade with a 24 px slide in the swipe direction | 120 ms crossfade |
| `ring` | a running timer | the arc drains on the wall clock; ochre in the last 60 s; one 600 ms ease-in-out pulse on done | arc steps once a second; done is a colour change and the chime |
| `slide` | a sheet or drawer | 260 ms, `cubic-bezier(0.2, 0.8, 0.2, 1)`, behind the scrim | appears in place |
| `lift` | press or hover on any pressable surface | 120 ms ease, 2 px rise and `0 3px 10px rgba(20,22,28,.08)` | the border darkens instead |

Nothing else animates. No hover colour fades, no bouncing, no parallax, no spinner where
a skeleton will do. The only other movement is a loading skeleton's shimmer and the
streaming caret in Ask — states, not transitions.

## Touch and sound

Every pressable surface is at least 44 × 44 px and gets `lift`. A control a cook reaches
for with a wet hand — stepper, timer, tick, next step — is larger.

Haptics (iOS; Android through `navigator.vibrate`; silence on iOS Safari):

| Name | System | When |
|---|---|---|
| `tap` | impact, light | stepper ±, a chip, a nav pill |
| `select` | selection changed | version switcher, unit lens, ticking a line |
| `success` | notification success | saved, list sent, cook recorded |
| `warning` | notification warning | GF flag raised, leaving with unsaved changes |
| `done` | notification success, then impact heavy | a timer finishing, with the chime |

Sounds are a set of three, each switchable in Settings: `timer-done` (on by default),
`step-advance` (off), `list-tick` (off). No other sound. A sound never replaces the
visual: the timer's arc and the ochre are the signal; the chime is for the cook whose
back is turned.

## Icons

A 24 px grid, 1.75 px strokes, round caps and joins, drawn in `currentColor`. No fills
except the GF badge. Inside a chip the icon is set at 20 px. The glyphs in use today
(☾ ☀ ⚙ ✕ ↑ ✎) are text and stay until the set exists; new icons follow this grid.

## Photos

A recipe photo is 3:2, `object-fit: cover`, `--radius-card` corners. A cover tint is two
colours extracted from the photo (dominant and secondary), laid over `--card` as a
diagonal wash at no more than 8 % alpha each, clamped so `--ink` on the result keeps
4.5:1 (WCAG AA); if it does not at 8 %, drop to 4 %, then none. Text is never tinted.

A recipe without a photo gets the Faïence tile (`shared/design/tile.svg`) in one of four
variants — rotation 0° or 45°, scale 1 or 1.5 — chosen by `tileSeed(slug)` (FNV-1a
32-bit over the slug's UTF-8 bytes, `web/src/lib/tile.ts`, pinned by
`shared/fixtures/tile.tileSeed.json`), so the same recipe wears the same tile on every
device. The tile is drawn in `currentColor`: `--primary` in light, `--ink-accent` in dark.

## Surfaces and widths

The app is iPad-first. Breakpoints are by window width, not by device, so Split View,
Slide Over and Stage Manager windows get the layout their width earns.

| Width | Where | Layout |
|---|---|---|
| < 640 px | phone; Slide Over | single column, compact type; cook mode fills the screen |
| 640–743 px | phone landscape; narrow Split View | single column, compact type |
| 744–899 px | iPad portrait (mini 744, Air 820, 11" 834); half Split View | single 680 px column, **regular** type |
| ≥ 900 px | iPad landscape, 13" portrait (1024), two-thirds Split View, Stage Manager | shell widens to 960 px; **recipe page in two columns** — ingredients left, method right, notes below; **cook mode in two columns** — the step left, live scaled ingredients right; **shopping list in two columns**, an aisle never split |
| 1024–1366 px landscape | `/kitchen` — the counter display | no nav; the current step, the running timers and the shopping list at `cook` size |

Rules for every width:

- **Pointer.** Hover is real on an iPad with a trackpad or Magic Keyboard: every pressable
  surface has a hover state (`lift`), guarded by `@media (hover: hover)` so touch never
  gets a stuck hover.
- **Keyboard.** ⌘K search from anywhere; ⌘N new recipe; ← → and space move between steps
  in cook mode; T starts or pauses the step timer; I opens the ingredients; Esc exits;
  ⌘Z undoes a stray step; `g` then a letter jumps between sections; `?` opens the full
  list as a sheet on any page. The list also lives in Settings → Keyboard.
- **Safe area.** `viewport-fit=cover`; the shell pads by `env(safe-area-inset-*)`; the
  timer tray and toasts sit above the home indicator.
- **PWA.** `display: standalone`, `orientation: any` — the iPad in its stand is in either
  orientation, and Stage Manager resizes freely, so nothing has a fixed height.
- **Multi-window.** Two windows of the app can be open on one iPad (a recipe beside the
  list); state that must agree between them — timers, ticks, theme — lives in storage
  and is read on focus, not held in a component.

Implemented today: the shell widens at 900 px (`.shell` / `.column` in `tokens.css`);
the theme follows the OS; ⌘K, the cook-mode keys and the safe-area padding. Owed: the
two-column recipe and cook layouts, the regular type media query, hover states beyond
`lift`, ⌘N, `orientation: any` in the manifest, and `/kitchen`.

## Surfaces

The same scale names and the same leaders everywhere; only the sizes and what is shown
differ.

| Surface | Shows | Type |
|---|---|---|
| Recipe (web, iOS) | title, meta, GF, stepper, ingredients with leaders, method, notes, versions | `display` title, `body`, `label` eyebrows, mono amounts |
| Cook mode | one step, its timer ring, the step's scaled ingredients | `cook` step, `title` amounts |
| Kitchen display | current step, running timers, the list | `cook` and larger; high contrast; no chrome |
| Widget | next planned recipe, or a running timer's ring | `label`, `title`, mono time |
| Live Activity | the timer ring and its step | mono time, `label` step |
| Print card | ingredients with leaders, method, functional notes, QR | the same scale at 7–8 pt; ink only, ochre for the category eyebrow |

## Checks

- `python shared/design/check.py` — `app.css` `@theme` against `type.json`; marked
  `tokens.css` durations against `motion.json`. Runs as the `design` job in
  `.github/workflows/parity.yml`.
- `web/src/lib/prefs.test.ts` — the pre-paint script in `app.html` and `resolveTheme()`
  cannot drift apart.
- `web/e2e/theme.spec.ts` — a device in dark mode paints dark before the bundle runs;
  a stored choice wins; the header toggle and Settings agree.
- `shared/fixtures/tile.tileSeed.json` — the tile seed, for the Swift and Python ports.
