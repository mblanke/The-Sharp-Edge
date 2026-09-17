#!/usr/bin/env node
// Regenerates shared/fixtures/tile.tileSeed.json from web/src/lib/tile.ts.
//
// Unlike the other fixtures (generated from the Python, see shared/fixtures/README.md)
// the TypeScript is the reference for this one: the tile exists for the web cards
// first. Inputs are curated here; expectations come from the live implementation.
//
//     node --experimental-strip-types scripts/dump_tile_fixture.mjs          # rewrite
//     node --experimental-strip-types scripts/dump_tile_fixture.mjs --check  # CI
//
// (The flag is the default from Node 23.6; it is harmless where it is the default.)

import { readFileSync, writeFileSync } from 'node:fs';
import { tileSeed } from '../src/lib/tile.ts';

const INPUTS = [
  ['empty-slug-is-the-fnv-offset-basis', ''],
  ['goulash', 'goulash'],
  ['mango-salsa', 'mango-salsa'],
  ['gf-reference', 'gf-reference'],
  ['cucumber-salad-thai', 'cucumber-salad-thai'],
  ['flank-quick-shares-a-prefix-with-overnight', 'flank-quick'],
  ['flank-overnight-shares-a-prefix-with-quick', 'flank-overnight'],
  ['diacritics-hash-as-utf-8-bytes-not-utf-16-units', 'vișinată']
];

const payload = {
  version: 1,
  function: 'tileSeed',
  note:
    'FNV-1a 32-bit over the UTF-8 bytes of the slug; picks a stable Faïence tile variant for a recipe without a photo. Reference: web/src/lib/tile.ts (regenerate with web/scripts/dump_tile_fixture.mjs). Swift and Python ports owed.',
  cases: INPUTS.map(([id, slug]) => ({ id, args: { slug }, expect: tileSeed(slug) }))
};

const target = new URL('../../shared/fixtures/tile.tileSeed.json', import.meta.url);
const text = JSON.stringify(payload, null, 2) + '\n';

if (process.argv.includes('--check')) {
  let current = null;
  try {
    current = readFileSync(target, 'utf8');
  } catch {
    // missing counts as stale
  }
  if (current !== text) {
    console.error('Stale fixture — run: node --experimental-strip-types web/scripts/dump_tile_fixture.mjs');
    console.error('  tile.tileSeed.json');
    process.exit(1);
  }
  console.log('tile fixture up to date');
} else {
  writeFileSync(target, text);
  console.log(`wrote tile.tileSeed.json, ${payload.cases.length} cases`);
}
