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
  { term: "soy sauce|soya sauce|sojaso(ss|s)e|sojasauce|sauce soja|sos de soia", why: "usually wheat-brewed \u2014 use GF tamari" },
  { term: "\\bshoyu\\b", why: "wheat-brewed soy sauce" },
  { term: "worcesters?(hire)? sauce|worcestershire", why: "often contains malt vinegar (US); Lea & Perrins Canada is GF" },
  { term: "\\bmalt(ed|s)?\\b|malt vinegar|malt extract|\\bmalz", why: "malt is barley" },
  { term: "\\bbarley\\b|\\bgerste|\\borge\\b|\\borz\\b", why: "gluten grain" },
  { term: "\\brye\\b|\\broggen|\\bseigle\\b|\\bsecara\\b", why: "gluten grain" },
  { term: "\\bwheat\\b|\\bweizen|\\bble\\b|\\bgrau\\b", why: "gluten grain" },
  { term: "\\bflours?\\b|mehl\\b|\\bmehl|\\bfarines?\\b|\\bfaina\\b", why: "wheat unless explicitly GF" },
  { term: "\\bpanko\\b|breadcrumbs?|bread crumbs?|paniermehl|semmelbrosel|\\bchapelure\\b|\\bpesmet\\b", why: "wheat bread" },
  { term: "\\bcouscous\\b|\\bsemolina\\b|\\bfarro\\b|\\bspelt\\b|\\borzo\\b|\\bgriess\\b|\\bsemoule\\b|(?<!sel )\\bgris\\b|\\bdinkel|\\bepeautre\\b", why: "wheat product" },
  { term: "hoisin|teriyaki|\\bponzu\\b|\\bmaggi\\b|hp sauce|brown sauce|gochujang|shaoxing|kecap manis|char siu|black bean sauce|doenjang|\\bmirin\\b|\\bsukiyaki\\b|tonkatsu|okonomiyaki|yakisoba|\\bponzu\\b|sambal kecap|oyster.?flavou?red|\\bunagi sauce\\b|\\bbulldog sauce\\b", why: "commonly thickened with wheat" },
  { term: "\\bmarmite\\b|yeast extract|\\bvegemite\\b|\\bbovril\\b|brewer.?s? yeast", why: "brewer's yeast is a barley by-product" },
  { term: "cream of \\w+ soup|condensed soup|soup mix|\\bbisquick\\b|(pancake|cake|brownie|muffin|waffle|batter|baking|cornbread|falafel|tempura|scone|biscuit|bread|pastry|stuffing|gravy|batter) mix", why: "a boxed or condensed mix is wheat-thickened unless it says otherwise" },
  { term: "corn ?flakes?|bran flakes?|\\bkrispies\\b|\\bovaltine\\b|\\bhorlicks\\b|\\bweetabix\\b|\\bmuesli\\b|\\bgranola\\b", why: "breakfast cereals are sweetened with barley malt" },
  { term: "\\bgravy\\b|\\bbisto\\b", why: "gravy is thickened with flour unless it says otherwise" },
  { term: "oyster sauce|austernso(ss|s)e|sauce d.huitre", why: "often contains wheat" },
  { term: "\\bmiso\\b", why: "some miso is barley-based" },
  { term: "\\bbeers?\\b|\\blagers?\\b|\\bstouts?\\b|\\bales?\\b|\\bporters?\\b|\\bpilsner|\\bipa\\b|\\bshandy\\b|hefeweizen|witbier|\\bbier\\b|\\bbiere\\b|\\bbere\\b", why: "barley malt" },
  { term: "\\bseitan\\b", why: "is wheat gluten" },
  { term: "bouillon|broth base|stock cube|bruhwurfel|\\bbruhe\\b", why: "cheap bases can hide wheat" },
  { term: "\\bpaprika blends?\\b|spice mix|seasoning mix|gewurzmischung|melange d.epices", why: "anti-caking agents can be wheat" },
  { term: "wasabi (oil|paste|powder)", why: "often contains wheat \u2014 check the label" },
  { term: "\\bbreads?\\b|breadstick|\\bbrioches?\\b|\\bbaguettes?\\b|\\bcrouton|\\bcrumpet|\\bbagel|\\bsourdough\\b|\\bciabatta\\b|\\bfocaccia\\b|\\bpumpernickel\\b|bread\\b|\\bchallah\\b|\\bbrioche\\b|\\bbuns?\\b|\\brolls\\b|\\bmuffins?\\b|\\bscones?\\b|\\b(kaiser|hoagie|sub|dinner|crusty|bread|sandwich|brioche|hot dog|burger|hamburger|onion|potato|sesame|milk|bread) rolls?\\b|brot\\b|\\bsemmel|\\bbrotchen\\b|\\bknodel\\b|\\bzwieback\\b|\\bpain\\b|\\bpaine\\b", why: "wheat bread unless explicitly GF" },
  { term: "\\bpasta\\b(?!\\s*sauce)|\\bpastina\\b|\\bspaghetti\\b(?!\\s*sauce)|linguin|fettuccin|fettucin|\\bpenne\\b|macaroni|lasagn|ravioli|tortellin|tortelloni|\\bshells\\b|\\bbow ?ties?\\b|\\belbows\\b|\\bnoodle|\\budon\\b|\\bramen\\b|\\bsoba\\b|\\bnudel|\\bspa(e)?tzle\\b|paste fainoase|rigatoni|fusilli|farfall|tagliatelle|pappardelle|vermicelli|\\bgnocch|\\bziti\\b|bucatini|orecchiette|rotini|conchiglie|cavatappi|capellini|angel hair|cannelloni|manicotti|gemelli|campanelle|paccheri|casarecce|\\btrofie\\b|ditalini|agnolotti|cappelletti|\\bfideo\\b|\\bstelline\\b|\\bmafalde\\b|\\bbaked ziti\\b|\\bcouscous\\b|\\bteigwaren\\b|\\bnouille|\\bpates\\b|\\bschnitzel\\b", why: "wheat pasta unless explicitly GF" },
  { term: "\\bpastr(y|ies)\\b|\\bphyllo\\b|\\bfilo\\b|pie crust|\\bdoughs?\\b|\\bcroissant|\\bteig\\b|\\bbatters?\\b|\\bstuffing\\b|\\bbiscuit", why: "wheat pastry unless explicitly GF" },
  { term: "\\broux\\b", why: "a roux is flour and fat" },
  { term: "\\bbreaded\\b|\\bbreading\\b|\\bbatter.?(ed|fried)\\b|fish sticks?|fish fingers?|\\bschnitzel\\b|\\btempura\\b|\\bkatsu\\b|\\bmilanese\\b", why: "a crumb or batter coating is wheat unless explicitly GF" },
  { term: "\\bcracker|\\bpretzel|\\bmatzo|\\bmatzah\\b|\\brusks?\\b|\\bcookies?\\b|\\bbrownies?\\b|ladyfinger|\\bwafers?\\b|\\bshortbread\\b|\\bbiscotti\\b|sponge cake|pound cake|angel food cake|sponge fingers?|\\bsavoiardi\\b|\\bgenoise\\b|\\bmadeleine|\\bbiscuits?\\b|\\bfruitcake\\b|\\bshortcake\\b|\\bcupcakes?\\b|\\bdoughnut|\\bdonut|\\bcake mix\\b", why: "wheat" },
  { term: "pie crust|pie shell|pizza crust|pizza base|pizza dough|tart shell|pastry case|graham crust|\\bcrepes?\\b|\\bcrepe\\b|\\bwaffles?\\b|\\bpierogi|\\bblini\\b|\\bblintz", why: "wheat pastry or batter unless explicitly GF" },
  { term: "\\bpitas?\\b|\\bnaans?\\b|chapati|\\bflour tortilla|\\btortillas?\\b|\\bwraps?\\b|\\bwrapper|\\bdumpling|\\bwonton|\\bgyoza\\b|\\broti\\b|\\bparatha|\\bpuri\\b|\\blavash\\b|\\binjera\\b", why: "wheat flatbread or wrapper unless explicitly GF" },
  { term: "\\bbulgur\\b|\\bfreekeh\\b|\\beinkorn\\b|\\bemmer\\b|\\bkamut\\b|triticale|\\bdurum\\b|\\bgraham\\b|\\bvollkorn|\\bmaida\\b|\\batta\\b|\\bfarina\\b|\\btabbouleh\\b|\\btabouli\\b|\\bseitan\\b", why: "wheat grain" },
];

const COMPILED = GF_RULES.map((r) => ({ ...r, re: new RegExp(r.term, 'i') }));

/**
 * Clearing has two tiers, because one of them can be negated and the other cannot.
 * A product named in the pot — tamari, rice flour, buckwheat — clears outright; nobody writes "not tamari" as a warning.
 * A gluten-free *claim* can be reversed, and the whole list used to be one bare substring test run before the rules, so "not GF", "need a GF sub" and "nicht glutenfrei" all silenced the warning — the note a celiac household writes to mark the dangerous bottle was the suppressor.
 * The claim is removed from the clause and what is left is checked for doubt, which is what lets sans and fara count as doubt without disarming the French and Romanian clearings that contain them.
 */
export const GF_CLEARED_PRODUCT = /\btamari\b|rice flour|almond flour|corn flour|chickpea flour|potato flour|oat flour|buckwheat flour|sorghum flour|teff flour|millet flour|tapioca flour|cassava flour|coconut flour|quinoa flour|amaranth flour|\barrowroot|gram flour|besan\b|masa harina|\bcornmeal|\bpolenta\b|\bcornstarch|corn starch|potato starch|tapioca starch|\bxanthan\b|\bpsyllium\b|reismehl|mandelmehl|maismehl|kichererbsenmehl|kartoffelmehl|farine de riz|farine d.amande|farine de mais|farine de pois chiche|faina de orez|faina de porumb|buckwheat|buchweizen|sarrasin|hrisca|rice noodle|rice paper|rice pasta|glass noodle|bean thread|shirataki|rice vermicelli|mung bean vermicelli|quinoa pasta|brown rice pasta|potato gnocchi|cauliflower gnocchi|100.? buckwheat|buckwheat soba|rice cracker|rice cake|corn cake|lettuce cup|rice wrapper|summer roll|rice paper roll|ginger ale|ginger beer|root beer|birch beer|sarsaparilla|corn pasta|chickpea pasta|lentil pasta|corn tortilla|lettuce wrap|rice cracker|seed cracker|zucchini noodle|courgette noodle|veggie noodle|\bzoodle|spiralized|palmini/i;
export const GF_CLEARED_CLAIM = /certified gf|gluten[- ]?free|glutenfrei|sans gluten|fara gluten|\bgf\b/i;
export const GF_DOUBT = /\?|\bis it\b|\bcheck\b|\bverify\b|\bconfirm\b|\bprobably\b|\bmight\b|\bshould\b|\bthink\b|\bassume\b|\bsupposedly\b|\bapparently\b|\bhopefully\b|\bnot\b|\bno\b|\bnon\b|n't\b|\bwithout\b|\bunavailable\b|\bunless\b|\bneed(s|ed)?\b|\bfind\b|\bsubstitut|\bsub\b|\balternative\b|\boption\b|\binstead\b|\btbd\b|\bwhether\b|\bunsure\b|\bif\b|\bmaybe\b|\bout of\b|\bran out\b|\bnicht\b|\bkein|\bohne\b|\bpas\b|\baucun|\bnu\b|\bfara\b/i;

/**
 * Whether `pattern` clears `text`: the term is there, and nothing around it doubts it.
 *
 * The doubt test used to guard the claim tier only — the product tier returned true on
 * the first line of `clears`, before doubt was considered — on the reasoning that nobody
 * writes "not tamari" as a warning. A celiac household writes exactly that: "soy sauce"
 * noted "out of tamari", "all-purpose flour" noted "do not use rice flour". A product is
 * a noun and a claim is an assertion, but a *sentence* around either one can reverse it,
 * and the sentence is what a cook types. One test, both tiers.
 */
export function clearedBy(pattern: RegExp, clause: string, context?: string): boolean {
  const found = pattern.exec(clause);
  if (found === null) return false;
  // Doubt is read over the whole line, not just the clause the term sits in. The
  // splitter exists so a cleared *term* in one clause cannot clear another — but it was
  // also separating a doubt word from the claim it doubts, so a comma disarmed it:
  // "gluten free, but not the one we have" cleared. A term still clears only its own
  // clause; only the doubt test widens.
  const rest = (context ?? clause).replace(found[0], ' ');
  return !GF_DOUBT.test(rest);
}

/**
 * A cleared product, plus the rest of the word it starts — longest alternative first,
 * because alternation is leftmost-first and `buckwheat` before `buckwheat soba` left
 * "soba" behind. A literal space matches a hyphen, as it does in a rule.
 */
export const GF_CLEARED_PRODUCT_WORD = new RegExp(
  '(?:' +
    GF_CLEARED_PRODUCT.source
      .split('|')
      .sort((a, b) => b.length - a.length)
      .map(hyphenated)
      .join('|') +
    ')\\w*',
  'gi'
);

/**
 * `text` with every cleared product taken out of it.
 *
 * A cleared product used to clear the whole clause it sat in, so it vouched for
 * everything beside it: "Toss the rice noodles in oyster sauce" and "buckwheat pancake
 * mix" both scanned clean. A product is evidence about itself and nothing else.
 */
/**
 * `text` with every gluten-free claim taken out of it — used to ask whether a qualifier
 * *doubts* anything, without the claim's own words counting as their own answer
 * ("fara gluten" contains `fara`, which is doubt).
 */
export function withoutClaims(text: string): string {
  return text.replace(new RegExp(GF_CLEARED_CLAIM.source, 'gi'), ' ');
}

export function withoutProducts(text: string): string {
  return text.replace(GF_CLEARED_PRODUCT_WORD, ' ');
}

/** Whether this clause takes a risk off the table. */
export function clears(clause: string, context?: string): boolean {
  // Read with the hyphen as a space too, exactly as far as the rules are. Both tiers are
  // tried even when the first is blocked by doubt: "faina de orez fara gluten" has a
  // product with `fara` beside it *and* a claim that survives, and the claim clears it.
  const line = context ?? clause;
  for (const [text, seen] of [[clause, line], [clause.replace(/-/g, ' '), line.replace(/-/g, ' ')]]) {
    if (clearedBy(GF_CLEARED_CLAIM, text, seen)) return true;
  }
  return false;
}

/**
 * Whether this aside asserts that the *name* beside it is gluten-free.
 *
 * Only the claim tier travels across the gap between a name and something qualifying
 * it. A claim is an assertion about an ingredient; a product word is a second noun, and
 * in an aside it has three readings the row gives no way to tell apart: "soy sauce /
 * tamari" is a replacement, "all-purpose flour / rice flour for dusting" is a second
 * ingredient, "soy sauce / out of tamari" is a thing you have run out of. One of those
 * three is a hospital (CLAUDE.md section 1), so an aside's products clear the aside's
 * own clauses and nothing else.
 *
 * And a claim needs a subject. "soy sauce (or tamari for gluten-free)" — a real line in
 * this notebook — claims gluten-free *about the tamari*, and letting it travel would
 * silence the soy sauce beside it. So the claim travels only when what is left of its
 * clause names no other ingredient: no cleared product, and no rule term either.
 */
/**
 * Words a gluten-free claim may be surrounded by and still be about the name beside it.
 *
 * This asked the opposite question — "does the rest name another ingredient?" — against
 * the two food vocabularies this module has, so a claim about any *other* food read as
 * subjectless and travelled: "soy sauce" noted "the mirin is gluten free" scanned clean.
 * **This enumeration fails safe**: a word missing from it costs a warning a cook
 * dismisses, where a food missing from the old test cost the warning entirely.
 */
export const GF_FILLER: ReadonlySet<string> = new Set(['100', 'a', 'aceasta', 'acest', 'all', 'an', 'and', 'are', 'asta', 'be', 'been', 'both', 'bottle', 'bought', 'box', 'brand', 'buy', 'c', 'ce', 'certified', 'cet', 'cette', 'completely', 'das', 'de', 'definitely', 'dem', 'den', 'der', 'die', 'diese', 'dieser', 'dieses', 'du', 'e', 'entirely', 'es', 'est', 'este', 'for', 'fully', 'ganz', 'get', 'got', 'guaranteed', 'had', 'has', 'have', 'i', 'in', 'is', 'ist', 'it', 'its', 'jar', 'kind', 'la', 'label', 'le', 'les', 'mine', 'of', 'on', 'one', 'ones', 'option', 'or', 'ours', 'packet', 'pct', 'percent', 'really', 's', 'sind', 'sont', 'sort', 'sunt', 'that', 'the', 'them', 'these', 'they', 'this', 'those', 'totally', 'tout', 'type', 'use', 'used', 'using', 'variety', 'verified', 'version', 'was', 'we', 'were', 'you', 'yours']);

/** Whether this text says nothing but grammar — no subject of its own. */
export function onlyFiller(text: string): boolean {
  return text
    .toLowerCase()
    .split(/[^0-9a-z]+/)
    .filter(Boolean)
    .every((token) => GF_FILLER.has(token));
}

export function qualifies(text: string): boolean {
  for (const reading of readings(text)) {
    for (const clause of clauses(reading)) {
      for (const [form, line] of [[clause, reading],
                                  [clause.replace(/-/g, ' '), reading.replace(/-/g, ' ')]]) {
        const found = GF_CLEARED_CLAIM.exec(form);
        if (found === null) continue;
        // Both tests read the whole aside, not the clause the claim sits in: a
        // separator was enough to give the claim a clause of its own with no subject.
        const rest = line.replace(found[0], ' ');
        if (GF_DOUBT.test(rest) || !onlyFiller(rest)) continue;
        return true;
      }
    }
  }
  return false;
}

/**
 * What a line says, and what it says in brackets.
 *
 * A parenthetical is a qualifier, not a second ingredient — "soy sauce (certified GF)"
 * is one thing described twice — and that was implemented by *not* splitting on it, so
 * the bracket contents sat in the same clause as the name. Which made it the note defect
 * one field over: "all-purpose flour (rice flour also works)" and "panko breadcrumbs
 * (rice flour ok)" both scanned clean. An aside is a note punctuated differently, so it
 * is treated as one: its claim qualifies the name, its products do not.
 */
const PARENTHETICAL = /\(([^)]*)\)/g;

/** The text outside the brackets, and each bracketed aside. */
export function parts(field: string): [string, string[]] {
  const asides = [...field.matchAll(PARENTHETICAL)].map((m) => m[1]);
  return [field.replace(PARENTHETICAL, ' '), asides];
}

/** Invisible characters that a word boundary must not see. Text pasted from a web page
 *  or an OCR'd label carries zero-width spaces and soft hyphens, and they land between
 *  the letters of a gluten word — where ICU (the Swift port) suppresses the boundary
 *  entirely. Stripping them first means all three ports see the same letters. */
export const SOFT_HYPHEN = /\u00ad/g;

/**
 * Whether a character breaks a word: invisible ink, a control, or a space.
 *
 * The test was `\p{Cf}`, which was the fourth attempt at hand-describing "not part of
 * the word" and still missed two kinds of character, each differently on each port.
 * Hangul fillers (U+115F, U+1160, U+3164, U+FFA0) are category *Lo* — letters — so
 * Python's and ICU's word boundary treats them as word characters and JavaScript's
 * ASCII `\w` does not: "pearl barley<U+3164>" scanned clean on the server and the iPad
 * and flagged here. The combining grapheme joiner and the variation selectors are Mn
 * with combining class zero, so Python kept them where `\p{M}` stripped them.
 *
 * `Default_Ignorable_Code_Point` is the property that means this. The control range is
 * separate because the engines disagree there too: Python's `\s` matches the C0
 * separators U+001C–U+001F and JavaScript's does not.
 */
export const IGNORABLE = /\p{Default_Ignorable_Code_Point}/u;
export const SEPARATOR = /[\p{Default_Ignorable_Code_Point}\s\u0000-\u001f\u007f-\u009f]/u;

/** Pinned against Python's transcribed range table by `gf_audit.is_separator`. */
export function isSeparator(codePoint: number): boolean {
  return SEPARATOR.test(String.fromCodePoint(codePoint));
}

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
  return mapped
    .replace(/ß/g, 'ss')
    .replace(/ẞ/g, 'SS')
    // A typographic apostrophe folds to an ASCII one: `n't` in GF_DOUBT is ASCII, and
    // every keyboard, OCR pass and paste from a web page writes U+2019, so
    // "isn’t gluten free" cleared the risk while "isn't gluten free" did not.
    .replace(/[\u2018\u2019\u02bb\u02bc\u2032\uff07]/g, "'")
    .normalize('NFKD')
    .replace(/\p{M}/gu, '');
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
  const apostrophed = text.replace(SOFT_HYPHEN, '');
  // Before the fold, not after: folding is where the ports disagreed about the
  // combining grapheme joiner and the variation selectors, and a character that is
  // already a space is a character NFKD never sees.
  const spaced = [...apostrophed].map((c) => (isSeparator(c.codePointAt(0)!) ? ' ' : c)).join('');
  return fold(spaced).replace(/\s+/g, ' ');
}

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
const CLAUSE = /[,;\/+&!]|[:.](?!\d)|\bwith\b|\bmit\b|\bavec\b|\bcu\b|\bfor\b|\bbefore\b|\bafter\b|\bfrom\b|\bexcept\b|\bbesides?\b|\bwhile\b|\bthen\b|\buntil\b|\binto\b|\bonto\b|\bin\b|\bon\b|\bover\b|\bunder\b|\bfur\b|\bvor\b|\bnach\b|\bpour\b|\bavant\b|\bapres\b|\bpentru\b|\bor\b|\bplus\b|\band\b|\bund\b|\boder\b|\bet\b|\bou\b|\bsi\b|\bsau\b/i;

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

/**
 * Every way this text could be read once the invisibles are resolved.
 *
 * A hyphen and a zero-width character are the same ambiguity: "soy-sauce" and
 * "soy<ZWSP>sauce" are two words joined; "bar-ley" and "bar<ZWSP>ley" are one word
 * split. stripInvisible renders both as a space, which finds the first and loses the
 * second. Both readings, as the soft hyphen has always had.
 */
export function readings(raw: string): string[] {
  const out: string[] = [];
  // A soft hyphen is the hyphen's ambiguity in invisible ink, so it gets the hyphen's
  // treatment: closed up ("bar-ley" is "barley") *and* opened out ("soy-sauce" is two
  // words). It was only ever closed up, so "soy<SHY>sauce" became "soysauce" and every
  // multi-word rule stopped matching.
  for (const variant of [raw, raw.replace(SOFT_HYPHEN, ' ')]) {
    const text = stripInvisible(variant);
    for (const reading of [text, text.includes('-') ? text.replace(/-/g, '') : '']) {
      if (reading && !out.includes(reading)) out.push(reading);
    }
    // Closed up, but only when a format character was actually folded into a space. The
    // test used to be `text !== raw`, which is true of any fold — a diacritic or an
    // apostrophe — so "doesn’t say gluten free" also produced "doesn'tsayglutenfree",
    // where `n't\b` has no boundary to match and the doubt vanished.
    if (IGNORABLE.test(variant)) {
      const closed = text.replace(/\s+/g, '');
      if (closed && !out.includes(closed)) out.push(closed);
    }
  }
  return out;
}

/**
 * Risky rows — cleared phrasings pass, first matching rule wins.
 *
 * **A name and its note are scanned separately.** They used to be joined with a plain
 * space and split on CLAUSE, and a plain space is not a separator, so the whole row was
 * one clause and one cleared product word anywhere in it cleared every rule in it:
 * "soy sauce / out of tamari", "all-purpose flour / rice flour for dusting" and
 * "all-purpose flour / do not use rice flour" all scanned clean. That is the
 * "all-purpose flour, plus corn flour for dusting" defect still live — the earlier fix
 * only reached the phrasings that happen to contain a comma, "or", "plus" or "and".
 *
 * The name is the pot and everything else qualifies it — the note, and each bracketed
 * aside, which is a note punctuated differently — so a *claim* in a qualifier clears the
 * name (see `qualifies`) and a *product* in one does not.
 */
export function scanIngredients(ingredients: Pick<Ingredient, 'name' | 'note'>[]): GfRisk[] {
  const risks: GfRisk[] = [];
  for (const ing of ingredients) {
    const name = String(ing.name ?? '');
    const note = String(ing.note ?? '');
    const seen = new Set<string>();
    const [principal, asides] = parts(name);
    // Every qualifier kept **whole**, brackets and all: they used to be split first,
    // which put "gluten free" in one and "(check the label)" in another, so the doubt
    // never reached the claim it doubts. A bracket separates things for finding gluten
    // and joins them for doubting a claim.
    const sources = asides.filter((a) => a.trim());
    if (note.trim()) sources.push(note);
    // A claim can only vouch for a single thing. Dropping the whole principal meant one
    // bracket silenced a whole sentence: "rice noodles (gluten free) with soy sauce".
    const single = clauses(stripInvisible(principal)).length <= 1;
    // Doubt is read across **every** qualifier, not one at a time. A claim in the
    // bracket and the doubt in the note sat in different sources, so the doubt never
    // reached the claim: "soy sauce (GF)" noted "check the label" scanned clean.
    const doubted = sources.some((s) => GF_DOUBT.test(stripInvisible(withoutClaims(s))));
    const fields = single && !doubted && sources.some(qualifies) ? [] : [principal];
    // The qualifiers are scanned on their own account, and there the brackets split out
    // again, so a product inside one cannot clear the text around it.
    for (const source of sources) {
      const [head, inner] = parts(source);
      fields.push(head, ...inner);
    }
    for (const field of fields) {
      if (!field.trim()) continue;
      for (const reading of readings(field)) {
      for (const clause of clauses(reading)) {
        // `context` is the whole reading: doubt is read over the line. Every caller
        // omitted it until now, which made the widening inert in the only path used.
        if (clears(clause, reading)) continue;
        const text = withoutProducts(clause);
        for (const rule of COMPILED) {
          if (new RegExp(hyphenated(rule.term), 'i').test(text)) {
            if (!seen.has(rule.term)) {
              seen.add(rule.term);
              risks.push({ ingredient: name, term: rule.term, why: rule.why });
            }
            break;
          }
        }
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

export interface GfMethodRisk {
  step: number;
  text: string;
  term: string;
  why: string;
}

/**
 * What a *package* adds to the rules: things fine cooked from scratch that routinely
 * hide wheat once someone has jarred them. The shopping list asks about these and the
 * recipe page does not — a written decision, because that is where you hold the jar.
 * What was not decided is that a recipe page should print "nothing found" over a row
 * its own shopping list flags, so the page names them instead (CLAUDE.md §1).
 */
export const GF_SHOP_ONLY: string[] = [
  "paprika",
  "broth",
  "stock",
  "tomato paste",
  "tamari",
  "vinegar",
  "mustard",
  "curry powder",
  "spice blend",
  "seasoning",
  "sausage",
  "bacon",
  "imitation crab",
  "surimi",
  "oats",
  "bbq sauce",
  "barbecue sauce",
  "coleslaw dressing",
];

/** Rows the shopping list would ask a label question about. Blunt on purpose: no
 *  clearing and no clause splitting — you are choosing between bottles. */
export function labelChecks(ingredients: Pick<Ingredient, 'name'>[]): string[] {
  const out: string[] = [];
  for (const ing of ingredients) {
    const name = String(ing.name ?? '');
    const probe = stripInvisible(name).toLowerCase();
    if (GF_SHOP_ONLY.some((t) => probe.includes(t)) && !out.includes(name)) out.push(name);
  }
  return out;
}

export interface GfScanned {
  rules: number;
  checked: number;
  risks: GfRisk[];
  stepsChecked: number;
  methodRisks: GfMethodRisk[];
  labelChecks: string[];
}

/**
 * Risky method steps — one entry per rule per step.
 *
 * The audit read ingredient rows and nothing else, so a recipe that dredges beef in
 * flour, thickens with a roux or finishes with a splash of soy sauce — all written in
 * the method, where a cook writes what happens rather than what to buy — scanned clean,
 * and `scanned()` reported every rule run over every row and nothing found. A
 * gluten-free ingredient list is not a gluten-free dish (CLAUDE.md section 1).
 *
 * Kept apart from `scanIngredients` rather than folded into it: a step is prose, so it
 * is likelier to mention a food without putting it in the pot ("also good on cold
 * noodles"), and a surface should be able to say *where* it found the thing.
 */
export function scanSteps(steps: { text?: string }[]): GfMethodRisk[] {
  const risks: GfMethodRisk[] = [];
  steps.forEach((step, index) => {
    const text = String(step.text ?? '');
    if (!text.trim()) return;
    for (const hit of scanIngredients([{ name: text } as never])) {
      risks.push({ step: index, text, term: hit.term, why: hit.why });
    }
  });
  return risks;
}

/**
 * What ran, over how much, and what it found.
 * `scanIngredients` returns [] for a clean recipe and [] for no recipe at all, so a screen cannot tell "eighteen rules over eleven rows, nothing found" from "nothing ran".
 * Those are not the same statement, and a cook with celiac should not be shown the same thing for both.
 */
export function scanned(
  ingredients: Pick<Ingredient, 'name' | 'note'>[],
  steps: { text?: string }[] = []
): GfScanned {
  const rows = ingredients.filter((i) => String(i.name ?? '').trim().length > 0);
  const lines = steps.filter((s) => String(s.text ?? '').trim().length > 0);
  return {
    rules: GF_RULES.length,
    checked: rows.length,
    risks: scanIngredients(rows),
    // What the method said, counted separately, because "nothing found" over eleven
    // ingredients is a different statement from "nothing found" over the dish.
    stepsChecked: lines.length,
    methodRisks: scanSteps(lines),
    // And what the shopping list will ask about, so "nothing found" cannot read as the
    // app's final word when the app's own list disagrees with it.
    labelChecks: labelChecks(rows)
  };
}
