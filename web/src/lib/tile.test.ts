import { describe, expect, it } from 'vitest';
import fixture from '../../../shared/fixtures/tile.tileSeed.json';
import { TILE_VARIANTS, tileSeed, tileVariant } from './tile';

// The shared fixture (see shared/fixtures/README.md). This TypeScript is the reference
// for tileSeed, so here the fixture is a regression net; for the Swift and Python ports
// it is the specification.
describe('tileSeed parity', () => {
  for (const c of fixture.cases) {
    it(c.id, () => {
      expect(tileSeed(c.args.slug)).toBe(c.expect);
    });
  }

  it('is an unsigned 32-bit value', () => {
    for (const c of fixture.cases) {
      expect(c.expect).toBeGreaterThanOrEqual(0);
      expect(c.expect).toBeLessThanOrEqual(0xffffffff);
      expect(Number.isInteger(c.expect)).toBe(true);
    }
  });
});

describe('tileVariant', () => {
  const notebook = [
    'mango-salsa', 'cucumber-dressing', 'raspberry-vinaigrette', 'bourbon-butter', 'flank-quick',
    'flank-overnight', 'souvlaki', 'tequila-lime', 'cucumber-salad-thai', 'gurkensalat',
    'watermelon-feta', 'goulash', 'spaghetti-sauce', 'salmon-mango', 'stirfry', 'celeriac',
    'pancakes', 'gf-reference'
  ];

  it('is one of the four variants and stable for a slug', () => {
    for (const slug of notebook) {
      const v = tileVariant(slug);
      expect(TILE_VARIANTS).toContain(v);
      expect(tileVariant(slug)).toBe(v);
    }
  });

  it('spreads the notebook over more than one variant', () => {
    expect(new Set(notebook.map(tileVariant)).size).toBeGreaterThan(1);
  });
});
