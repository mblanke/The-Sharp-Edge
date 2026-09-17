import { describe, expect, it } from 'vitest';
import fixture from '../../../shared/fixtures/gf_audit.scan_ingredients.json';
import { gfRisks, scanIngredients } from './gf';

// The shared parity fixture (see shared/fixtures/README.md): generated from the
// Python, the specification for this port. GF is load-bearing (CLAUDE.md §1).
describe('scan_ingredients parity', () => {
  for (const c of fixture.cases) {
    it(c.id, () => expect(scanIngredients(c.args.ingredients)).toEqual(c.expect));
  }
});

describe('gfRisks', () => {
  it('names the risky ingredients only', () => {
    expect(gfRisks([
      { amount: 1, unit: '', name: 'soy sauce' },
      { amount: 1, unit: '', name: 'GF tamari' },
      { amount: 1, unit: '', name: 'beef' }
    ])).toEqual(['soy sauce']);
  });
});
