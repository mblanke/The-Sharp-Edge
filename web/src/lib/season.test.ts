import { describe, expect, it } from 'vitest';
import inSeasonFx from '../../../shared/fixtures/season.in_season.json';
import scoreFx from '../../../shared/fixtures/season.score.json';
import goodFx from '../../../shared/fixtures/season.whats_good.json';
import { inSeason, monthsFor, score, whatsGood } from './season';

// The shared parity fixtures (see shared/fixtures/README.md): generated from the
// Python, the specification for this port.

describe('in_season parity', () => {
  for (const c of inSeasonFx.cases) {
    it(c.id, () => expect(inSeason(c.args.name, c.args.month, c.args.region)).toBe(c.expect));
  }
});

describe('season.score parity', () => {
  for (const c of scoreFx.cases) {
    it(c.id, () => expect(score(c.args.ingredients, c.args.month, c.args.region)).toEqual(c.expect));
  }
});

describe('whats_good parity', () => {
  for (const c of goodFx.cases) {
    it(c.id, () => expect(whatsGood(c.args.month, c.args.region)).toEqual(c.expect));
  }
});

describe('season behaviour', () => {
  it('shifts the southern calendar six months and flattens the tropics', () => {
    expect(monthsFor('asparagus', 'southern-temperate')).toEqual([10, 11, 12]);
    expect(monthsFor('asparagus', 'tropical')).toHaveLength(12);
    expect(monthsFor('beef')).toBeNull();
  });
});
