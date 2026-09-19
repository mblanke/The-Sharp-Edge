/** The batterie: what the kitchen owns, and what that makes possible.
 *
 *  A literal port of `api/app/services/equipment.py`, pinned case-for-case by
 *  `shared/fixtures/equipment.*.json` (CLAUDE.md §14): how far a recipe scales before
 *  it outgrows the largest vessel, what it needs that the kitchen lacks, and which step
 *  touches shared gear a celiac cook should not trust. */

import { densityFor, hasTerm, pieceWeight } from './density';
import { normaliseName } from './names';
import { TO_G, TO_ML } from './scaling';

export const EQUIPMENT_KINDS = ['pot', 'pan', 'oven', 'burner', 'appliance', 'tool', 'knife'] as const;
export const VESSEL_KINDS = ['pot', 'pan', 'appliance'];

/** Gear that keeps crumbs and flour: shared use is a risk for a celiac diner. */
/**
 * `gf_audit`'s docstring says its rules are "curated from the gf-reference card" and to
 * update both together. They had diverged: the card names shared grill grates and
 * serving utensils, and neither appeared here at all.
 */
export const GF_SHARED_TERMS = [
  'toaster', 'colander', 'strainer', 'sieve', 'sifter', 'cutting board', 'chopping board',
  'board', 'wooden spoon', 'fryer', 'deep fryer', 'waffle iron', 'pasta pot', 'bread machine',
  'baking stone', 'pizza stone', 'rolling pin', 'pastry brush',
  'grill', 'grate', 'grater', 'serving spoon', 'serving utensil', 'tongs'
];

export const HEADROOM = 0.8;

export interface InventoryItem {
  kind: string;
  name: string;
  capacity_ml?: number | null;
  width_mm?: number | null;
  depth_mm?: number | null;
  count?: number | null;
  gf_dedicated?: boolean | null;
  notes?: string | null;
}

export interface Need {
  kind: string;
  name?: string | null;
  min_capacity_ml?: number | null;
  step_index?: number | null;
}

export interface Volume {
  ml: number;
  complete: boolean;
}

export interface Ceiling {
  max_factor: number | null;
  limiting: string | null;
  capacity_ml: number | null;
  volume_ml: number;
  complete: boolean;
}

export interface Contamination {
  step_index: number | null;
  kind: string;
  name: string;
}

function round1(x: number): number {
  return Math.floor(x * 10 + 0.5) / 10;
}

/** [millilitres, known]. Weights with no density are taken as water and marked
 *  unknown; a countable with no piece weight is null. */
export function ingredientVolumeMl(amount: number, unit: string, name: string): [number | null, boolean] {
  if (amount === 0) return [0, true];
  if (unit === 'ml') return [amount, true];
  if (unit in TO_ML) return [amount * TO_ML[unit], true];
  if (unit === 'g' || unit in TO_G) {
    const grams = unit === 'g' ? amount : amount * TO_G[unit];
    const d = densityFor(name);
    if (d === null) return [grams, false];
    return [grams / d, true];
  }
  if (unit === '') {
    const w = pieceWeight(name);
    if (w === null) return [null, false];
    return [(amount * w) / (densityFor(name) ?? 1), true];
  }
  return [null, false];
}

export function recipeVolumeMl(ingredients: { amount: number; unit: string; name: string }[]): Volume {
  let total = 0;
  let complete = true;
  for (const ing of ingredients) {
    const [ml, known] = ingredientVolumeMl(ing.amount ?? 0, ing.unit ?? '', ing.name ?? '');
    if (ml !== null) total += ml;
    if (!known) complete = false;
  }
  return { ml: round1(total), complete };
}

function capacity(item: InventoryItem): number {
  const c = Number(item.capacity_ml ?? 0);
  return Number.isFinite(c) ? c : 0;
}

function count(item: InventoryItem): number {
  return item.count === undefined || item.count === null ? 1 : Math.trunc(item.count);
}

export function scaleCeiling(
  ingredients: { amount: number; unit: string; name: string }[],
  inventory: InventoryItem[],
  headroom = HEADROOM
): Ceiling {
  const vol = recipeVolumeMl(ingredients);
  const vessels = inventory.filter((i) => VESSEL_KINDS.includes(i.kind ?? '') && capacity(i) > 0 && count(i) > 0);
  if (vessels.length === 0 || vol.ml <= 0) {
    return { max_factor: null, limiting: null, capacity_ml: null, volume_ml: vol.ml, complete: vol.complete };
  }
  let best = vessels[0];
  for (const item of vessels.slice(1)) if (capacity(item) > capacity(best)) best = item;
  const raw = (capacity(best) * headroom) / vol.ml;
  return {
    max_factor: Math.floor(raw * 10 + 1e-9) / 10,
    limiting: best.name ?? '',
    capacity_ml: capacity(best),
    volume_ml: vol.ml,
    complete: vol.complete
  };
}

function namesMatch(a: string, b: string): boolean {
  const ka = normaliseName(a);
  const kb = normaliseName(b);
  if (!ka || !kb) return false;
  return hasTerm(ka, kb) || hasTerm(kb, ka);
}

function satisfies(need: Need, item: InventoryItem): boolean {
  if ((item.kind ?? '') !== (need.kind ?? '')) return false;
  if (count(item) < 1) return false;
  if (need.name && !namesMatch(need.name, item.name ?? '')) return false;
  if (need.min_capacity_ml !== undefined && need.min_capacity_ml !== null && capacity(item) < need.min_capacity_ml) return false;
  return true;
}

/** The needs nothing in the inventory satisfies, in recipe order. */
export function missingEquipment(needs: Need[], inventory: InventoryItem[]): Need[] {
  return needs.filter((need) => !inventory.some((item) => satisfies(need, item)));
}

/**
 * The same terms as the key they will be compared against.
 *
 * The list is written the way a cook says them and compared against a *normalised* key,
 * so a term that does not survive normalisation is dead. Exactly one did not: "tongs"
 * singularises to "tong", so the one term naming the classic double-dip utensil never
 * matched its own name. "grill tongs" warned, because "grill" is also on the list.
 */
export const GF_SHARED_KEYS = GF_SHARED_TERMS.map((t) => normaliseName(t) || t);

function sharedRisk(name: string): boolean {
  const key = normaliseName(name);
  return Boolean(key) && GF_SHARED_KEYS.some((t) => hasTerm(key, t));
}

/** Needs met only by shared gear that keeps gluten around, with their step. */
export function crossContamination(needs: Need[], inventory: InventoryItem[]): Contamination[] {
  const out: Contamination[] = [];
  for (const need of needs) {
    const matches = inventory.filter((item) => satisfies(need, item));
    if (matches.length === 0 || matches.some((item) => Boolean(item.gf_dedicated))) continue;
    const name = need.name || matches[0].name || '';
    if (sharedRisk(name) || matches.some((m) => sharedRisk(m.name ?? ''))) {
      out.push({ step_index: need.step_index ?? null, kind: need.kind ?? '', name });
    }
  }
  return out;
}
