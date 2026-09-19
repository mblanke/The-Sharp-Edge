import { describe, expect, it } from 'vitest';
import fixture from '../../../shared/fixtures/gf_audit.scanned.json';
import { scanned } from './gf';
import type { Ingredient } from './types';

// "Nothing ran" and "nothing found" are different statements. `scanIngredients` returns
// [] for both, so a screen showing only risks cannot tell them apart — and a cook with
// celiac should not be shown the same thing for each.
describe('scanned parity', () => {
  for (const c of fixture.cases) {
    it(c.id, () => {
      const got = scanned(c.args.ingredients as unknown as Ingredient[]);
      expect(got.rules).toBe(c.expect.rules);
      expect(got.checked).toBe(c.expect.checked);
      expect(got.risks.map((r) => r.ingredient)).toEqual(
        c.expect.risks.map((r: { ingredient: string }) => r.ingredient)
      );
    });
  }
});
