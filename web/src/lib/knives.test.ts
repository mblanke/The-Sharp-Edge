import { describe, expect, it } from 'vitest';
import families from '../../../shared/fixtures/knives.steel_family.json';
import statuses from '../../../shared/fixtures/knives.status.json';
import { knifeStatus, steelFamily } from './knives';

// The shared parity fixtures (see shared/fixtures/README.md): generated from the
// Python, the specification for this port.

describe('steel_family parity', () => {
  for (const c of families.cases) {
    it(c.id, () => expect(steelFamily(c.args.steel)).toBe(c.expect));
  }
});

describe('knife status parity', () => {
  for (const c of statuses.cases) {
    it(c.id, () => {
      const got = knifeStatus(c.args.knife, c.args.sessions, c.args.today, c.args.cooks_since_sharpen);
      // Reason strings are UI text and are not pinned across languages.
      const { reason: _reason, ...rest } = got;
      expect(rest).toEqual(c.expect);
    });
  }
});

describe('knife status behaviour', () => {
  it('rejects a bad today and ignores bad session dates', () => {
    expect(() => knifeStatus({}, [], 'yesterday')).toThrow();
    const s = knifeStatus({}, [{ at: 'nope', kind: 'sharpen' }], '2026-09-18');
    expect(s.sharpen_due).toBe(true);
    expect(s.days_since_sharpen).toBeNull();
  });
});
