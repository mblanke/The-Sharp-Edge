import { describe, it } from 'vitest';
import { scanIngredients } from './gf';
describe('refute', () => {
  it('prints', () => {
    const cases: any[] = [
      [{ name: 'all-purpose flour (rice flour also works)' }],
      [{ name: 'panko breadcrumbs (rice flour ok)' }],
      [{ name: 'all-purpose flour', note: 'rice flour works fine' }],
      [{ name: 'soy sauce', note: 'tamari in the fridge door' }],
      [{ name: 'all-purpose flour' }],
      [{ name: 'soy sauce' }],
    ];
    for (const c of cases) console.log(JSON.stringify(c), '->', JSON.stringify(scanIngredients(c)));
  });
});
