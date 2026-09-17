import { describe, expect, it } from 'vitest';
import fixture from '../../../shared/fixtures/shopping.normalise_name.json';
import { normaliseName } from './names';

// The shared parity fixture (see shared/fixtures/README.md): generated from the
// Python, the specification for this port.
describe('normalise_name parity', () => {
  for (const c of fixture.cases) {
    it(c.id, () => expect(normaliseName(c.args.name)).toBe(c.expect));
  }
});
