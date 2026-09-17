import { describe, expect, it } from 'vitest';
import bakers from '../../../shared/fixtures/density.bakers_percent.json';
import pans from '../../../shared/fixtures/density.pan_factor.json';
import grams from '../../../shared/fixtures/density.to_grams.json';
import { bakersPercent, densityFor, gramsDisplay, panFactor, toGrams, type Pan } from './density';

// The shared parity fixtures (see shared/fixtures/README.md): generated from the
// Python, the specification for this port.

describe('to_grams parity', () => {
  for (const c of grams.cases) {
    it(c.id, () => {
      const got = toGrams(c.args.amount, c.args.unit, c.args.name);
      if (c.expect.grams === null) expect(got).toBeNull();
      else expect(Math.abs((got ?? NaN) - c.expect.grams)).toBeLessThan(grams.tolerance ?? 0.01);
      expect(gramsDisplay(c.args.amount, c.args.unit, c.args.name)).toBe(c.expect.display);
    });
  }
});

describe('bakers_percent parity', () => {
  for (const c of bakers.cases) {
    it(c.id, () => expect(bakersPercent(c.args.ingredients)).toEqual(c.expect));
  }
});

describe('pan_factor parity', () => {
  for (const c of pans.cases) {
    it(c.id, () =>
      expect(Math.abs(panFactor(c.args.from as Pan, c.args.to as Pan) - c.expect)).toBeLessThan(
        pans.tolerance ?? 0.005
      ));
  }
});

describe('density behaviour', () => {
  it('matches whole words of the merge key, specific terms first', () => {
    expect(densityFor('boiled potatoes')).toBeNull();
    expect(densityFor('olive oil')).toBe(densityFor('oil'));
    expect(densityFor('peanut butter')).not.toBe(densityFor('butter'));
  });
  it('throws on an unknown pan shape', () => {
    expect(() => panFactor({ shape: 'heart' }, { shape: 'round', diameter_cm: 20 })).toThrow();
  });
});
