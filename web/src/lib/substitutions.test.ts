import { describe, expect, it } from 'vitest';
import equipment from '../../../shared/fixtures/substitutions.equipment.json';
import constrained from '../../../shared/fixtures/substitutions.for_constraints.json';
import lookups from '../../../shared/fixtures/substitutions.lookup.json';
import { equipmentLookup, forConstraints, lookup } from './substitutions';

// The shared parity fixtures (see shared/fixtures/README.md): generated from the
// Python, the specification for this port.

describe('substitutions.lookup parity', () => {
  for (const c of lookups.cases) {
    it(c.id, () => expect(lookup(c.args.name)).toEqual(c.expect));
  }
});

describe('substitutions.for_constraints parity', () => {
  for (const c of constrained.cases) {
    it(c.id, () => expect(forConstraints(c.args.name, c.args.constraints)).toEqual(c.expect));
  }
});

describe('substitutions.equipment parity', () => {
  for (const c of equipment.cases) {
    it(c.id, () => expect(equipmentLookup(c.args.name)).toEqual(c.expect));
  }
});
