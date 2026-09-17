import { describe, expect, it } from 'vitest';
import cross from '../../../shared/fixtures/equipment.cross_contamination.json';
import missing from '../../../shared/fixtures/equipment.missing_equipment.json';
import ceilings from '../../../shared/fixtures/equipment.scale_ceiling.json';
import volumes from '../../../shared/fixtures/equipment.recipe_volume_ml.json';
import {
  crossContamination,
  ingredientVolumeMl,
  missingEquipment,
  recipeVolumeMl,
  scaleCeiling,
  type InventoryItem,
  type Need
} from './equipment';

// The shared parity fixtures (see shared/fixtures/README.md): generated from the
// Python, the specification for this port.

describe('recipe_volume_ml parity', () => {
  for (const c of volumes.cases) {
    it(c.id, () => {
      const got = recipeVolumeMl(c.args.ingredients);
      expect(Math.abs(got.ml - c.expect.ml)).toBeLessThan(volumes.tolerance ?? 0.05);
      expect(got.complete).toBe(c.expect.complete);
    });
  }
});

describe('scale_ceiling parity', () => {
  for (const c of ceilings.cases) {
    it(c.id, () => {
      const got = scaleCeiling(c.args.ingredients, c.args.inventory as InventoryItem[]);
      for (const k of ['max_factor', 'capacity_ml', 'volume_ml'] as const) {
        const want = c.expect[k];
        if (want === null) expect(got[k]).toBeNull();
        else expect(Math.abs((got[k] ?? NaN) - want)).toBeLessThan(ceilings.tolerance ?? 0.05);
      }
      expect(got.limiting).toBe(c.expect.limiting);
      expect(got.complete).toBe(c.expect.complete);
    });
  }
});

describe('missing_equipment parity', () => {
  for (const c of missing.cases) {
    it(c.id, () => expect(missingEquipment(c.args.needs as Need[], c.args.inventory as InventoryItem[])).toEqual(c.expect));
  }
});

describe('cross_contamination parity', () => {
  for (const c of cross.cases) {
    it(c.id, () => expect(crossContamination(c.args.needs as Need[], c.args.inventory as InventoryItem[])).toEqual(c.expect));
  }
});

describe('equipment behaviour', () => {
  it('takes weights with no density as water and says so', () => {
    expect(ingredientVolumeMl(450, 'g', 'beef')).toEqual([450, false]);
    expect(ingredientVolumeMl(142, 'g', 'honey')).toEqual([100, true]);
    expect(ingredientVolumeMl(1, '', 'rutabaga')).toEqual([null, false]);
  });
});
