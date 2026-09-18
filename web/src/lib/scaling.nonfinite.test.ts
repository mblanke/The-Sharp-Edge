import { describe, expect, it } from 'vitest';
import fixture from '../../../shared/fixtures/scaling.format_amount_nonfinite.json';
import { formatAmount } from './scaling';

// JSON cannot carry NaN or Infinity, so the fixture names the value and each port maps
// it to its own constant. This port was the one that lied: before the guard,
// formatAmount(NaN, 'cup') returned "0" — every NaN comparison in the fraction search is
// false, so it fell through to a quantity a cook could have acted on.
const TOKENS: Record<string, number> = { nan: NaN, inf: Infinity, '-inf': -Infinity };

describe('format_amount parity — values that are not numbers', () => {
  for (const c of fixture.cases) {
    it(c.id, () => {
      const value = TOKENS[c.args.value];
      expect(value).toBeDefined();
      expect(formatAmount(value, c.args.unit)).toBe(c.expect);
    });
  }
});
