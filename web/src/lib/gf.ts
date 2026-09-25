/** The hidden-gluten audit, ported from `api/app/services/gf_audit.py` and pinned by
 *  `shared/fixtures/gf_audit.scan_ingredients.json` (CLAUDE.md §14). Powers the live
 *  editor warning and the diner constraints. GF is load-bearing (§1): before the
 *  fixture existed this mirror had drifted to a subset of the server's rules.
 *
 *  The vocabulary — rules, the cleared and doubt patterns, the clause splitter, the
 *  inflection class, the filler words and the shop tier — is written into this file by
 *  `api/scripts/port_gf_to_clients.py`. The logic around it is ported by hand, and the
 *  fixtures are what prove the port; a logic change needs a case that fails on the old
 *  logic (shared/fixtures/README.md). */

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

/**
 * An ingredient matching a rule is risky unless a gluten-free claim stands beside it.
 * The rules speak the four languages the app captures in (en/fr/de/ro), and they are
 * ASCII because the text is folded first: JavaScript's word boundary is ASCII-only, so
 * an accented term matches in Python and ICU and not here.
 */
export const GF_RULES: GfRule[] = [
  { term: "soy sauce|soya sauce|sauce (de |au )?so[jy]a|soja ?so(ss|s)e|soja ?sauce|sos(ul)? (de )?soia", why: "usually wheat-brewed \u2014 use GF tamari" },
  { term: "\\bshoyu\\b", why: "wheat-brewed soy sauce" },
  { term: "worcester", why: "often contains malt vinegar (US); Lea & Perrins Canada is GF" },
  { term: "\\bmalt(ed|s|e|es|ee|ees)?\\b|malt vinegar|malt extract|malz", why: "malt is barley" },
  { term: "\\bbarley\\b|gerste|graupen|\\borge\\b|\\borz(ul)?\\b|\\barpacas", why: "gluten grain" },
  { term: "\\brye\\b|roggen|\\bseigle\\b|\\bsecara\\b", why: "gluten grain" },
  { term: "\\bwheat\\b|weizen|\\bble\\b|\\bgrau(l|lui)?\\b|\\bfroment\\b|\\bgrunkern\\b", why: "gluten grain" },
  { term: "\\bflour(?!less)|mehl|\\bfarine|\\bfaina\\b", why: "wheat unless explicitly GF" },
  { term: "\\bpanko\\b|breadcrumb|bread crumb|\\bcrumb(s|ed)?\\b|\\bcrumble\\b|paniermehl|semmelbrosel|brosel|\\bpanade\\b|\\bpanier(t|te|ten|ter|tes|en|ung)\\b|\\bchapelure|\\bpesmet|\\bpanure\\b|\\bpane(e|es|ees)?\\b", why: "wheat bread" },
  { term: "\\bcouscous\\b|\\bcous cous\\b|\\bcuscus\\b|\\bsemolina\\b|\\bfarro\\b|\\bspelt\\b|\\borzo\\b|griess|\\bsemoule\\b|(?<!sel )\\bgris(ul)?\\b|dinkel|\\bepeautre\\b|\\bboulgour\\b|\\bbulgar\\b", why: "wheat product" },
  { term: "hoisin|teriyaki|\\bponzu\\b|\\bmaggi\\b|hp sauce|brown sauce|gochujang|shaoxing|kecap manis|char siu|black bean sauce|doenjang|\\bmirin\\b|\\bsukiyaki\\b|tonkatsu|okonomiyaki|yakisoba|\\bponzu\\b|sambal kecap|oyster.?flavou?red|\\bunagi sauce\\b|\\bbulldog sauce\\b", why: "commonly thickened with wheat" },
  { term: "\\bmarmite\\b|yeast extract|\\bvegemite\\b|\\bbovril\\b|brewer.?s? yeast", why: "brewer's yeast is a barley by-product" },
  { term: "cream of \\w+ soup|condensed soup|soup mix|\\bbisquick\\b|(pancake|cake|brownie|muffin|waffle|batter|baking|cornbread|falafel|tempura|scone|biscuit|bread|pastry|stuffing|gravy|batter) mix", why: "a boxed or condensed mix is wheat-thickened unless it says otherwise" },
  { term: "corn ?flakes?|bran flakes?|\\bkrispies\\b|\\bovaltine\\b|\\bhorlicks\\b|\\bweetabix\\b|\\bmuesli\\b|\\bgranola\\b", why: "breakfast cereals are sweetened with barley malt" },
  { term: "\\bgravy\\b|\\bbisto\\b|\\bbechamel|\\bveloute\\b|\\bespagnole\\b|\\bmornay\\b|sauce blanche|white sauce", why: "gravy is thickened with flour unless it says otherwise" },
  { term: "oyster sauce|austernso(ss|s)e|sauce (d.|aux? )huitres?", why: "often contains wheat" },
  { term: "\\bmiso\\b", why: "some miso is barley-based" },
  { term: "\\bbeers?\\b|\\blagers?\\b|\\bstouts?\\b|\\bales?\\b|\\bporters?\\b|\\bpilsner|\\bipa\\b|\\bshandy\\b|hefeweizen|witbier|bier\\b|\\bbier|\\bbiere\\b|\\bbere(a)?\\b|malzbier", why: "barley malt" },
  { term: "\\bseitan\\b", why: "is wheat gluten" },
  { term: "bouillon|broth base|stock (cube|powder|pot)s?|\\boxo\\b|bruhwurfel|\\bbruhe\\b|cubes? de bouillon|cub(ul|uri|urile)? de supa|concentrat de supa", why: "cheap bases can hide wheat" },
  { term: "\\bpaprika blends?\\b|spice mix|seasoning mix|gewurzmischung|melange d.epices", why: "anti-caking agents can be wheat" },
  { term: "wasabi (oil|paste|powder)", why: "often contains wheat \u2014 check the label" },
  { term: "\\bbreads?\\b|breadstick|\\bbrioches?\\b|\\bbaguettes?\\b|\\bcrouton|\\bcrumpet|\\bbagel|\\bsourdough\\b|\\bciabatta\\b|\\bfocaccia\\b|\\bpumpernickel\\b|bread\\b|\\bchallah\\b|\\bbrioche\\b|\\bbuns?\\b|\\brolls\\b|\\bmuffins?\\b|\\bscones?\\b|\\b(kaiser|hoagie|sub|dinner|crusty|bread|sandwich|brioche|hot dog|burger|hamburger|onion|potato|sesame|milk|bread) rolls?\\b|brot(?!h)|\\bsemmel|knodel|klosse|\\bkloss\\b|\\bzwieback\\b|\\bpains?\\b|\\bpaine|\\btoasts?\\b|panettone|\\bstollen\\b|\\bbrez(el|eln|en|n)\\b|\\bbretzel|laugen|\\bcozonac|\\bfranzel|\\bchifl|\\bcovrig|\\blipi(e|a|i|ile)\\b|\\btartine", why: "wheat bread unless explicitly GF" },
  { term: "\\bpasta\\b(?!\\s*sauce)|\\bpastina\\b|\\bspaghetti\\b(?!\\s*sauce)|linguin|fettuccin|fettucin|\\bpenne\\b|macaroni|lasagn|ravioli|tortellin|tortelloni|\\bshells\\b|\\bbow ?ties?\\b|\\belbows\\b|\\bnoodle|\\budon\\b|\\bramen\\b|\\bsoba\\b|nudel|\\bspa(e)?tzle\\b|paste fainoase|rigatoni|fusilli|farfall|tagliatelle|pappardelle|vermicell|\\bgnocch|\\bziti\\b|bucatini|orecchiette|rotini|conchiglie|cavatappi|capellini|angel hair|cannelloni|manicotti|gemelli|campanelle|paccheri|casarecce|\\btrofie\\b|ditalini|agnolotti|cappelletti|\\bfideo\\b|\\bstelline\\b|\\bmafalde\\b|\\bbaked ziti\\b|\\bteigwaren\\b|\\bnouille|\\bpates\\b|\\bschnitzel\\b|\\blo mein\\b|\\bchow mein\\b|maultasche|\\bcoquillette|\\btaitei|\\bgalust|\\bgalusc|\\bcoltunas|\\bpastele\\b|\\bspaghete|\\bmacaroane|\\bfidea", why: "wheat pasta unless explicitly GF" },
  { term: "\\bpastr(y|ies)\\b|\\bphyllo\\b|\\bfilo\\b|pie crust|\\bdoughs?\\b|\\bcroissant|(?<!s)teig|\\bbatters?\\b|\\bstuffing\\b|\\bbiscuit|\\bstrudel|\\bshortcrust|puff pastry|\\bpate (feuilletee|brisee|sablee|a pizza|a tarte|a choux|a pain|a crepes?|levee|filo|phyllo)|\\bfeuillet|\\baluat|foi de placinta|\\bplacint", why: "wheat pastry unless explicitly GF" },
  { term: "\\broux\\b", why: "a roux is flour and fat" },
  { term: "\\bbreaded\\b|\\bbreading\\b|\\bbatter.?(ed|fried)\\b|fish sticks?|fish fingers?|\\bschnitzel\\b|\\btempura\\b|\\bkatsu\\b|\\bmilanese\\b", why: "a crumb or batter coating is wheat unless explicitly GF" },
  { term: "\\bcracker|\\bpretzel|\\bmatzo|\\bmatzah\\b|\\brusks?\\b|\\bcookies?\\b|\\bbrownies?\\b|ladyfinger|\\bwafers?\\b|\\bshortbread\\b|\\bbiscotti\\b|sponge cake|pound cake|angel food cake|sponge fingers?|\\bsavoiardi\\b|\\bgenoise\\b|\\bmadeleine|\\bbiscuits?\\b|\\bfruitcake\\b|\\bshortcake\\b|\\bcupcakes?\\b|\\bdoughnut|\\bdonut|\\bcake mix\\b|(?<!pan)(?<!hot)cakes?\\b|\\bpies?\\b|\\bpizza|\\btarte?s?\\b|\\bquiches?\\b|\\bgateaux?\\b|\\bgalettes?\\b|kuchen\\b|\\btorten?\\b|\\bkeks|\\bplatzchen\\b|\\bbiscott|\\bgaufres?\\b|\\bwaffel|\\bgogos|\\bpapanas|\\bpiscot|\\bnapolitane\\b|\\bchurro|\\bbeignet|\\bkrapfen\\b|\\bbuchtel|yorkshire pudding", why: "wheat" },
  { term: "pie crust|pie shell|pizza crust|pizza base|pizza dough|tart shell|pastry case|graham crust|\\bcrepes?\\b|\\bcrepe\\b|\\bwaffles?\\b|\\bpierogi|\\bblini\\b|\\bblintz|\\bpancakes?\\b|\\bhotcakes?\\b|\\bflapjacks?\\b|\\bclatit", why: "wheat pastry or batter unless explicitly GF" },
  { term: "\\bpitas?\\b|\\bnaans?\\b|chapati|\\bflour tortilla|\\btortillas?\\b|\\bwraps?\\b|\\bwrapper|\\bdumpling|\\bwonton|\\bgyoza\\b|\\broti\\b|\\bparatha|\\bpuri\\b|\\blavash\\b|\\binjera\\b", why: "wheat flatbread or wrapper unless explicitly GF" },
  { term: "\\bbulgur\\b|\\bfreekeh\\b|\\beinkorn\\b|\\bemmer\\b|\\bkamut\\b|triticale|\\bdurum\\b|\\bgraham\\b|vollkorn|\\bmaida\\b|\\batta\\b|\\bfarina\\b|\\btabbouleh\\b|\\btabouli\\b|\\bgluten\\b|wheat ?germ|wheat bran|\\bbran\\b", why: "wheat grain" },
];

/**
 * Clearing has two tiers, because one of them can be negated and the other cannot. A
 * product named in the pot — tamari, rice flour, buckwheat — clears outright; nobody
 * writes "not tamari" as a warning. A gluten-free *claim* can be reversed, so the claim
 * is removed from the clause and what is left is checked for doubt.
 */
export const GF_CLEARED_PRODUCT = /\btamari\b|rice flour|almond flour|corn flour|cornflour|chickpea flour|potato flour|oat flour|buckwheat flour|sorghum flour|teff flour|millet flour|tapioca flour|cassava flour|coconut flour|quinoa flour|amaranth flour|\barrowroot|gram flour|besan\b|masa harina|\bcornmeal|\bpolenta\b|\bcornstarch|corn starch|potato starch|tapioca starch|\bxanthan\b|\bpsyllium\b|reismehl|mandelmehl|maismehl|kichererbsenmehl|kartoffelmehl|buchweizenmehl|buchweizengrutze|buchweizenflocken|hirsemehl|teffmehl|sorghummehl|quinoamehl|kokosmehl|tapiokamehl|maniokmehl|kastanienmehl|leinsamenmehl|sojamehl|erbsenmehl|linsenmehl|amaranthmehl|hafermehl|maisstarke|kartoffelstarke|farine de riz|farine d.amande|farine de mais|farine de pois chiche|farine de sarrasin|farine de chataigne|farine de coco|farine de lentilles?|farine de quinoa|farine de millet|farine de sorgho|farine de teff|farine de manioc|farine de tapioca|fecule de mais|fecule de pomme de terre|fecule de tapioca|\bmaizena\b|faina de orez|faina de porumb|faina de hrisca|faina de migdale|faina de naut|faina de cocos|\bmalai(ul)?\b|amidon de porumb|buckwheat|buchweizen|sarrasin|ble noir|hrisca|rice noodle|rice paper|rice pasta|glass noodle|bean thread|shirataki|rice vermicelli|mung bean vermicelli|quinoa pasta|brown rice pasta|potato gnocchi|cauliflower gnocchi|100.? buckwheat|buckwheat soba|rice cracker|rice cake|corn cake|lettuce cup|rice wrapper|summer roll|rice paper roll|reisnudel|glasnudel|reispapier|maistortilla|reiswaffel|reiscracker|vermicelles? de riz|nouilles de riz|galettes? de riz|feuilles? de riz|galettes? de sarrasin|galettes? de ble noir|pates de riz|taitei de orez|foi de orez|hartie de orez|ginger ale|ginger beer|root beer|birch beer|sarsaparilla|corn pasta|chickpea pasta|lentil pasta|corn tortilla|lettuce wrap|seed cracker|zucchini noodle|courgette noodle|veggie noodle|\bzoodle|spiralized|palmini/i;
export const GF_CLEARED_CLAIM = /certified gf|gluten[- ]?free|gluten[- ]?frei|sans gluten|fara gluten|\bgf\b|c(o)?eliac[- ]safe/i;
export const GF_DOUBT = /\?|\bis it\b|\bcheck|\bverify|\bconfirm\b|\bprobably\b|\bmight\b|\bshould\b|\bthink\b|\bassume\b|\bsupposedly\b|\bapparently\b|\bhopefully\b|\bnot\b|\bno\b|\bnon\b|n't\b|\bwithout\b|\bunavailable\b|\bunless\b|\bneed(s|ed)?\b|\bfind\b|\bsubstitut|\bsub\b|\balternative\b|\boption\b|\binstead\b|\btbd\b|\bwhether\b|\bunsure\b|\bif\b|\bmaybe\b|\bout of\b|\bran out\b|\busually\b|\bnormally\b|\bgenerally\b|\btypically\b|\bmostly\b|\blikely\b|\bpossibly\b|\bpresumably\b|\breportedly\b|\ballegedly\b|\bseems?\b|\bseemingly\b|\bperhaps\b|\bguess\b|\bhope\b|\bbelieve\b|\bdoubt|\bunclear\b|\bunknown\b|\buncertain\b|\bkind of\b|\bsort of\b|\bkinda\b|\bsorta\b|\bish\b|\bnicht\b|\bkein|\bohne\b|\bwahrscheinlich\b|\bvermutlich\b|\bvielleicht\b|\bhoffentlich\b|\beventuell\b|\bevtl\b|\bmoglicherweise\b|\bangeblich\b|\bwohl\b|\bnormalerweise\b|\bmeistens\b|\bsollten?\b|\bglaube\b|\bdenke\b|\bprufen\b|\bkontrollieren\b|\bnachsehen\b|\bunsicher\b|\bfraglich\b|\bunklar\b|\bfalls\b|\bwenn\b|\bsofern\b|\bpas\b|\baucun|\bprobablement\b|\bpeut.?etre\b|\bpossiblement\b|\bsans doute\b|\beventuellement\b|\bnormalement\b|\bgeneralement\b|\bapparemment\b|\bsupposement\b|\bdevraient?\b|\bpense\b|\bcrois\b|\bverifier\b|\bverifiez\b|\bconfirmer\b|\bincertain|\bsi\b|\bnu\b|\bfara\b|\bprobabil\b|\bposibil\b|\bpoate\b|\bcred(em)?\b|\bpresupun|\bsper(am)?\b|\bde obicei\b|\bar trebui\b|\btrebuie\b|\bverifica\b|\bverificati\b|\bde verificat\b|\bde confirmat\b|\bnesigur|\baparent\b|\bse pare\b|\bdaca\b/i;

/** A literal space in a rule also matches a hyphen: "soy sauce" finds "soy-sauce". */
function hyphenated(term: string): string {
  return term.split(' ').join('[ -]');
}

/**
 * What may follow a cleared product and still be that product: a plural, a German or
 * Romanian ending. It used to be `\w*`, so that Buchweizenmehl went whole — and so did
 * Buchweizen**brot**, whose tail is the wheat. An inflection list fails safe: a plural
 * it does not know leaves the product in place, where its own head word reports a
 * warning a cook dismisses, and never a compound tail unreported.
 */
export const GF_INFLECTION = "(?:e?s|x|e?n|er|e|ul|a|le|i|ii|ile|uri|urile)?\\b";

/**
 * A cleared product plus an inflection — longest alternative first, because
 * alternation is leftmost-first and `buckwheat` before `buckwheat soba` left "soba"
 * behind. A literal space matches a hyphen, as it does in a rule.
 */
export const GF_CLEARED_PRODUCT_WORD = new RegExp(
  '(?:' +
    GF_CLEARED_PRODUCT.source
      .split('|')
      .sort((a, b) => b.length - a.length)
      .map(hyphenated)
      .join('|') +
    ')' +
    GF_INFLECTION,
  'gi'
);

/**
 * `text` with every gluten-free claim taken out of it — used to ask whether a qualifier
 * *doubts* anything, without the claim's own words counting as their own answer
 * ("fara gluten" contains `fara`, which is doubt).
 */
export function withoutClaims(text: string): string {
  return text.replace(new RegExp(GF_CLEARED_CLAIM.source, 'gi'), ' ');
}

/**
 * `text` with every cleared product taken out of it. A cleared product used to clear the
 * whole clause it sat in, so it vouched for everything beside it: "Toss the rice noodles
 * in oyster sauce" scanned clean. A product is evidence about itself and nothing else.
 */
export function withoutProducts(text: string): string {
  return text.replace(GF_CLEARED_PRODUCT_WORD, ' ');
}

/**
 * Words a gluten-free claim may be surrounded by and still be about the name beside it.
 *
 * `qualifies` asked the opposite question — "does the rest name another ingredient?" —
 * against the two food vocabularies this module has, so a claim about any *other* food
 * read as subjectless and travelled: "soy sauce" noted "the mirin is gluten free"
 * scanned clean. **This enumeration fails safe**: a word missing from it costs a warning
 * a cook dismisses, where a food missing from the old test cost the warning entirely.
 * The same test decides whether a claim inside a name clears the term beside it (see
 * `matches`), so the units and labelling words a cook writes between the two are here.
 */
export const GF_FILLER: ReadonlySet<string> = new Set(["100", "a", "aceasta", "aceea", "aceeasi", "acela", "acelasi", "acest", "all", "also", "an", "and", "are", "art", "asta", "au", "auch", "aussi", "aux", "be", "been", "bien", "both", "bottle", "bought", "bouteille", "box", "brand", "bun", "buna", "buy", "c", "ce", "cea", "cei", "cel", "cele", "celle", "celles", "celui", "certified", "cet", "cette", "ceux", "cl", "completely", "conform", "cup", "cups", "da", "darauf", "das", "de", "definitely", "dem", "den", "der", "des", "die", "diese", "dieselbe", "dieselben", "dieser", "dieses", "dl", "doar", "drauf", "du", "e", "ecrit", "ein", "eine", "einem", "einen", "einer", "eines", "el", "entirely", "es", "est", "este", "eticheta", "etikett", "etiquette", "fel", "fine", "flasche", "for", "fully", "g", "ganz", "genre", "get", "glas", "gleich", "good", "got", "guaranteed", "gut", "had", "has", "have", "i", "in", "indique", "is", "ist", "it", "item", "its", "ja", "jar", "just", "kg", "kind", "l", "la", "label", "labeled", "labelled", "laut", "lb", "lbs", "le", "les", "made", "make", "marca", "marke", "marked", "marque", "meme", "memes", "mentionne", "mg", "mine", "ml", "niste", "numai", "nur", "o", "of", "ok", "okay", "on", "one", "ones", "only", "option", "or", "oui", "ours", "oz", "pachet", "pack", "packet", "packung", "paquet", "pc", "pcs", "pct", "percent", "pkg", "printed", "product", "read", "reads", "really", "s", "said", "same", "say", "says", "schon", "scrie", "selbe", "selben", "selon", "seulement", "sind", "sont", "sort", "sorte", "stamped", "steht", "sticla", "still", "stuff", "sunt", "tb", "tbs", "tbsp", "that", "the", "them", "these", "they", "thing", "this", "those", "tip", "tl", "totally", "tout", "ts", "tsp", "type", "un", "une", "use", "used", "using", "variety", "verified", "version", "was", "we", "welche", "welcher", "welches", "were", "yes", "you", "yours"]);

/** Whether this text says nothing but grammar — no subject of its own. A bare number is
 *  grammar too: "gluten-free 1:1 flour" is one thing. */
export function onlyFiller(text: string): boolean {
  return text
    .toLowerCase()
    .split(/[^0-9a-z]+/)
    .filter(Boolean)
    .every((token) => GF_FILLER.has(token) || /^\d+$/.test(token));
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
 * silence the soy sauce beside it. So the claim travels only when what is left of the
 * aside is filler.
 */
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
 * one field over: "all-purpose flour (rice flour also works)" scanned clean. An aside is
 * a note punctuated differently, so it is treated as one: its claim qualifies the name,
 * its products do not.
 *
 * Every bracket is a bracket. Only ASCII parentheses were, so "soy sauce [gluten-free
 * tamari]", the full-width （） a CJK keyboard writes, «», and a bracket nobody closed
 * all left the aside *inside* the name, where its claim vouched for the soy sauce beside
 * it. An unclosed bracket runs to the end of the line, which is what the cook meant.
 */
const PARENTHETICAL = /\(([^)]*)\)/g;
const BRACKETS: Record<string, string> = {
  '[': '(', ']': ')', '{': '(', '}': ')', '\uff08': '(', '\uff09': ')',
  '\uff3b': '(', '\uff3d': ')', '\uff5b': '(', '\uff5d': ')', '\u00ab': '(', '\u00bb': ')',
  '\u300c': '(', '\u300d': ')', '\u300e': '(', '\u300f': ')', '\u3010': '(', '\u3011': ')',
  '\u3008': '(', '\u3009': ')', '\u300a': '(', '\u300b': ')', '\u27e8': '(', '\u27e9': ')',
  '\u2039': '(', '\u203a': ')'
};

/** The text outside the brackets, and each bracketed aside. */
export function parts(field: string): [string, string[]] {
  const normalised = [...field].map((c) => BRACKETS[c] ?? c).join('');
  const asides = [...normalised.matchAll(PARENTHETICAL)].map((m) => m[1]);
  let head = normalised.replace(PARENTHETICAL, ' ');
  const opened = head.indexOf('(');
  if (opened >= 0) {
    asides.push(head.slice(opened + 1));
    head = head.slice(0, opened);
  }
  return [head.replace(/\)/g, ' '), asides];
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

/** `ș`/`ț` written with a cedilla instead of a comma — the same map Python uses. */
const CEDILLA: Record<string, string> = { 'ş': 'ș', 'Ş': 'Ș', 'ţ': 'ț', 'Ţ': 'Ț' };

/**
 * Letters that survive NFKD and are not what an ASCII rule can see: œ, æ, ø, ð, þ, đ, ł
 * and ı have no decomposition, so "cœliaque" never became "coeliaque" and — worse —
 * three engines then disagreed about the boundary beside them. This port read "GFœ" as
 * the claim "GF" with nothing after it and cleared the soy sauce beside it; Python and
 * ICU read it as one word and did not. Python's `re.IGNORECASE` alone knows that ı is i.
 * These are spelled out, in the one place all three fold.
 */
const LATIN_FOLD: Record<string, string> = {
  '\u0153': 'oe', '\u0152': 'OE', '\u00e6': 'ae', '\u00c6': 'AE', '\u00f8': 'o',
  '\u00d8': 'O', '\u0111': 'd', '\u0110': 'D', '\u0142': 'l', '\u0141': 'L',
  '\u00f0': 'd', '\u00d0': 'D', '\u00fe': 'th', '\u00de': 'TH', '\u0127': 'h',
  '\u0126': 'H', '\u014b': 'n', '\u014a': 'N', '\u0167': 't', '\u0166': 'T',
  '\u0131': 'i', '\u0138': 'k', '\u017f': 's'
};
/** Every dash a keyboard, Word, Notes or a PDF writes, read as the ASCII hyphen — which
 *  is read both ways. Only the ASCII one was, so U+2011, U+2010, the en and em dashes
 *  and the minus each hid every multi-word term outright, on all three ports at once. */
const DASHES = /[\u2010\u2011\u2012\u2013\u2014\u2015\u2027\u2043\u2212\u2e3a\u2e3b]+|-{2,}/g;
const LETTER_OR_DIGIT = /[\p{L}\p{N}]/u;

/**
 * A letter or a digit from a script no rule is written in. What is left after folding is
 * either ASCII or a symbol every engine agrees is not a word character — except a letter
 * from another script, which Python and ICU count as part of a word and JavaScript does
 * not; that flipped "味噌miso" between the browser and the server. So a foreign letter
 * becomes a question mark: it breaks the word on every port alike, and it is doubt, so a
 * claim it touches never travels. An unknown letter is the safe direction on both counts.
 */
export function opaque(ch: string): boolean {
  return (ch.codePointAt(0) ?? 0) > 0x7f && LETTER_OR_DIGIT.test(ch);
}

/**
 * `services/ingredients.strip_diacritics` plus the audit's own folds: "Vișinată" ->
 * "Visinata", ß -> ss (which NFKD leaves alone), every mark (not only those with a
 * combining class, which is what Python's `unicodedata.combining` counted), the Latin
 * letters above, the dashes, and the question mark for everything else. A typographic
 * apostrophe folds to an ASCII one: `n't` in GF_DOUBT is ASCII, and every keyboard, OCR
 * pass and paste from a web page writes U+2019.
 */
function fold(text: string): string {
  const mapped = [...text].map((c) => CEDILLA[c] ?? c).join('');
  const ascii = mapped
    .replace(/ß/g, 'ss')
    .replace(/ẞ/g, 'SS')
    .replace(/[‘’ʻʼ′＇]/g, "'")
    .normalize('NFKD')
    .replace(/\p{M}/gu, '');
  const latin = [...ascii].map((c) => LATIN_FOLD[c] ?? c).join('').replace(DASHES, '-');
  return [...latin].map((c) => (opaque(c) ? '?' : c)).join('');
}

export function stripInvisible(text: string): string {
  // Runs of whitespace collapse to one, and that is not cosmetic: turning an invisible
  // into a space is right, but when it sits *beside* a space it leaves two, and every
  // multi-word rule stops matching — "soy<ZWSP> sauce" became "soy  sauce", which
  // `soy sauce` does not find.
  const apostrophed = text.replace(SOFT_HYPHEN, '');
  // Before the fold, not after: folding is where the ports disagreed about the
  // combining grapheme joiner and the variation selectors, and a character that is
  // already a space is a character NFKD never sees.
  const spaced = [...apostrophed].map((c) => (isSeparator(c.codePointAt(0)!) ? ' ' : c)).join('');
  return fold(spaced).replace(/\s+/g, ' ');
}

/** Whether there is nothing here to scan — by the same fold the scan uses. Each port
 *  trimmed with its own idea of whitespace, so a row that was only a newline counted as
 *  an ingredient on the iPad and not on the server. */
export function blank(text: string): boolean {
  return stripInvisible(text).trim().length === 0;
}

/**
 * Where one ingredient line stops describing one thing and starts describing another.
 *
 * `GF_CLEARED` used to be tested against the whole `name + note`, so a cleared phrase
 * *anywhere* in the row cleared every risk in it: "all-purpose flour, plus corn flour
 * for dusting" scanned clean. No exotic input — a comma. Splitting is deliberately
 * eager, because splitting too much reports a risk a cook dismisses and splitting too
 * little feeds a celiac gluten (CLAUDE.md section 1). Bullets, pipes and the Japanese
 * and low commas are the punctuation a pasted list is made of; line breaks are handled
 * in `readings`, because a line break is ambiguous in a way a comma is not.
 *
 * Not a separator: parentheses. "soy sauce (certified GF)" is one thing described
 * twice, the way a note describes a name.
 */
const CLAUSE = /[,;\/+&!|]|[:.](?!\d)|[·•‣◦▪■●►▸▹、‚]|\bwith\b|\bmit\b|\bavec\b|\bcu\b|\bfor\b|\bbefore\b|\bafter\b|\bfrom\b|\bexcept\b|\bbesides?\b|\bwhile\b|\bthen\b|\buntil\b|\binto\b|\bonto\b|\bin\b|\bon\b|\bover\b|\bunder\b|\bfur\b|\bvor\b|\bnach\b|\bpour\b|\bavant\b|\bapres\b|\bpentru\b|\bor\b|\bplus\b|\band\b|\bund\b|\boder\b|\bet\b|\bou\b|\bsi\b|\bsau\b/i;

/** The parts of an ingredient line that describe different things. */
export function clauses(text: string): string[] {
  return text
    .split(CLAUSE)
    .map((part) => part.trim())
    .filter((part) => part.length > 0);
}

/**
 * A line break, a tab, a dash with air on both sides, an arrow: the ways a pasted list
 * separates its items, and none of them was a clause boundary — `stripInvisible` folds a
 * newline to a space, so "flour\nrice noodles (gluten free)" was one clause, the bracket
 * qualified the whole of it, and the flour vanished. But a line break inside a term is
 * real too (a narrow PDF column wraps "soy\nsauce"), so the break is read both ways,
 * exactly as the hyphen is: joined, and broken.
 */
const HARD_BREAK = /[\n\r\v\f\t\u0085\u2028\u2029]+/g;
const SPACED_DASH = /(\s)[-\u2010\u2011\u2012\u2013\u2014\u2015\u2212]+(?=\s)/g;
const ARROW = /\s*(?:[-=]+>|[\u2192\u21d2\u2794\u279c\u27f6])\s*/g;
const HAS_BREAK = /[\n\r\v\f\t\u0085\u2028\u2029]|\s[-\u2010\u2011\u2012\u2013\u2014\u2015\u2212]+\s|[-=]+>|[\u2192\u21d2\u2794\u279c\u27f6]/;

function joined(text: string): string {
  return text.replace(HARD_BREAK, ' ').replace(SPACED_DASH, '$1 ').replace(ARROW, ' ');
}

function broken(text: string): string {
  return text.replace(HARD_BREAK, ' ; ').replace(SPACED_DASH, '$1; ').replace(ARROW, ' ; ');
}

/**
 * Every way this text could be read once the invisibles are resolved.
 *
 * A hyphen and a zero-width character are the same ambiguity: "soy-sauce" and
 * "soy<ZWSP>sauce" are two words joined; "bar-ley" and "bar<ZWSP>ley" are one word
 * split. stripInvisible renders both as a space, which finds the first and loses the
 * second. Both readings, as the soft hyphen has always had.
 *
 * The closed reading closes the invisible **in place** and nothing else. It used to strip
 * every space in the field, which rescued a name that was exactly one rule word and lost
 * every other: "pearl bar<ZWSP>ley" read as "pearl bar ley" and as "pearlbarley".
 */
export function readings(raw: string): string[] {
  const out: string[] = [];
  const variants = [raw];
  // A soft hyphen is the hyphen's ambiguity in invisible ink, so it gets the hyphen's
  // treatment: closed up ("bar-ley" is "barley") *and* opened out ("soy-sauce" is two
  // words).
  if (raw.includes('\u00ad')) variants.push(raw.replace(SOFT_HYPHEN, ' '));
  // Closed up, but only when a format character was actually there: the test used to
  // be `text !== raw`, which is true of any fold, so "doesn’t say gluten free" also
  // produced "doesn'tsayglutenfree", where `n't\b` has no boundary and doubt vanished.
  const chars = [...raw];
  if (chars.some((c) => IGNORABLE.test(c))) variants.push(chars.filter((c) => !IGNORABLE.test(c)).join(''));
  for (const variant of variants) {
    const forms = [joined(variant)];
    if (HAS_BREAK.test(variant)) forms.push(broken(variant));
    for (const form of forms) {
      const text = stripInvisible(form);
      for (const reading of [text, text.includes('-') ? text.replace(/-/g, '') : '']) {
        if (reading && !out.includes(reading)) out.push(reading);
      }
    }
  }
  return out;
}

const COMPILED = GF_RULES.map((rule) => ({ rule, re: new RegExp(hyphenated(rule.term), 'gi') }));
const CLAIMS = new RegExp(GF_CLEARED_CLAIM.source, 'gi');

type Span = [number, number];

function spansOf(text: string, re: RegExp): Span[] {
  return [...text.matchAll(re)].map((m) => [m.index ?? 0, (m.index ?? 0) + m[0].length]);
}

/**
 * The rules this clause trips, once its cleared products are gone and a claim has
 * cleared whatever it stands beside.
 *
 * A claim used to clear the whole clause it sat in. That is right for "gluten-free soy
 * sauce" and wrong for "Add soy sauce to the gluten-free marinade", where the claim is
 * about the marinade — and the splitter's joiner list was the only thing between the
 * two. It had "with" and not "to", so the commonest English joiner of all cleared the
 * soy sauce, on every surface. Now a claim clears a term only when what stands between
 * them is filler ("the", "500 g", "marked") or another rule term; a joiner the splitter
 * does not know is a word that is *not filler*, and the claim stops at it.
 *
 * Every rule a distinct word trips is reported: "seitan soy sauce" is two swaps. One
 * word is one risk, so "bread crumbs" and "Weizenmehl" are reported once. A term the
 * claim itself contains — "gluten" inside "gluten-free" — is not a risk.
 */
export function matches(clause: string, doubted = false): GfRule[] {
  const text = withoutProducts(clause);
  const claims = spansOf(text, CLAIMS);
  const found = COMPILED.map(({ rule, re }) => ({ rule, spans: spansOf(text, re) })).filter(
    (f) => f.spans.length > 0
  );
  const masked = text.split('');
  for (const { spans } of found) {
    for (const [start, end] of spans) for (let i = start; i < end; i++) masked[i] = ' ';
  }
  const maskedText = masked.join('');
  const covered = (span: Span) => claims.some((c) => c[0] < span[1] && span[0] < c[1]);
  const vouched = (span: Span) => {
    if (doubted) return false;
    return claims.some(([cStart, cEnd]) =>
      onlyFiller(cEnd <= span[0] ? maskedText.slice(cEnd, span[0]) : maskedText.slice(span[1], cStart))
    );
  };
  const taken: Span[] = [];
  const out: GfRule[] = [];
  for (const { rule, spans } of found) {
    for (const span of spans) {
      if (covered(span) || vouched(span)) continue;
      if (taken.some((t) => t[0] <= span[1] && span[0] <= t[1])) continue;
      taken.push(span);
      if (!out.includes(rule)) out.push(rule);
    }
  }
  return out;
}

/**
 * Risky rows — a cleared phrasing passes its own clause.
 *
 * **A name and its note are scanned separately.** They used to be joined with a plain
 * space and split on CLAUSE, and a plain space is not a separator, so the whole row was
 * one clause and one cleared product word anywhere in it cleared every rule in it:
 * "soy sauce / out of tamari" and "all-purpose flour / rice flour for dusting" both
 * scanned clean.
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
    // never reached the claim it doubts.
    const sources = asides.filter((a) => !blank(a));
    if (!blank(note)) sources.push(note);
    const principalReadings = blank(principal) ? [] : readings(principal);
    // A claim can only vouch for a single thing — in *every* reading of the name, and a
    // line break is read as a list as well as a wrap.
    const single = principalReadings.every((r) => clauses(r).length <= 1);
    // Doubt is read across **everything** in the row. It gated only the travelling
    // claim, so a claim written in the name — "gluten-free soy sauce" — with "check the
    // label" in the note cleared itself. One flag for the row, and no claim anywhere in
    // it clears anything while it is set. Folded before the claim is removed, so
    // "fără gluten" with its diacritics is a claim and not the doubt word "fara".
    const doubted =
      sources.some((s) => GF_DOUBT.test(withoutClaims(stripInvisible(s)))) ||
      principalReadings.some((r) => GF_DOUBT.test(withoutClaims(r)));
    const fields = single && !doubted && sources.some(qualifies) ? [] : [principal];
    // The qualifiers are scanned on their own account, and there the brackets split out
    // again, so a product inside one cannot clear the text around it.
    for (const source of sources) {
      const [head, inner] = parts(source);
      fields.push(head, ...inner);
    }
    for (const field of fields) {
      if (blank(field)) continue;
      for (const reading of readings(field)) {
        for (const clause of clauses(reading)) {
          for (const rule of matches(clause, doubted)) {
            if (!seen.has(rule.term)) {
              seen.add(rule.term);
              risks.push({ ingredient: name, term: rule.term, why: rule.why });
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
 * `step` is the index in the list **as given**, blanks included: the number a cook is
 * sent to is the number cook mode and the printed card put on the step.
 */
export function scanSteps(steps: { text?: string }[]): GfMethodRisk[] {
  const risks: GfMethodRisk[] = [];
  steps.forEach((step, index) => {
    const text = String(step.text ?? '');
    if (blank(text)) return;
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
 * The method is scanned as stored, not with its blanks removed first, so the step index is the one every other surface prints.
 */
export function scanned(
  ingredients: Pick<Ingredient, 'name' | 'note'>[],
  steps: { text?: string }[] = []
): GfScanned {
  const rows = ingredients.filter((i) => !blank(String(i.name ?? '')));
  return {
    rules: GF_RULES.length,
    checked: rows.length,
    risks: scanIngredients(rows),
    // What the method said, counted separately, because "nothing found" over eleven
    // ingredients is a different statement from "nothing found" over the dish.
    stepsChecked: steps.filter((s) => !blank(String(s.text ?? ''))).length,
    methodRisks: scanSteps(steps),
    // And what the shopping list will ask about, so "nothing found" cannot read as the
    // app's final word when the app's own list disagrees with it.
    labelChecks: labelChecks(rows)
  };
}
