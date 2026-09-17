import { describe, expect, it } from 'vitest';
import defaults from '../../../shared/fixtures/menu_structure.default_structure.json';
import portions from '../../../shared/fixtures/menu_structure.portion_for.json';
import quantities from '../../../shared/fixtures/menu_structure.quantify.json';
import validations from '../../../shared/fixtures/menu_structure.validate.json';
import {
  MAX_COURSES,
  countsOf,
  defaultStructure,
  portionFactor,
  portionFor,
  quantify,
  validate,
  type Slot
} from './menu-structure';

// The shared parity fixtures (see shared/fixtures/README.md): generated from the
// Python, the specification for this port.

describe('default_structure parity', () => {
  for (const c of defaults.cases) {
    it(c.id, () => expect(defaultStructure(c.args.n)).toEqual(c.expect));
  }
});

describe('portion_for parity', () => {
  for (const c of portions.cases) {
    it(c.id, () => {
      const portion = portionFor(c.args.type, c.args.n);
      expect(portion).toBe(c.expect.portion);
      expect(Math.abs(portionFactor(portion) - c.expect.factor)).toBeLessThan(portions.tolerance ?? 0.001);
    });
  }
});

interface QuantifyCase {
  id: string;
  args: { n: number; counts: Record<string, number>; labels: Record<string, string> };
  expect: Slot[];
}

describe('quantify parity', () => {
  for (const c of quantities.cases as unknown as QuantifyCase[]) {
    it(c.id, () => expect(quantify(c.args.n, c.args.counts, c.args.labels)).toEqual(c.expect));
  }
});

describe('validate parity', () => {
  for (const c of validations.cases) {
    it(c.id, () => {
      const got = validate(c.args.n, c.args.slots.map((s) => ({ type: s.type, portion: '' })));
      // Messages are UI text and are not pinned across languages.
      expect(got.map(({ code, severity, index }) => (index === undefined ? { code, severity } : { code, severity, index }))).toEqual(c.expect);
    });
  }
});

describe('menu structure behaviour', () => {
  it('every default is valid and round-trips through its counts', () => {
    for (let n = 1; n <= MAX_COURSES; n++) {
      const base = defaultStructure(n);
      expect(base).toHaveLength(n);
      expect(validate(n, base)).toEqual([]);
      expect(quantify(n, countsOf(base))).toEqual(base);
    }
  });
  it('rejects a course count outside the range', () => {
    expect(() => defaultStructure(0)).toThrow(RangeError);
    expect(() => defaultStructure(MAX_COURSES + 1)).toThrow(RangeError);
  });
  it('throws on an unknown type or portion', () => {
    expect(() => portionFor('wine', 3)).toThrow();
    expect(() => portionFactor('heap')).toThrow();
  });
});
