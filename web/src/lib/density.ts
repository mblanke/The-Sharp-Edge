/** Weight from volume, baker's percentages, and pan scaling.
 *
 *  A literal port of `api/app/services/density.py`, pinned case-for-case by
 *  `shared/fixtures/density.*.json` (CLAUDE.md §14). Ingredient matching reuses the
 *  shopping merge key (`names.ts`); a table term matches when its words appear
 *  contiguously in that key, so "olive oil" is found before "oil". Rounding is half-up
 *  so the three ports agree to the digit. */

import { normaliseName } from './names';
import { TO_G, TO_ML, formatAmount } from './scaling';

/** g per ml, by term in normalised form. Specific terms come before general ones. */
export const DENSITY_TABLE: [string, number][] = [
  ['brown sugar', 0.85], ['icing sugar', 0.56], ['powdered sugar', 0.56], ['caster sugar', 0.85],
  ['sugar', 0.85],
  ['bread flour', 0.55], ['whole wheat flour', 0.55], ['almond flour', 0.4], ['rice flour', 0.6],
  ['cornstarch', 0.55], ['corn starch', 0.55], ['cornmeal', 0.65], ['flour', 0.53],
  ['cocoa', 0.5], ['rolled oat', 0.4], ['oats', 0.4], ['oat', 0.4],
  ['peanut butter', 1.05], ['butter', 0.96],
  ['olive oil', 0.92], ['vegetable oil', 0.92], ['canola oil', 0.92], ['sesame oil', 0.92],
  ['coconut oil', 0.92], ['oil', 0.92],
  ['honey', 1.42], ['maple syrup', 1.33], ['molasses', 1.4], ['golden syrup', 1.4],
  ['heavy cream', 1.0], ['sour cream', 1.0], ['creme fraiche', 1.0], ['cream', 1.0], ['buttermilk', 1.03],
  ['coconut milk', 0.97], ['milk', 1.03], ['yogurt', 1.03], ['yoghurt', 1.03],
  ['water', 1.0], ['stock', 1.0], ['broth', 1.0], ['wine', 0.99], ['beer', 1.0],
  ['vinegar', 1.0], ['soy sauce', 1.2], ['tamari', 1.2], ['fish sauce', 1.2],
  ['worcestershire', 1.1], ['juice', 1.04],
  ['rice', 0.8], ['lentil', 0.85], ['chickpea', 0.75], ['quinoa', 0.75], ['couscous', 0.7],
  ['kosher salt', 0.7], ['flaky salt', 0.5], ['sea salt', 1.1], ['salt', 1.2],
  ['baking soda', 0.9], ['baking powder', 0.9], ['yeast', 0.75],
  ['paprika', 0.45], ['cumin', 0.5], ['cinnamon', 0.5], ['black pepper', 0.5], ['pepper', 0.5],
  ['chili powder', 0.45], ['garlic powder', 0.6], ['onion powder', 0.6], ['curry powder', 0.5],
  ['breadcrumb', 0.4], ['panko', 0.25],
  ['chocolate chip', 0.65], ['chocolate', 0.65],
  ['almond', 0.6], ['walnut', 0.55], ['pecan', 0.5], ['cashew', 0.6], ['peanut', 0.65],
  ['raisin', 0.7], ['tomato paste', 1.1], ['ketchup', 1.15], ['mayonnaise', 0.95],
  ['mustard', 1.05], ['jam', 1.3]
];

/** g per piece for countables (unit ""), by term in normalised form. */
export const PIECE_WEIGHTS: [string, number][] = [
  ['egg white', 30], ['egg yolk', 18], ['egg', 50],
  ['garlic clove', 5], ['clove of garlic', 5], ['cloves of garlic', 5], ['clove garlic', 5],
  ['shallot', 30], ['red onion', 150], ['onion', 150],
  ['carrot', 70], ['sweet potato', 200], ['potato', 170],
  ['cherry tomato', 15], ['tomato', 120],
  ['lemon', 100], ['lime', 60], ['orange', 180], ['apple', 180],
  ['mango', 300], ['mangoe', 300], ['banana', 120], ['avocado', 170],
  ['jalapeno', 15], ['bell pepper', 150], ['cucumber', 300], ['zucchini', 200],
  ['chicken breast', 180], ['chicken thigh', 120], ['salmon fillet', 180],
  ['bay leaf', 0.2], ['bay leave', 0.2], ['cinnamon stick', 3],
  ['scallion', 15], ['green onion', 15], ['spring onion', 15],
  ['celery stalk', 40], ['celery rib', 40], ['celery', 40], ['leek', 200],
  ['corn tortilla', 30], ['tortilla', 45], ['slice of bread', 30], ['slice bread', 30]
];

/** Terms that count toward hydration in a baker's formula. */
export const LIQUID_TERMS = ['water', 'milk', 'buttermilk', 'beer', 'juice', 'stock', 'broth'];

export interface Pan {
  shape: 'round' | 'square' | 'rectangle' | string;
  diameter_cm?: number;
  side_cm?: number;
  width_cm?: number;
  length_cm?: number;
}

export interface FormulaRow {
  name: string;
  grams: number | null;
  percent: number | null;
}

export interface Formula {
  flour_g: number;
  hydration: number;
  rows: FormulaRow[];
}

function roundHalfUp(x: number, places: number): number {
  const f = 10 ** places;
  return Math.floor(x * f + 0.5) / f;
}

export function hasTerm(key: string, term: string): boolean {
  const words = key.split(' ').filter(Boolean);
  const tw = term.split(' ').filter(Boolean);
  if (tw.length === 0 || tw.length > words.length) return false;
  for (let i = 0; i + tw.length <= words.length; i++) {
    let ok = true;
    for (let j = 0; j < tw.length; j++) {
      if (words[i + j] !== tw[j]) { ok = false; break; }
    }
    if (ok) return true;
  }
  return false;
}

function lookup(table: [string, number][], name: string): number | null {
  const key = normaliseName(name);
  for (const [term, value] of table) if (hasTerm(key, term)) return value;
  return null;
}

/** g per ml for an ingredient, or null when the table does not know it. */
export function densityFor(name: string): number | null {
  return lookup(DENSITY_TABLE, name);
}

/** g per piece for a countable ingredient, or null. */
export function pieceWeight(name: string): number | null {
  return lookup(PIECE_WEIGHTS, name);
}

/** The weight of `amount unit name`, or null when it cannot be known. */
export function toGrams(amount: number, unit: string, name: string): number | null {
  // "Cannot be known" is already this function's answer, and every caller handles it.
  if (!Number.isFinite(amount) || amount < 0) return null;
  if (amount === 0) return 0;
  if (unit === 'g') return amount;
  if (unit in TO_G) return amount * TO_G[unit];
  if (unit === 'ml' || unit in TO_ML) {
    const d = densityFor(name);
    if (d === null) return null;
    const ml = unit === 'ml' ? amount : amount * TO_ML[unit];
    return ml * d;
  }
  if (unit === '') {
    const w = pieceWeight(name);
    return w === null ? null : amount * w;
  }
  return null;
}

/** `toGrams` rendered the way every quantity in the app is rendered. */
export function gramsDisplay(amount: number, unit: string, name: string): string | null {
  const g = toGrams(amount, unit, name);
  return g === null ? null : formatAmount(g, 'g');
}

/** Every ingredient as a percentage of the flour, plus hydration. Null when there is
 *  no flour or a flour weight cannot be known. */
export function bakersPercent(
  ingredients: { amount: number; unit: string; name: string }[]
): Formula | null {
  const rows: { name: string; key: string; g: number | null }[] = [];
  let flourG = 0;
  let sawFlour = false;
  for (const ing of ingredients) {
    const name = ing.name ?? '';
    const g = toGrams(ing.amount ?? 0, ing.unit ?? '', name);
    const key = normaliseName(name);
    if (hasTerm(key, 'flour')) {
      sawFlour = true;
      if (g === null) return null;
      flourG += g;
    }
    rows.push({ name, key, g });
  }
  if (!sawFlour || flourG <= 0) return null;
  let liquid = 0;
  const out: FormulaRow[] = [];
  for (const { name, key, g } of rows) {
    const percent = g === null ? null : roundHalfUp((g / flourG) * 100, 1);
    if (g !== null && LIQUID_TERMS.some((t) => hasTerm(key, t))) liquid += g;
    out.push({ name, grams: g === null ? null : roundHalfUp(g, 1), percent });
  }
  return {
    flour_g: roundHalfUp(flourG, 1),
    hydration: roundHalfUp((liquid / flourG) * 100, 1),
    rows: out
  };
}

/** Area of a tin: round (`diameter_cm`), square (`side_cm`), rectangle (`width_cm`, `length_cm`). */
export function panAreaCm2(pan: Pan): number {
  if (pan.shape === 'round') {
    const r = (pan.diameter_cm ?? 0) / 2;
    return Math.PI * r * r;
  }
  if (pan.shape === 'square') {
    const s = pan.side_cm ?? 0;
    return s * s;
  }
  if (pan.shape === 'rectangle') return (pan.width_cm ?? 0) * (pan.length_cm ?? 0);
  throw new Error(`unknown pan shape: ${pan.shape}`);
}

/** Multiply a recipe by this to move it from one tin to another (area ratio, 2 dp). */
export function panFactor(from: Pan, to: Pan): number {
  return roundHalfUp(panAreaCm2(to) / panAreaCm2(from), 2);
}
