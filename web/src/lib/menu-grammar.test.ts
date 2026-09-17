import { describe, expect, it } from 'vitest';
import checks from '../../../shared/fixtures/menu_grammar.check.json';
import classifications from '../../../shared/fixtures/menu_grammar.classify.json';
import servings from '../../../shared/fixtures/menu_grammar.servings_for.json';
import { checkMenu, classify, fitsSlot, servingsFor, techniqueOf, type Course, type Dish } from './menu-grammar';

// The shared parity fixtures (see shared/fixtures/README.md): generated from the
// Python, the specification for this port.

describe('classify parity', () => {
  for (const c of classifications.cases) {
    it(c.id, () => expect(classify(c.args.recipe as Dish)).toEqual(c.expect));
  }
});

describe('check parity', () => {
  for (const c of checks.cases) {
    it(c.id, () => {
      const got = checkMenu(c.args.courses as unknown as Course[], c.args.diners, c.args.equipment, c.args.make_ahead);
      expect(got.score).toBe(c.expect.score);
      // Messages are UI text and are not pinned across languages.
      expect(got.issues.map(({ code, severity, index }) => (index === undefined ? { code, severity } : { code, severity, index }))).toEqual(c.expect.issues);
      expect(got.courses).toEqual(c.expect.courses);
    });
  }
});

describe('servings_for parity', () => {
  for (const c of servings.cases) {
    it(c.id, () => expect(servingsFor(c.args.portion, c.args.diners)).toBe(c.expect));
  }
});

describe('menu grammar behaviour', () => {
  it('breaks technique ties by list order and folds accents', () => {
    expect(techniqueOf([{ text: 'Roast.' }, { text: 'Bake.' }])).toBe('roast');
    expect(techniqueOf([{ text: 'Sauté à feu doux.' }])).toBe('fry');
    expect(techniqueOf([{ text: 'Mix and serve.' }])).toBeNull();
  });
  it('fits a slot by category, and fish by protein', () => {
    expect(fitsSlot('fish', 'Entrées', 'shellfish')).toBe(true);
    expect(fitsSlot('fish', 'Entrées', 'beef')).toBe(false);
    expect(fitsSlot('cheese', 'Anything', null)).toBe(true);
    expect(fitsSlot('wine', 'Drinks', null)).toBe(false);
  });
});
