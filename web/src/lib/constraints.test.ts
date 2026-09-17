import { describe, expect, it } from 'vitest';
import fixture from '../../../shared/fixtures/constraints.evaluate.json';
import { evaluate, evaluateForDiners } from './constraints';

// The shared parity fixture (see shared/fixtures/README.md): generated from the
// Python, the specification for this port.
describe('constraints.evaluate parity', () => {
  for (const c of fixture.cases) {
    it(c.id, () => expect(evaluate(c.args.recipe, c.args.constraints)).toEqual(c.expect));
  }
});

describe('evaluateForDiners', () => {
  it('names who is affected', () => {
    const r = evaluateForDiners(
      { gf: true, ingredients: [{ name: 'shrimp' }, { name: 'beef' }] },
      [
        { name: 'A', constraints: ['shellfish_free'] },
        { name: 'B', constraints: ['vegetarian'] },
        { name: 'C', constraints: ['shellfish_free', 'keto'] }
      ]
    );
    expect(r.verdict).toBe('fail');
    const shrimp = r.issues.find((i) => i.constraint === 'shellfish_free');
    expect(shrimp?.diners).toEqual(['A', 'C']);
  });
});
