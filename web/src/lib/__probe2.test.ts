import { describe, expect, it } from 'vitest';
import { orchestrate } from './orchestrate';
import { scanIngredients, gfRisks, scanned } from './gf';

describe('probe', () => {
  it('runs', () => {
    const t = orchestrate([
      { slug: 'goulash', title: 'Goulash', steps: [{ text: 'Sear the beef.' }, { text: 'Simmer 90 minutes.' }] },
      { slug: 'pancakes', title: 'Pancakes', steps: [{ text: 'In a large bowl, whisk together the flour, baking powder, sugar and salt.' }, { text: 'Cook until bubbles form.' }] }
    ] as any);
    console.log('ENTRIES', JSON.stringify(t.entries.map((e) => [e.slug, e.text])));
    console.log('SCAN', JSON.stringify(scanIngredients([{ name: 'all-purpose flour' } as any])));
    console.log('RISKS', JSON.stringify(gfRisks([{ name: 'all-purpose flour' } as any])));
    console.log('SCANNED', JSON.stringify(scanned([{ name: 'all-purpose flour' } as any])));
    expect(1).toBe(1);
  });
});
