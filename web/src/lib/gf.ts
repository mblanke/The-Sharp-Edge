/** The hidden-gluten audit, ported from `api/app/services/gf_audit.py` and pinned by
 *  `shared/fixtures/gf_audit.scan_ingredients.json` (CLAUDE.md §14). Powers the live
 *  editor warning and the diner constraints. GF is load-bearing (§1): before the
 *  fixture existed this mirror had drifted to a subset of the server's rules. */

import type { Ingredient } from './types';

export interface GfRule {
  term: string; // regex source, case-insensitive
  why: string;
}

export interface GfRisk {
  ingredient: string;
  term: string;
  why: string;
}

/** An ingredient matching a rule is risky unless it also matches CLEARED. */
export const GF_RULES: GfRule[] = [
  { term: 'soy sauce', why: 'usually wheat-brewed — use GF tamari' },
  { term: '\\bshoyu\\b', why: 'wheat-brewed soy sauce' },
  { term: 'worcestershire', why: 'often contains malt vinegar (US); Lea & Perrins Canada is GF' },
  { term: '\\bmalt(ed)?\\b|malt vinegar|malt extract', why: 'malt is barley' },
  { term: '\\bbarley\\b', why: 'gluten grain' },
  { term: '\\brye\\b', why: 'gluten grain' },
  { term: '\\bwheat\\b', why: 'gluten grain' },
  { term: '\\bflour\\b', why: 'wheat unless explicitly GF' },
  { term: '\\bpanko\\b|breadcrumbs?|bread crumbs?', why: 'wheat bread' },
  { term: '\\bcouscous\\b|\\bsemolina\\b|\\bfarro\\b|\\bspelt\\b|\\borzo\\b', why: 'wheat product' },
  { term: 'hoisin', why: 'commonly thickened with wheat' },
  { term: 'oyster sauce', why: 'often contains wheat' },
  { term: '\\bmiso\\b', why: 'some miso is barley-based' },
  { term: '\\bbeer\\b|\\blager\\b|\\bstout\\b|\\bale\\b', why: 'barley malt' },
  { term: '\\bseitan\\b', why: 'is wheat gluten' },
  { term: 'bouillon|broth base|stock cube', why: 'cheap bases can hide wheat' },
  { term: '\\bpaprika blend\\b|spice mix|seasoning mix', why: 'anti-caking agents can be wheat' },
  { term: 'wasabi (oil|paste|powder)', why: 'often contains wheat — check the label' }
];

const COMPILED = GF_RULES.map((r) => ({ ...r, re: new RegExp(r.term, 'i') }));

export const GF_CLEARED =
  /gluten[- ]free|\bgf\b|certified gf|tamari|rice flour|almond flour|corn flour|chickpea flour|buckwheat|potato flour|oat flour/i;

/** Risky rows — cleared phrasings pass, first matching rule wins. */
export function scanIngredients(ingredients: Pick<Ingredient, 'name' | 'note'>[]): GfRisk[] {
  const risks: GfRisk[] = [];
  for (const ing of ingredients) {
    const name = String(ing.name ?? '');
    const text = `${name} ${ing.note ?? ''}`;
    if (GF_CLEARED.test(text)) continue;
    for (const rule of COMPILED) {
      if (rule.re.test(text)) {
        risks.push({ ingredient: name, term: rule.term, why: rule.why });
        break;
      }
    }
  }
  return risks;
}

/** Names of the risky ingredients — what the editor warning shows. */
export function gfRisks(ingredients: Ingredient[]): string[] {
  return scanIngredients(ingredients).map((r) => r.ingredient);
}
