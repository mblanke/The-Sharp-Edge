# shared/design — the design language, machine-readable

`docs/design-language.md` is the spec people read. These files are the parts of it a
build can check:

| File | Holds | Read by |
|---|---|---|
| `type.json` | the type families and the named scale (label / body / lead / title / display / cook), the `regular` width overrides for an iPad, the leaders rule | `web/src/app.css` (`@theme`), `ios/…/DesignSystem/Typography.swift`, the widget |
| `motion.json` | the six motion verbs — duration, easing, distance, stagger, and the `prefers-reduced-motion` form of each | `web/src/lib/tokens.css` (marked durations), `ios/…/DesignSystem/Motion.swift`, the widget and Live Activity |
| `tile.svg` | the Faïence tile motif: porcelain ground, blue in `currentColor`, four-fold symmetric | recipe cards without a photo on the web and in the widget; the print cards |

`check.py` (stdlib only) compares the web implementation to the JSON and exits non-zero
on drift; `.github/workflows/parity.yml` runs it as the `design` job.

```bash
python shared/design/check.py
```

What it checks today: every `--text-<name>` size, line-height and letter-spacing in the
`@theme` block of `app.css` against `type.json`, every `--font-<role>` against the family
in `type.json`, and every duration on a `tokens.css` line that carries a `/* verb:<name> */`
marker against `motion.json` (plus that the line names the verb's easing). Verbs
implemented at page level (`advance`, `ring`, `slide`) have no marker yet and are
reported, not failed. The Swift side (`Typography.swift`, `Motion.swift`) and the widget
are not yet compared; `Motion.swift` does not exist yet.

## Editing

Change the JSON first, then the implementations, then run the check. A number that lives
only in CSS or only in Swift is exactly the drift these files exist to catch.

## The tile seed

A recipe without a photo gets `tile.svg` in one of four stable variants, chosen by
`tileSeed(slug)` — FNV-1a 32-bit over the slug's UTF-8 bytes — so the same recipe wears
the same tile on every device. The reference is `web/src/lib/tile.ts`, and unlike the
other parity fixtures (generated from the Python) `shared/fixtures/tile.tileSeed.json` is
generated from the TypeScript:

```bash
cd web && node --experimental-strip-types scripts/dump_tile_fixture.mjs          # rewrite
cd web && node --experimental-strip-types scripts/dump_tile_fixture.mjs --check  # CI
```

The Swift (widget) and Python (print cards) ports are owed before either draws a tile;
until then the fixture is listed under `PENDING_PORTS` in the Python and Swift orphan
checks rather than consumed.
