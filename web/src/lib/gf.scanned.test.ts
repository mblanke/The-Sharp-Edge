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
      const got = scanned(c.args.ingredients as unknown as Ingredient[], c.args.steps);
      expect(got.rules).toBe(c.expect.rules);
      expect(got.checked).toBe(c.expect.checked);
      // The whole risk, not just its name: the old assertion compared `ingredient` only,
      // so a port could have disagreed about the rule it matched or the reason it gave
      // and still passed.
      expect(got.risks).toEqual(c.expect.risks);
      expect(got.stepsChecked).toBe(c.expect.steps_checked);
      expect(got.methodRisks).toEqual(c.expect.method_risks);
      expect(got.labelChecks).toEqual(c.expect.label_checks);
    });
  }
});
