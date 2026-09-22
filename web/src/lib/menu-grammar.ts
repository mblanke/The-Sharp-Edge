/** The rules a proposed menu must satisfy, checked before a suggestion is shown.
 *
 *  A literal port of `api/app/services/menu_grammar.py`, pinned case-for-case by
 *  `shared/fixtures/menu_grammar.*.json` (CLAUDE.md §14). Classifies each dish
 *  (protein, technique, heat, make-ahead), then checks the menu: slot fit, repeats,
 *  every diner's constraints, oven and hob contention, make-ahead ratio. Issues, not
 *  refusals, and a 0–100 score for re-ranking. */

import { evaluateForDiners, type Diner } from './constraints';
import { hasTerm } from './density';
import { portionFactor, type Slot } from './menu-structure';
import { normaliseName } from './names';

export const PROTEIN_GROUPS: [string, string[]][] = [
  ['beef', ['beef', 'steak', 'brisket', 'oxtail', 'short rib', 'ground beef', 'mince']],
  ['veal', ['veal']],
  ['pork', ['pork', 'bacon', 'ham', 'prosciutto', 'pancetta', 'chorizo', 'salami', 'sausage',
    'pepperoni', 'guanciale', 'lardon']],
  ['lamb', ['lamb', 'mutton']],
  ['poultry', ['chicken', 'turkey', 'duck', 'goose', 'poussin', 'quail']],
  ['game', ['venison', 'rabbit', 'boar', 'pheasant', 'partridge']],
  ['fish', ['fish', 'salmon', 'tuna', 'cod', 'trout', 'halibut', 'haddock', 'sardine',
    'mackerel', 'anchovy', 'anchovie', 'sea bass', 'bass', 'snapper', 'sole', 'monkfish']],
  ['shellfish', ['shrimp', 'prawn', 'crab', 'lobster', 'clam', 'mussel', 'oyster', 'scallop',
    'squid', 'octopus', 'calamari', 'crayfish', 'langoustine']],
  ['egg', ['egg']],
  ['cheese', ['cheese', 'parmesan', 'cheddar', 'mozzarella', 'feta', 'ricotta', 'gruyere',
    'brie', 'goat cheese', 'halloumi', 'paneer', 'burrata']],
  ['legume', ['lentil', 'chickpea', 'bean', 'tofu', 'tempeh']]
];
export const PROTEIN_SKIP = ['stock', 'broth', 'bouillon', 'sauce', 'worcestershire', 'paste', 'powder'];

export type Heat = 'oven' | 'hob' | 'grill' | 'none';

/** [technique, terms on step text, heat, make-ahead friendly]. Order breaks ties. */
export const TECHNIQUES: [string, string[], Heat, boolean][] = [
  ['braise', ['braise', 'braised', 'braising', 'stew', 'stewed', 'stewing', 'simmer', 'simmered',
    'simmering'], 'hob', true],
  ['roast', ['roast', 'roasted', 'roasting'], 'oven', false],
  ['bake', ['bake', 'baked', 'baking'], 'oven', true],
  ['grill', ['grill', 'grilled', 'grilling', 'barbecue', 'barbecued', 'bbq', 'broil', 'broiled',
    'char'], 'grill', false],
  ['fry', ['fry', 'fried', 'frying', 'saute', 'sauteed', 'sauteing', 'sear', 'seared', 'searing',
    'pan fry', 'deep fry', 'stir fry', 'stir fried', 'brown', 'browned'], 'hob', false],
  ['poach', ['poach', 'poached', 'poaching'], 'hob', true],
  ['steam', ['steam', 'steamed', 'steaming'], 'hob', false],
  ['boil', ['boil', 'boiled', 'boiling', 'blanch', 'blanched'], 'hob', false],
  ['confit', ['confit'], 'oven', true],
  ['sous vide', ['sous vide'], 'hob', true],
  ['smoke', ['smoke', 'smoked', 'smoking'], 'grill', true],
  ['raw', ['raw', 'ceviche', 'tartare', 'carpaccio', 'crudo', 'marinate', 'marinated', 'chill',
    'chilled', 'refrigerate'], 'none', true]
];

/** Which recipe categories fit a slot. Empty means any. */
export const SLOT_CATEGORIES: Record<string, string[]> = {
  amuse: ['Appetizers & Preserves', 'Sauces & Salsas', 'Salads', 'Sides', 'Soups & Stews'],
  appetizer: ['Appetizers & Preserves', 'Salads', 'Soups & Stews', 'Sides', 'Pasta', 'Sandwiches'],
  soup: ['Soups & Stews'],
  salad: ['Salads'],
  fish: ['Entrées', 'Appetizers & Preserves', 'Pasta'],
  intermezzo: ['Drinks', 'Baking & Desserts', 'Sauces & Salsas'],
  main: ['Entrées', 'Pasta', 'Sandwiches'],
  cheese: [],
  dessert: ['Baking & Desserts', 'Breakfast'],
  mignardises: ['Baking & Desserts']
};

export const MAKE_AHEAD_TARGETS: Record<string, number> = { none: 0, some: 0.3, mostly: 0.6, all: 1 };

export interface Dish {
  slug?: string;
  title?: string;
  category?: string;
  gf?: boolean;
  ingredients?: { name: string; note?: string }[];
  steps?: { text: string }[];
  make_ahead?: boolean | null;
}

export interface Course {
  slot: Pick<Slot, 'type' | 'portion'> & { label?: string };
  recipe: Dish;
}

export interface Facts {
  protein: string | null;
  technique: string | null;
  heat: Heat;
  make_ahead: boolean;
}

export interface MenuIssue {
  code: string;
  /** `swap` rides through from the celiac check: a course that needs the gluten-free version of one ingredient is an instruction to the cook, not a menu that fails to hold together, so it does not count toward `fails`. */
  severity: 'fail' | 'swap' | 'warn';
  index?: number;
  message: string;
}

export interface MenuCheck {
  score: number;
  issues: MenuIssue[];
  courses: Facts[];
}

function stepKey(text: string): string {
  return text
    .toLowerCase()
    .normalize('NFKD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/[^a-z0-9]+/g, ' ')
    .trim();
}

export function proteinOf(ingredients: { name: string }[]): string | null {
  for (const ing of ingredients) {
    const key = normaliseName(String(ing.name ?? ''));
    if (!key || PROTEIN_SKIP.some((s) => hasTerm(key, s))) continue;
    for (const [group, terms] of PROTEIN_GROUPS) {
      if (terms.some((t) => hasTerm(key, t))) return group;
    }
  }
  return null;
}

export function techniqueOf(steps: { text: string }[]): string | null {
  const counts = new Map<string, number>(TECHNIQUES.map(([n]) => [n, 0]));
  for (const step of steps) {
    const words = stepKey(String(step.text ?? '')).split(' ').filter(Boolean);
    for (const [name, terms] of TECHNIQUES) {
      for (const term of terms) {
        const tw = term.split(' ');
        for (let i = 0; i + tw.length <= words.length; i++) {
          let ok = true;
          for (let j = 0; j < tw.length; j++) if (words[i + j] !== tw[j]) { ok = false; break; }
          if (ok) counts.set(name, (counts.get(name) ?? 0) + 1);
        }
      }
    }
  }
  let best: string | null = null;
  let bestN = 0;
  for (const [name] of TECHNIQUES) {
    const n = counts.get(name) ?? 0;
    if (n > bestN) { best = name; bestN = n; }
  }
  return best;
}

export function classify(recipe: Dish): Facts {
  const technique = techniqueOf(recipe.steps ?? []);
  let heat: Heat = 'none';
  let ahead = false;
  for (const [name, , h, a] of TECHNIQUES) if (name === technique) { heat = h; ahead = a; break; }
  if (recipe.make_ahead !== undefined && recipe.make_ahead !== null) ahead = Boolean(recipe.make_ahead);
  return { protein: proteinOf(recipe.ingredients ?? []), technique, heat, make_ahead: ahead };
}

export function fitsSlot(slotType: string, category: string, protein: string | null): boolean {
  const allowed = SLOT_CATEGORIES[slotType];
  if (allowed === undefined) return false;
  if (allowed.length === 0) return true;
  if (!allowed.includes(category)) return false;
  if (slotType === 'fish') return protein === 'fish' || protein === 'shellfish';
  return true;
}

/** How many base servings a slot needs for this many diners. */
export function servingsFor(portion: string, diners: number): number {
  if (diners < 1) return 0;
  return Math.max(1, Math.floor(diners * portionFactor(portion) + 0.5));
}

export function checkMenu(
  courses: Course[],
  diners: Diner[] = [],
  equipment: { ovens?: number; burners?: number } = {},
  makeAhead = 'none'
): MenuCheck {
  const ovens = Math.trunc(equipment.ovens ?? 1);
  const burners = Math.trunc(equipment.burners ?? 4);
  const issues: MenuIssue[] = [];
  const facts: Facts[] = [];
  courses.forEach((course, i) => {
    const recipe = course.recipe ?? {};
    const slot = course.slot ?? { type: '', portion: '' };
    const c = classify(recipe);
    facts.push(c);
    if (!fitsSlot(String(slot.type ?? ''), String(recipe.category ?? ''), c.protein)) {
      issues.push({ code: 'slot-fit', severity: 'warn', index: i, message: `${recipe.title ?? 'This dish'} is not a ${slot.type} course.` });
    }
  });
  const seen = new Map<string, number>();
  facts.forEach((c, i) => {
    const p = c.protein;
    if (p && !['egg', 'cheese', 'legume'].includes(p)) {
      if (seen.has(p)) issues.push({ code: 'protein-repeat', severity: 'warn', index: i, message: `${p} again after course ${(seen.get(p) ?? 0) + 1}.` });
      else seen.set(p, i);
    }
  });
  for (let i = 1; i < facts.length; i++) {
    const t = facts[i].technique;
    if (t && t === facts[i - 1].technique) issues.push({ code: 'technique-repeat', severity: 'warn', index: i, message: `Two ${t} courses in a row.` });
  }
  if (diners.length) {
    courses.forEach((course, i) => {
      const recipe = course.recipe ?? {};
      // `steps` too: this rebuilt the recipe by hand and left the method out, so a
      // GF-ticked dish that dredges the beef in flour scored a clean menu.
      const result = evaluateForDiners(
        { gf: recipe.gf, ingredients: recipe.ingredients ?? [], steps: recipe.steps ?? [] },
        diners
      );
      for (const issue of result.issues) {
        const who = (issue.diners ?? []).join(', ');
        issues.push({ code: 'constraint', severity: issue.severity, index: i, message: `${issue.ingredient ?? 'This course'}: ${issue.reason} (${who}).` });
      }
    });
  }
  for (let i = 1; i < facts.length; i++) {
    if (facts[i].heat === 'oven' && facts[i - 1].heat === 'oven' && ovens < 2) {
      issues.push({ code: 'oven-contention', severity: 'warn', index: i, message: 'Two oven courses in a row with one oven.' });
    }
  }
  let run = 0;
  facts.forEach((c, i) => {
    run = c.heat === 'hob' ? run + 1 : 0;
    if (run > burners) {
      issues.push({ code: 'hob-contention', severity: 'warn', index: i, message: `More consecutive hob courses than burners (${burners}).` });
      run = 0;
    }
  });
  const target = MAKE_AHEAD_TARGETS[makeAhead] ?? 0;
  if (courses.length && target > 0) {
    const ratio = facts.filter((c) => c.make_ahead).length / courses.length;
    if (ratio + 1e-9 < target) {
      issues.push({ code: 'make-ahead', severity: 'warn', message: `${Math.round(ratio * 100)}% of the menu can be made ahead; you asked for ${makeAhead}.` });
    }
  }
  const fails = issues.filter((i) => i.severity === 'fail').length;
  const warns = issues.length - fails;
  return { score: Math.max(0, 100 - 40 * fails - 10 * warns), issues, courses: facts };
}
