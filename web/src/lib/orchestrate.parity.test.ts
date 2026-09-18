import { describe, expect, it } from 'vitest';
import currentFx from '../../../shared/fixtures/orchestrate.current_entry.json';
import planFx from '../../../shared/fixtures/orchestrate.plan.json';
import { currentEntry, orchestrate, type PlanRecipe } from './orchestrate';

// The shared parity fixtures (see shared/fixtures/README.md). This module was
// TypeScript-only until the server and the iPad needed to plan a multi-recipe cook too;
// these cases are what hold the three together. The fixtures are generated from the
// Python, so a green run here says the original implementation is still the agreed one.

interface ExpectedEntry {
  slug: string;
  title: string;
  step_index: number;
  text: string;
  start_offset: number;
  duration_seconds: number;
  timed: boolean;
}

describe('orchestrate parity', () => {
  for (const c of planFx.cases) {
    it(c.id, () => {
      const got = orchestrate(c.args.recipes as unknown as PlanRecipe[], {
        defaultStepSeconds: c.args.default_seconds
      });
      expect(got.totalSeconds).toBe(c.expect.total_seconds);
      const flat = got.entries.map((e) => ({
        slug: e.slug,
        title: e.title,
        step_index: e.stepIndex,
        text: e.text,
        start_offset: e.startOffset,
        duration_seconds: e.durationSeconds,
        timed: e.timed
      }));
      expect(flat).toEqual(c.expect.entries as unknown as ExpectedEntry[]);
    });
  }
});

describe('current_entry parity', () => {
  for (const c of currentFx.cases) {
    it(c.id, () => {
      const timeline = orchestrate(c.args.recipes as unknown as PlanRecipe[]);
      expect(currentEntry(timeline, c.args.target_ms, c.args.now_ms)).toBe(c.expect);
    });
  }
});
