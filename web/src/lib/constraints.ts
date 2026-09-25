/** Who is eating, and whether a recipe is safe for them.
 *
 *  A literal port of `api/app/services/constraints.py`, pinned case-for-case by
 *  `shared/fixtures/constraints.evaluate.json` (CLAUDE.md §14). Celiac reuses the
 *  gluten audit (`gf.ts`); the other constraints are word tables on the shopping
 *  merge key (`names.ts`), clearing terms first. */

import { hasTerm } from './density';
import { blank, scanIngredients, scanSteps } from './gf';
import { normaliseName } from './names';
import type { Ingredient } from './types';

export const CONSTRAINTS = [
  'celiac', 'vegetarian', 'vegan', 'nut_free', 'dairy_free',
  'egg_free', 'shellfish_free', 'pork_free', 'alcohol_free'
] as const;

export type Constraint = (typeof CONSTRAINTS)[number];

export const CONSTRAINT_LABELS: Record<Constraint, string> = {
  celiac: 'Celiac',
  vegetarian: 'Vegetarian',
  vegan: 'Vegan',
  nut_free: 'Nut-free',
  dairy_free: 'Dairy-free',
  egg_free: 'Egg-free',
  shellfish_free: 'Shellfish-free',
  pork_free: 'Pork-free',
  alcohol_free: 'Alcohol-free'
};

const MEAT_TERMS = [
  'beef', 'steak', 'veal', 'lamb', 'mutton', 'pork', 'bacon', 'ham', 'prosciutto',
  'pancetta', 'chorizo', 'salami', 'sausage', 'pepperoni', 'chicken', 'turkey', 'duck',
  'goose', 'venison', 'rabbit', 'mince', 'lard', 'gelatin', 'gelatine', 'bone broth',
  'anchovy', 'anchovie', 'fish sauce', 'oyster sauce', 'worcestershire', 'fish',
  'salmon', 'tuna', 'cod', 'trout', 'halibut', 'haddock', 'sardine', 'mackerel',
  'shrimp', 'prawn', 'crab', 'lobster', 'clam', 'mussel', 'oyster', 'scallop', 'squid',
  'octopus', 'calamari'
];
const VEG_CLEARED = [
  'vegan', 'vegetarian', 'plant based', 'veggie', 'meat free', 'meatless',
  'oyster mushroom', 'king oyster mushroom', 'crab apple'
];
const DAIRY_TERMS = [
  'milk', 'butter', 'cream', 'cheese', 'yogurt', 'yoghurt', 'buttermilk', 'ghee', 'whey',
  'parmesan', 'parmigiano', 'cheddar', 'mozzarella', 'feta', 'ricotta', 'mascarpone',
  'creme fraiche', 'gruyere', 'gouda', 'brie', 'paneer', 'kefir', 'custard', 'ice cream',
  'condensed milk'
];
const DAIRY_CLEARED = [
  'coconut milk', 'almond milk', 'oat milk', 'soy milk', 'rice milk', 'cashew milk',
  'nut milk', 'coconut cream', 'cashew cream', 'cocoa butter', 'peanut butter',
  'almond butter', 'cashew butter', 'apple butter', 'vegan butter', 'vegan cheese',
  'dairy free', 'coconut yogurt', 'soy yogurt',
  // Named after a dairy thing without being one. Without these the app tells a vegan
  // that cream of tartar is dairy, which is how a cook learns to ignore the warnings.
  'cream of tartar', 'sunflower seed butter', 'seed butter', 'plant based butter',
  'tofu ricotta', 'vegan ricotta', 'cashew ricotta', 'shea butter', 'body butter',
  'vegan sour cream', 'coconut butter'
];
const EGG_TERMS = ['egg', 'mayonnaise', 'mayo', 'meringue', 'aioli', 'custard'];
const EGG_CLEARED = [
  'egg free', 'vegan mayonnaise', 'vegan mayo',
  // The standard egg replacers are named after the egg they replace.
  'flax egg', 'chia egg', 'egg replacer', 'egg substitute', 'vegan egg'
];
const NUT_TERMS = [
  'almond', 'walnut', 'pecan', 'cashew', 'pistachio', 'hazelnut', 'macadamia', 'pine nut',
  'peanut', 'nut', 'nuts', 'marzipan', 'praline', 'nutella', 'brazil nut', 'frangipane'
];
const NUT_CLEARED = ['nut free'];
const SHELLFISH_TERMS = [
  'shrimp', 'prawn', 'crab', 'lobster', 'clam', 'mussel', 'oyster', 'scallop', 'crayfish',
  'crawfish', 'langoustine', 'squid', 'calamari', 'octopus', 'surimi', 'imitation crab',
  'shrimp paste'
];
const SHELLFISH_CLEARED = ['oyster mushroom', 'king oyster mushroom', 'crab apple', 'oyster plant'];
const PORK_TERMS = [
  'pork', 'bacon', 'ham', 'prosciutto', 'pancetta', 'chorizo', 'salami', 'lard', 'sausage',
  'speck', 'guanciale', 'lardon', 'pepperoni', 'mortadella', 'spam'
];
const PORK_CLEARED = [
  'turkey bacon', 'chicken sausage', 'beef sausage', 'vegan sausage', 'veggie sausage',
  'turkey ham', 'lamb sausage'
];
const ALCOHOL_TERMS = [
  'wine', 'beer', 'bourbon', 'whisky', 'whiskey', 'tequila', 'rum', 'vodka', 'gin', 'brandy',
  'cognac', 'sherry', 'port', 'vermouth', 'sake', 'mirin', 'kirsch', 'marsala', 'liqueur',
  'lager', 'stout', 'ale', 'cider', 'champagne', 'prosecco', 'grappa', 'calvados', 'amaretto',
  'cointreau', 'triple sec', 'madeira', 'armagnac', 'pastis', 'ouzo', 'absinthe'
];
const ALCOHOL_CLEARED = ['vinegar', 'ginger ale', 'ginger beer', 'root beer', 'non alcoholic', 'alcohol free'];
const VEGAN_TERMS = [...MEAT_TERMS, ...DAIRY_TERMS, ...EGG_TERMS, 'honey', 'beeswax'];
const VEGAN_CLEARED = [...VEG_CLEARED, ...DAIRY_CLEARED, ...EGG_CLEARED];

/** constraint → [flagging terms, clearing terms, reason] */
const RULES: Record<Exclude<Constraint, 'celiac'>, [string[], string[], string]> = {
  vegetarian: [MEAT_TERMS, VEG_CLEARED, 'meat or fish'],
  vegan: [VEGAN_TERMS, VEGAN_CLEARED, 'animal product'],
  nut_free: [NUT_TERMS, NUT_CLEARED, 'tree nut or peanut'],
  dairy_free: [DAIRY_TERMS, DAIRY_CLEARED, 'dairy'],
  egg_free: [EGG_TERMS, EGG_CLEARED, 'egg'],
  shellfish_free: [SHELLFISH_TERMS, SHELLFISH_CLEARED, 'shellfish'],
  pork_free: [PORK_TERMS, PORK_CLEARED, 'pork'],
  alcohol_free: [ALCOHOL_TERMS, ALCOHOL_CLEARED, 'alcohol']
};

/** A recipe marked gluten-free that still names a risky ingredient is not a doubt, it is an instruction: the dish is gluten-free with the GF version of that one thing, and the rule's reason names which. Scoring it the same as "nobody ticked the box on this clean recipe" told a celiac the same thing about two states needing opposite actions. */
export const SWAP_REQUIRED = 'swap';

export const NOT_MARKED_GF = 'not marked gluten-free';
// A GF-ticked recipe with nothing scannable got the same `ok` as one where thirty-one
// rules ran over eleven rows. Zero rows checked is not a scan; it is a doubt (CLAUDE.md §1).
export const NOTHING_TO_CHECK = 'nothing to check yet';

export interface ConstraintIssue {
  constraint: string;
  ingredient: string | null;
  term: string | null;
  reason: string;
  /** `fail` cannot be served as written · `swap` can, with the gluten-free version
   *  of the named ingredient · `warn` is a doubt, not an instruction. */
  severity: 'fail' | 'swap' | 'warn';
  diners?: string[];
}

export interface ConstraintVerdict {
  verdict: 'ok' | 'warn' | 'swap' | 'fail';
  issues: ConstraintIssue[];
}

export interface RecipeForConstraints {
  gf?: boolean;
  ingredients?: Pick<Ingredient, 'name' | 'note'>[];
  steps?: { text?: string }[];
}

export function isConstraint(c: string): c is Constraint {
  return (CONSTRAINTS as readonly string[]).includes(c);
}

function wanted(constraints: string[]): Constraint[] {
  const out: Constraint[] = [];
  for (const c of constraints) if (isConstraint(c) && !out.includes(c)) out.push(c);
  return out;
}

/** `{verdict, issues}` for a recipe against constraints, checked in the order given
 *  (unknown ones ignored); issues in constraint order, then ingredient order. */
export function evaluate(recipe: RecipeForConstraints, constraints: string[]): ConstraintVerdict {
  const ingredients = recipe.ingredients ?? [];
  // The method counts. This read the ingredient rows alone, so a dish that dredges the
  // beef in flour answered "ok" for a celiac (CLAUDE.md section 1).
  const steps = recipe.steps ?? [];
  const issues: ConstraintIssue[] = [];
  for (const c of wanted(constraints)) {
    if (c === 'celiac') {
      const gf = Boolean(recipe.gf);
      const severity = gf ? SWAP_REQUIRED : 'fail';
      const risks = scanIngredients(ingredients);
      for (const r of risks) {
        issues.push({ constraint: 'celiac', ingredient: r.ingredient, term: r.term, reason: r.why, severity });
      }
      // Named by the step it is in: there is no ingredient row to point at.
      const method = scanSteps(steps);
      for (const r of method) {
        issues.push({ constraint: 'celiac', ingredient: `step ${r.step + 1}`, term: r.term, reason: r.why, severity });
      }
      if (!gf && risks.length === 0 && method.length === 0) {
        issues.push({ constraint: 'celiac', ingredient: null, term: null, reason: NOT_MARKED_GF, severity: 'warn' });
      }
      const rows = ingredients.filter((i) => !blank(String(i.name ?? ''))).length;
      const lines = steps.filter((s) => !blank(String(s.text ?? ''))).length;
      if (gf && rows === 0 && lines === 0) {
        issues.push({ constraint: 'celiac', ingredient: null, term: null, reason: NOTHING_TO_CHECK, severity: 'warn' });
      }
      continue;
    }
    const [terms, cleared, reason] = RULES[c];
    for (const ing of ingredients) {
      const name = String(ing.name ?? '');
      const key = normaliseName(name);
      if (!key || cleared.some((t) => hasTerm(key, t))) continue;
      const hit = terms.find((t) => hasTerm(key, t));
      if (hit !== undefined) issues.push({ constraint: c, ingredient: name, term: hit, reason, severity: 'fail' });
    }
  }
  // Loudest wins: fail > swap > warn > ok.
  const verdict = issues.some((i) => i.severity === 'fail')
    ? 'fail'
    : issues.some((i) => i.severity === SWAP_REQUIRED)
      ? SWAP_REQUIRED
      : issues.length
        ? 'warn'
        : 'ok';
  return { verdict, issues };
}

export interface Diner {
  name: string;
  constraints: string[];
}

/** `evaluate` over the union of the diners' constraints, each issue naming the diners
 *  it concerns. */
export function evaluateForDiners(recipe: RecipeForConstraints, diners: Diner[]): ConstraintVerdict {
  const union: string[] = [];
  const who = new Map<string, string[]>();
  for (const d of diners) {
    for (const c of d.constraints ?? []) {
      if (!isConstraint(c)) continue;
      if (!union.includes(c)) union.push(c);
      who.set(c, [...(who.get(c) ?? []), d.name ?? '']);
    }
  }
  const result = evaluate(recipe, union);
  for (const issue of result.issues) issue.diners = who.get(issue.constraint) ?? [];
  return result;
}
