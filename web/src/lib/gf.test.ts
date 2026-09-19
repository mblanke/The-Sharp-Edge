import { describe, expect, it } from 'vitest';
import fixture from '../../../shared/fixtures/gf_audit.scan_ingredients.json';
import separators from '../../../shared/fixtures/gf_audit.is_separator.json';
import { gfRisks, isSeparator, scanIngredients } from './gf';

// The shared parity fixture (see shared/fixtures/README.md): generated from the
// Python, the specification for this port. GF is load-bearing (CLAUDE.md §1).
describe('scan_ingredients parity', () => {
  for (const c of fixture.cases) {
    it(c.id, () => expect(scanIngredients(c.args.ingredients)).toEqual(c.expect));
  }
});

// Python has no \p{Default_Ignorable_Code_Point} and writes the ranges out by hand.
// This port asks Unicode directly, so these cases are what prove that transcription —
// the only reason a hand-written Unicode table is allowed in the gluten path.
describe('is_separator parity', () => {
  for (const c of separators.cases) {
    it(c.id, () => expect(isSeparator(c.args.code_point)).toBe(c.expect));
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
