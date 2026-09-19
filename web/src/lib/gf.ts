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
/**
 * The rules speak the four languages the app captures in (en/fr/de/ro).
 * They were English only, so a recipe captured in German, French or Romanian scanned clean whatever was in it.
 * German compounds, so the stems match without a trailing boundary — which is why buchweizen and reismehl are in the cleared list, checked first and per clause.
 */
/**
 * The rules speak the four languages the app captures in (en/fr/de/ro).
 * They were English only, so a recipe captured in German, French or Romanian scanned clean whatever was in it.
 * They are ASCII because the text is diacritic-folded first: JavaScript's word boundary is ASCII-only, so an accented term matches in Python and ICU and not in the browser.
 */
export const GF_RULES: GfRule[] = [
  { term: "soy sauce|soya sauce|sojaso(ss|s)e|sojasauce|sauce soja|sos de soia", why: "usually wheat-brewed — use GF tamari" },
  { term: "\\bshoyu\\b", why: "wheat-brewed soy sauce" },
  { term: "worcesters?(hire)? sauce|worcestershire", why: "often contains malt vinegar (US); Lea & Perrins Canada is GF" },
  { term: "\\bmalt(ed)?\\b|malt vinegar|malt extract|\\bmalz", why: "malt is barley" },
  { term: "\\bbarley\\b|\\bgerste|\\borge\\b|\\borz\\b", why: "gluten grain" },
  { term: "\\brye\\b|\\broggen|\\bseigle\\b|\\bsecara\\b", why: "gluten grain" },
  { term: "\\bwheat\\b|\\bweizen|\\bble\\b|\\bgrau\\b", why: "gluten grain" },
  { term: "\\bflour\\b|mehl\\b|\\bfarine\\b|\\bfaina\\b", why: "wheat unless explicitly GF" },
  { term: "\\bpanko\\b|breadcrumbs?|bread crumbs?|paniermehl|semmelbrosel|\\bchapelure\\b|\\bpesmet\\b", why: "wheat bread" },
  { term: "\\bcouscous\\b|\\bsemolina\\b|\\bfarro\\b|\\bspelt\\b|\\borzo\\b|\\bgriess\\b|\\bsemoule\\b|\\bgris\\b|\\bdinkel|\\bepeautre\\b", why: "wheat product" },
  { term: "hoisin", why: "commonly thickened with wheat" },
  { term: "oyster sauce|austernso(ss|s)e|sauce d.huitre", why: "often contains wheat" },
  { term: "\\bmiso\\b", why: "some miso is barley-based" },
  { term: "\\bbeer\\b|\\blager\\b|\\bstout\\b|\\bale\\b|\\bbier\\b|\\bbiere\\b|\\bbere\\b", why: "barley malt" },
  { term: "\\bseitan\\b", why: "is wheat gluten" },
  { term: "bouillon|broth base|stock cube|bruhwurfel|\\bbruhe\\b", why: "cheap bases can hide wheat" },
  { term: "\\bpaprika blend\\b|spice mix|seasoning mix|gewurzmischung|melange d.epices", why: "anti-caking agents can be wheat" },
  { term: "wasabi (oil|paste|powder)", why: "often contains wheat — check the label" },
  { term: "\\bbread\\b|breadstick|\\bbrioche\\b|\\bbaguette\\b|\\bcrouton|\\bcrumpet|\\bbrot\\b|\\bpain\\b|\\bpaine\\b", why: "wheat bread unless explicitly GF" },
  { term: "\\bpasta\\b(?!\\s*sauce)|\\bspaghetti\\b(?!\\s*sauce)|linguine|fettuccin|\\bpenne\\b|macaroni|lasagn|ravioli|tortellini|\\bnoodle|\\budon\\b|\\bramen\\b|\\bnudel|paste fainoase", why: "wheat pasta unless explicitly GF" },
  { term: "\\bpastry\\b|\\bphyllo\\b|\\bfilo\\b|pie crust|\\bdough\\b|\\bcroissant|\\bteig\\b", why: "wheat pastry unless explicitly GF" },
  { term: "\\broux\\b", why: "a roux is flour and fat" },
  { term: "\\bcracker|\\bpretzel|\\bmatzo|\\bmatzah\\b|\\brusk\\b", why: "wheat" },
  { term: "\\bpita\\b|\\bnaan\\b|chapati|\\bflour tortilla|\\bwrap\\b|\\bdumpling|\\bwonton|\\bgyoza\\b", why: "wheat flatbread or wrapper unless explicitly GF" },
  { term: "\\bbulgur\\b|\\bfreekeh\\b|\\beinkorn\\b|\\bemmer\\b|\\bkamut\\b|triticale|\\bdurum\\b|\\bgraham\\b|\\bvollkorn", why: "wheat grain" },
];

const COMPILED = GF_RULES.map((r) => ({ ...r, re: new RegExp(r.term, 'i') }));

/**
 * Clearing has two tiers, because one of them can be negated and the other cannot.
 * A product named in the pot — tamari, rice flour, buckwheat — clears outright; nobody writes "not tamari" as a warning.
 * A gluten-free *claim* can be reversed, and the whole list used to be one bare substring test run before the rules, so "not GF", "need a GF sub" and "nicht glutenfrei" all silenced the warning — the note a celiac household writes to mark the dangerous bottle was the suppressor.
 * The claim is removed from the clause and what is left is checked for doubt, which is what lets sans and fara count as doubt without disarming the French and Romanian clearings that contain them.
 */
export const GF_CLEARED_PRODUCT = /tamari|rice flour|almond flour|corn flour|chickpea flour|potato flour|oat flour|reismehl|mandelmehl|maismehl|kichererbsenmehl|kartoffelmehl|farine de riz|farine d.amande|farine de mais|farine de pois chiche|faina de orez|faina de porumb|buckwheat|buchweizen|sarrasin|hrisca|rice noodle|rice paper|rice pasta|glass noodle|bean thread|shirataki|corn pasta|chickpea pasta|lentil pasta|corn tortilla|lettuce wrap|rice cracker|seed cracker|zucchini noodle|courgette noodle|veggie noodle|zoodle|spiralized|palmini/i;
export const GF_CLEARED_CLAIM = /certified gf|gluten[- ]?free|glutenfrei|sans gluten|fara gluten|\bgf\b/i;
export const GF_DOUBT = /\bnot\b|\bno\b|\bnon\b|n't\b|\bwithout\b|\bunavailable\b|\bunless\b|\bneed(s|ed)?\b|\bfind\b|\bsubstitut|\bsub\b|\balternative\b|\boption\b|\binstead\b|\btbd\b|\bwhether\b|\bunsure\b|\bif\b|\bmaybe\b|\bnicht\b|\bkein|\bohne\b|\bpas\b|\baucun|\bnu\b|\bfara\b/i;

/** Whether this clause takes a risk off the table. */
export function clears(clause: string): boolean {
  // Read with the hyphen as a space too, exactly as far as the rules are.
  for (const text of new Set([clause, clause.replace(/-/g, ' ')])) {
    if (GF_CLEARED_PRODUCT.test(text)) return true;
    const claim = GF_CLEARED_CLAIM.exec(text);
    if (claim === null) continue;
    const rest = text.slice(0, claim.index) + ' ' + text.slice(claim.index + claim[0].length);
    if (!GF_DOUBT.test(rest)) return true;
  }
  return false;
}

/** Invisible characters that a word boundary must not see. Text pasted from a web page
 *  or an OCR'd label carries zero-width spaces and soft hyphens, and they land between
 *  the letters of a gluten word — where ICU (the Swift port) suppresses the boundary
 *  entirely. Stripping them first means all three ports see the same letters. */
export const SOFT_HYPHEN = /\u00ad/g;
export const INVISIBLE = /[\u200b-\u200f\u2060\ufeff]/g;

/** A soft hyphen is a hyphenation point inside a word, so it closes up ("bar-ley" is
 *  "barley"); every other invisible separates, so it becomes a space ("wheat<ZWJ>flour"
 *  is "wheat flour", not "wheatflour"). Both readings must find the gluten. */
/** `ș`/`ț` written with a cedilla instead of a comma — the same map Python uses. */
const CEDILLA: Record<string, string> = { 'ş': 'ș', 'Ş': 'Ș', 'ţ': 'ț', 'Ţ': 'Ț' };

/**
 * `services/ingredients.strip_diacritics`: "Vișinată" -> "Visinata", and ß -> ss, which
 * NFKD leaves alone. Local to this module rather than a full ingredients port, and
 * pinned end-to-end by the multilingual cases in gf_audit.scan_ingredients.json.
 */
function fold(text: string): string {
  const mapped = [...text].map((c) => CEDILLA[c] ?? c).join('');
  return mapped.replace(/ß/g, 'ss').replace(/ẞ/g, 'SS').normalize('NFKD').replace(/\p{M}/gu, '');
}

export function stripInvisible(text: string): string {
  // Runs of whitespace collapse to one, and that is not cosmetic: turning an invisible
  // into a space is right, but when it sits *beside* a space it leaves two, and every
  // multi-word rule stops matching — "soy<ZWSP> sauce" became "soy  sauce", which
  // `soy sauce` does not find. The first invisible fix caught the single-word case and
  // left this one, which is the commoner shape, because pasted text carries its
  // zero-width space at a word break.
  // Every Unicode format character, not a hand-picked seven: there are 170, and
  // U+180E hid "soy sauce" outright. `\p{Cf}` is the category Python tests for
  // with `unicodedata.category` and Swift with `generalCategory == .format`.
  return fold(text.replace(SOFT_HYPHEN, '')).replace(/\p{Cf}/gu, ' ').replace(/\s+/g, ' ');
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
const CLAUSE = /[,;\/]|\bor\b|\bplus\b|\band\b|\bund\b|\boder\b|\bet\b|\bou\b|\bsi\b|\bsau\b/i;

/** The parts of an ingredient line that describe different things. */
export function clauses(text: string): string[] {
  return text
    .split(CLAUSE)
    .map((part) => part.trim())
    .filter((part) => part.length > 0);
}

/** A literal space in a rule also matches a hyphen: "soy sauce" finds "soy-sauce". */
function hyphenated(term: string): string {
  return term.split(' ').join('[ -]');
}

export function scanIngredients(ingredients: Pick<Ingredient, 'name' | 'note'>[]): GfRisk[] {
  const risks: GfRisk[] = [];
  for (const ing of ingredients) {
    const name = String(ing.name ?? '');
    // The note qualifies the name, so it rides along with every clause of it; a note
    // that offers an alternative becomes its own clause and clears only itself.
    const seen = new Set<string>();
    const text = stripInvisible(`${name} ${ing.note ?? ''}`);
    // A hyphen means two things and both of them hid gluten: "soy-sauce" is two
    // words joined, "bar-ley" is one word a line break split. Read both.
    // A hyphen and a zero-width character are the same ambiguity: "soy-sauce" and
    // "soy<ZWSP>sauce" are two words joined; "bar-ley" and "bar<ZWSP>ley" are one word
    // split. stripInvisible renders both as a space, which finds the first and loses
    // the second. Both readings, as the soft hyphen has always had.
    const readings = [text];
    if (text.includes('-')) readings.push(text.replace(/-/g, ''));
    if (text !== `${name} ${ing.note ?? ''}`) {
      const closed = stripInvisible(`${name}${ing.note ?? ''}`).replace(/\s+/g, '');
      if (closed && !readings.includes(closed)) readings.push(closed);
    }
    for (const clause of readings.flatMap((r) => clauses(r))) {
      if (clears(clause)) continue;
      for (const rule of COMPILED) {
        if (new RegExp(hyphenated(rule.term), 'i').test(clause)) {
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

export interface GfScanned {
  rules: number;
  checked: number;
  risks: GfRisk[];
}

/**
 * What ran, over how much, and what it found.
 * `scanIngredients` returns [] for a clean recipe and [] for no recipe at all, so a screen cannot tell "eighteen rules over eleven rows, nothing found" from "nothing ran".
 * Those are not the same statement, and a cook with celiac should not be shown the same thing for both.
 */
export function scanned(ingredients: Pick<Ingredient, 'name' | 'note'>[]): GfScanned {
  const rows = ingredients.filter((i) => String(i.name ?? '').trim().length > 0);
  return { rules: GF_RULES.length, checked: rows.length, risks: scanIngredients(rows) };
}
