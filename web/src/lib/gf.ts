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

/** Invisible characters that a word boundary must not see. Text pasted from a web page
 *  or an OCR'd label carries zero-width spaces and soft hyphens, and they land between
 *  the letters of a gluten word — where ICU (the Swift port) suppresses the boundary
 *  entirely. Stripping them first means all three ports see the same letters. */
export const SOFT_HYPHEN = /\u00ad/g;
export const INVISIBLE = /[\u200b-\u200f\u2060\ufeff]/g;

/** A soft hyphen is a hyphenation point inside a word, so it closes up ("bar-ley" is
 *  "barley"); every other invisible separates, so it becomes a space ("wheat<ZWJ>flour"
 *  is "wheat flour", not "wheatflour"). Both readings must find the gluten. */
export function stripInvisible(text: string): string {
  // Runs of whitespace collapse to one, and that is not cosmetic: turning an invisible
  // into a space is right, but when it sits *beside* a space it leaves two, and every
  // multi-word rule stops matching — "soy<ZWSP> sauce" became "soy  sauce", which
  // `soy sauce` does not find. The first invisible fix caught the single-word case and
  // left this one, which is the commoner shape, because pasted text carries its
  // zero-width space at a word break.
  return text.replace(SOFT_HYPHEN, '').replace(INVISIBLE, ' ').replace(/\s+/g, ' ');
}

/** Risky rows — cleared phrasings pass, first matching rule wins. */
/**
 * Where one ingredient line stops describing one thing and starts describing another.
 *
 * `GF_CLEARED` used to be tested against the whole `name + note`, so a cleared phrase
 * *anywhere* in the row cleared every risk in it: "all-purpose flour, plus corn flour
 * for dusting" scanned clean. No exotic input — a comma. Splitting is deliberately
 * eager, because splitting too much reports a risk a cook dismisses and splitting too
 * little feeds a celiac gluten (CLAUDE.md section 1).
 *
 * Not a separator: parentheses. "soy sauce (certified GF)" is one thing described
 * twice, the way a note describes a name.
 */
const CLAUSE = /[,;/]|\bor\b|\bplus\b|\band\b/i;

/** The parts of an ingredient line that describe different things. */
export function clauses(text: string): string[] {
  return text
    .split(CLAUSE)
    .map((part) => part.trim())
    .filter((part) => part.length > 0);
}

export function scanIngredients(ingredients: Pick<Ingredient, 'name' | 'note'>[]): GfRisk[] {
  const risks: GfRisk[] = [];
  for (const ing of ingredients) {
    const name = String(ing.name ?? '');
    // The note qualifies the name, so it rides along with every clause of it; a note
    // that offers an alternative becomes its own clause and clears only itself.
    const seen = new Set<string>();
    for (const clause of clauses(stripInvisible(`${name} ${ing.note ?? ''}`))) {
      if (GF_CLEARED.test(clause)) continue;
      for (const rule of COMPILED) {
        if (rule.re.test(clause)) {
          if (!seen.has(rule.term)) {
            seen.add(rule.term);
            risks.push({ ingredient: name, term: rule.term, why: rule.why });
          }
          break;
        }
      }
    }
  }
  return risks;
}

/** Names of the risky ingredients — what the editor warning shows. */
export function gfRisks(ingredients: Ingredient[]): string[] {
  return scanIngredients(ingredients).map((r) => r.ingredient);
}
