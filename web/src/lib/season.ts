/** What is in season: a produce calendar the planner and the composer consult.
 *
 *  A literal port of `api/app/services/season.py`, pinned case-for-case by
 *  `shared/fixtures/season.*.json` (CLAUDE.md §14). Northern temperate months, a
 *  southern mirror six months out, and a tropical region where everything is always
 *  in. Unknown produce is neither in nor out. */

import { hasTerm } from './density';
import { normaliseName } from './names';

export const REGIONS = ['northern-temperate', 'southern-temperate', 'tropical'] as const;
export type Region = (typeof REGIONS)[number];
export const DEFAULT_REGION: Region = 'northern-temperate';

/** [term in normalised form, months 1–12 in season, northern temperate]. Specific-first. */
export const CALENDAR: [string, number[]][] = [
  ['wild leek', [4, 5]], ['ramp', [4, 5]], ['fiddlehead', [5]], ['nettle', [4, 5]],
  ['garlic scape', [6, 7]], ['morel', [5, 6]], ['chanterelle', [8, 9, 10]],
  ['squash blossom', [6, 7, 8]], ['new potato', [6, 7]], ['sweet potato', [9, 10, 11, 12]],
  ['winter squash', [9, 10, 11, 12]], ['summer squash', [6, 7, 8, 9]],
  ['green bean', [7, 8, 9]], ['fava bean', [5, 6]], ['brussels sprout', [9, 10, 11, 12]],
  ['sweet corn', [7, 8, 9]], ['cherry tomato', [7, 8, 9, 10]],
  ['asparagus', [4, 5, 6]], ['rhubarb', [4, 5, 6]], ['pea', [5, 6, 7]], ['sorrel', [4, 5, 6]],
  ['radish', [4, 5, 6, 7, 8, 9, 10]], ['spinach', [4, 5, 6, 9, 10]], ['lettuce', [5, 6, 7, 8, 9, 10]],
  ['artichoke', [3, 4, 5, 9, 10]], ['strawberry', [5, 6, 7]], ['cherry', [6, 7]],
  ['apricot', [7]], ['raspberry', [7, 8]], ['blueberry', [7, 8]], ['currant', [7]],
  ['blackberry', [8, 9]], ['peach', [7, 8]], ['nectarine', [7, 8]], ['plum', [8, 9]],
  ['melon', [8, 9]], ['watermelon', [7, 8, 9]], ['corn', [7, 8, 9]],
  ['tomato', [7, 8, 9, 10]], ['cucumber', [6, 7, 8, 9]], ['zucchini', [6, 7, 8, 9]],
  ['eggplant', [7, 8, 9]], ['pepper', [7, 8, 9, 10]], ['basil', [6, 7, 8, 9]],
  ['beet', [7, 8, 9, 10, 11]], ['carrot', [7, 8, 9, 10, 11]], ['potato', [7, 8, 9, 10, 11, 12]],
  ['cauliflower', [6, 7, 8, 9, 10, 11]], ['broccoli', [6, 7, 8, 9, 10, 11]],
  ['fennel', [9, 10, 11]], ['fig', [8, 9, 10]], ['grape', [9, 10]], ['apple', [8, 9, 10, 11]],
  ['pear', [9, 10, 11]], ['quince', [10, 11]], ['cranberry', [9, 10, 11]],
  ['pumpkin', [9, 10, 11]], ['butternut', [9, 10, 11, 12]], ['squash', [9, 10, 11, 12]],
  ['kale', [9, 10, 11, 12]], ['cabbage', [9, 10, 11, 12, 1, 2]], ['leek', [9, 10, 11, 12, 1, 2, 3]],
  ['parsnip', [10, 11, 12, 1, 2, 3]], ['celeriac', [10, 11, 12, 1, 2, 3]], ['turnip', [9, 10, 11, 12]],
  ['persimmon', [10, 11, 12]], ['pomegranate', [10, 11, 12, 1]], ['chestnut', [10, 11, 12]],
  ['hazelnut', [9, 10]], ['maple syrup', [3, 4]], ['oyster', [9, 10, 11, 12, 1, 2, 3, 4]],
  ['mussel', [9, 10, 11, 12, 1, 2, 3, 4]], ['mackerel', [5, 6, 7, 8, 9]], ['wild salmon', [6, 7, 8, 9]],
  ['halibut', [3, 4, 5, 6, 7, 8, 9, 10, 11]], ['lamb', [4, 5, 6]], ['game', [10, 11, 12, 1]],
  ['venison', [10, 11, 12, 1]]
];

function shift(months: number[], by: number): number[] {
  return months.map((m) => ((m - 1 + by) % 12) + 1).sort((a, b) => a - b);
}

/** The months a table term is in season in a region; null for an unknown term. */
export function monthsFor(term: string, region: string = DEFAULT_REGION): number[] | null {
  for (const [t, months] of CALENDAR) {
    if (t === term) {
      if (region === 'tropical') return Array.from({ length: 12 }, (_, i) => i + 1);
      if (region === 'southern-temperate') return shift(months, 6);
      return [...months];
    }
  }
  return null;
}

/** The merge key drops one trailing "s", so "tomatoes" is "tomatoe" and "strawberries"
 *  is "strawberrie"; put the last word back into a form the calendar lists. */
function repair(key: string): string {
  const words = key.split(' ').filter(Boolean);
  if (words.length === 0) return key;
  let last = words[words.length - 1];
  if (last.length > 3 && last.endsWith('ie')) last = last.slice(0, -2) + 'y';
  else if (last.endsWith('oe')) last = last.slice(0, -1);
  else if (last.endsWith('she') || last.endsWith('che')) last = last.slice(0, -1);
  words[words.length - 1] = last;
  return words.join(' ');
}

/** The first table term found in an ingredient name, or null. */
export function seasonTerm(name: string): string | null {
  const key = repair(normaliseName(name));
  if (!key) return null;
  for (const [term] of CALENDAR) if (hasTerm(key, term)) return term;
  return null;
}

/** true/false for known produce, null for anything the calendar does not know. */
export function inSeason(name: string, month: number, region: string = DEFAULT_REGION): boolean | null {
  const term = seasonTerm(name);
  if (term === null || month < 1 || month > 12) return null;
  return (monthsFor(term, region) ?? []).includes(month);
}

export interface SeasonScore {
  in: number;
  out: number;
  unknown: number;
  out_names: string[];
}

export function score(ingredients: { name: string }[], month: number, region: string = DEFAULT_REGION): SeasonScore {
  const s: SeasonScore = { in: 0, out: 0, unknown: 0, out_names: [] };
  for (const ing of ingredients) {
    const name = String(ing.name ?? '');
    const v = inSeason(name, month, region);
    if (v === null) s.unknown += 1;
    else if (v) s.in += 1;
    else { s.out += 1; s.out_names.push(name); }
  }
  return s;
}

/** Table terms in season this month, in table order. */
export function whatsGood(month: number, region: string = DEFAULT_REGION): string[] {
  if (month < 1 || month > 12) return [];
  return CALENDAR.filter(([term]) => (monthsFor(term, region) ?? []).includes(month)).map(([term]) => term);
}
