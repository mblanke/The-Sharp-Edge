"""Hidden-gluten audit (F3): scan every recipe's current ingredients against
the celiac watch-out list. GF status is load-bearing — this catches a soy-sauce
slip before it reaches a plate.

Rules live here (curated from the gf-reference card) rather than being parsed
out of its prose — prose parsing would silently weaken when the card is
reworded. Update both together; test_gf_audit.py pins the load-bearing terms.
"""

import re
import unicodedata
from dataclasses import dataclass

from app.services.ingredients import strip_diacritics


@dataclass(frozen=True)
class Rule:
    term: str  # regex, case-insensitive
    why: str


# An ingredient matching a rule is risky unless a gluten-free claim stands beside it.
#: The rules speak the four languages the app captures in.
#:
#: `services/ingredients.py` parses en, fr, de and ro — dictation, photo import, the
#: whole capture path — and these rules were English only. Every German, French and
#: Romanian ingredient scanned clean: Sojasauce, Weizenmehl, Gerste, Paniermehl, Bier,
#: sauce soja, farine de blé, orge, chapelure, sos de soia, făină de grâu. This notebook
#: already holds a German recipe and a Romanian one. A recipe captured in the language
#: the household actually cooks in was the one guaranteed to pass (CLAUDE.md §1).
#:
#: Three things the other languages force that English did not.
#:
#: German compounds put the grain at the **end** — Hartweizengrieß, Blätterteig,
#: Bandnudeln, Weißbier — so a stem with a leading `\b` never found it: `\bweizen`,
#: `\bnudel`, `\bteig\b`, `\bbier\b` all scanned clean on nineteen everyday names. The
#: stems that compound are bare now (`weizen`, `nudel`, `teig`, `mehl`, `griess`), and
#: the cleared list names the compounds that are fine (Buchweizenmehl) so that
#: `without_products` removes them before a bare stem can see them.
#:
#: Romanian suffixes its **article** — pâinea, sosul de soia, berea, orzul, pesmetul —
#: which is the form a method step uses ("presărați pesmetul"), so every `\b`-terminated
#: Romanian stem missed exactly the sentence a cook writes. Those stems are prefixes now.
#:
#: And French has more than one word order: "sauce soja" was known and "sauce soya" —
#: every Québec label — was not, nor "sauce de soja", "pâte feuilletée", "pané".
#:
#: Diacritics are folded before the rules run (`strip_invisible`), so the rules are ASCII.
RULES: list[Rule] = [
    Rule(r"soy sauce|soya sauce|sauce (de |au )?so[jy]a|soja ?so(ss|s)e|soja ?sauce|"
         r"sos(ul)? (de )?soia",
         "usually wheat-brewed — use GF tamari"),
    Rule(r"\bshoyu\b", "wheat-brewed soy sauce"),
    Rule(r"worcester", "often contains malt vinegar (US); Lea & Perrins Canada is GF"),
    # "malté" folds to "malte". Not a bare prefix: "maltodextrin-free" is a claim of
    # absence, and test_gf_audit.py pins it clean.
    Rule(r"\bmalt(ed|s|e|es|ee|ees)?\b|malt vinegar|malt extract|malz", "malt is barley"),
    Rule(r"\bbarley\b|gerste|graupen|\borge\b|\borz(ul)?\b|\barpacas", "gluten grain"),
    Rule(r"\brye\b|roggen|\bseigle\b|\bsecara\b", "gluten grain"),
    Rule(r"\bwheat\b|weizen|\bble\b|\bgrau(l|lui)?\b|\bfroment\b|\bgrunkern\b",
         "gluten grain"),
    # `mehl` is bare, for the German compounds whose stem is at either end: Weizenmehl
    # and Mehlschwitze. `\bflour` is a prefix so "floured" is found; flourless is not
    # flour.
    Rule(r"\bflour(?!less)|mehl|\bfarine|\bfaina\b", "wheat unless explicitly GF"),
    # "crumbled feta" is not a crumb: the plural and the past participle of *crumb* are
    # named and "crumbled" is left alone. "paniert" is German breading; "panier" is a
    # French basket, so the German inflections are spelled out.
    Rule(r"\bpanko\b|breadcrumb|bread crumb|\bcrumb(s|ed)?\b|\bcrumble\b|paniermehl|"
         r"semmelbrosel|brosel|\bpanade\b|\bpanier(t|te|ten|ter|tes|en|ung)\b|"
         r"\bchapelure|\bpesmet|\bpanure\b|\bpane(e|es|ees)?\b",
         "wheat bread"),
    Rule(r"\bcouscous\b|\bcous cous\b|\bcuscus\b|\bsemolina\b|\bfarro\b|\bspelt\b|"
         r"\borzo\b|griess|\bsemoule\b|(?<!sel )\bgris(ul)?\b|dinkel|\bepeautre\b|"
         r"\bboulgour\b|\bbulgar\b",
         "wheat product"),
    Rule(r"hoisin|teriyaki|\bponzu\b|\bmaggi\b|hp sauce|brown sauce|"
         r"gochujang|shaoxing|kecap manis|char siu|black bean sauce|doenjang|"
         r"\bmirin\b|\bsukiyaki\b|tonkatsu|okonomiyaki|yakisoba|\bponzu\b|"
         r"sambal kecap|oyster.?flavou?red|\bunagi sauce\b|\bbulldog sauce\b",
         "commonly thickened with wheat"),
    Rule(r"\bmarmite\b|yeast extract|\bvegemite\b|\bbovril\b|brewer.?s? yeast",
         "brewer's yeast is a barley by-product"),
    Rule(r"cream of \w+ soup|condensed soup|soup mix|\bbisquick\b|"
         r"(pancake|cake|brownie|muffin|waffle|batter|baking|cornbread|falafel|"
         r"tempura|scone|biscuit|bread|pastry|stuffing|gravy|batter) mix",
         "a boxed or condensed mix is wheat-thickened unless it says otherwise"),
    Rule(r"corn ?flakes?|bran flakes?|\bkrispies\b|\bovaltine\b|\bhorlicks\b|"
         r"\bweetabix\b|\bmuesli\b|\bgranola\b",
         "breakfast cereals are sweetened with barley malt"),
    # Above the shop tier, not in it: `SHOP_ONLY` is for things that are fine made from
    # scratch, and gravy from scratch is flour and fat — the roux rule one word away.
    # The mother sauces are a roux by definition, in every language they are named in.
    Rule(r"\bgravy\b|\bbisto\b|\bbechamel|\bveloute\b|\bespagnole\b|\bmornay\b|"
         r"sauce blanche|white sauce",
         "gravy is thickened with flour unless it says otherwise"),
    Rule(r"oyster sauce|austernso(ss|s)e|sauce (d.|aux? )huitres?", "often contains wheat"),
    Rule(r"\bmiso\b", "some miso is barley-based"),
    # `bier\b` is the suffix form, for Weißbier; `\bbier` the prefix, for Bierteig.
    Rule(r"\bbeers?\b|\blagers?\b|\bstouts?\b|\bales?\b|\bporters?\b|\bpilsner|"
         r"\bipa\b|\bshandy\b|hefeweizen|witbier|bier\b|\bbier|\bbiere\b|\bbere(a)?\b|"
         r"malzbier",
         "barley malt"),
    Rule(r"\bseitan\b", "is wheat gluten"),
    # Not `broth` or `stock`: those are fine made from scratch, so they are a shopping
    # warning and not a recipe one (`shopping.SHOP_ONLY`, and the `shop` tier in
    # test_the_card_and_the_code_agree.py). A bouillon cube is always a bought thing.
    Rule(r"bouillon|broth base|stock (cube|powder|pot)s?|\boxo\b|bruhwurfel|\bbruhe\b|"
         r"cubes? de bouillon|cub(ul|uri|urile)? de supa|concentrat de supa",
         "cheap bases can hide wheat"),
    Rule(r"\bpaprika blends?\b|spice mix|seasoning mix|gewurzmischung|"
         r"melange d.epices",
         "anti-caking agents can be wheat"),
    Rule(r"wasabi (oil|paste|powder)", "often contains wheat — check the label"),
    # Wheat foods under their own names. The rules knew "all-purpose flour" and not
    # "bread", so an ingredient list naming the finished thing rather than the flour it
    # was made from scanned clean — which is how most of them are written.
    Rule(r"\bbreads?\b|breadstick|\bbrioches?\b|\bbaguettes?\b|\bcrouton|\bcrumpet|"
         r"\bbagel|\bsourdough\b|\bciabatta\b|\bfocaccia\b|\bpumpernickel\b|"
         # `\brolls\b` was plural-only, to keep "roll out the dough" quiet — so every
         # singular sandwich roll scanned clean, which is how a list writes it. The
         # named ones take the singular; the bare word stays plural.
         # `\bbreads?\b` needs a boundary before it, so every English compound escaped:
         # flatbread, cornbread, gingerbread, shortbread.
         r"bread\b|\bchallah\b|\bbrioche\b|\bbuns?\b|\brolls\b|\bmuffins?\b|\bscones?\b|"
         r"\b(kaiser|hoagie|sub|dinner|crusty|bread|sandwich|brioche|hot dog|burger|"
         r"hamburger|onion|potato|sesame|milk|bread) rolls?\b|"
         # German compounds run both ways — Butterbrot, Brötchen — so `brot` is bare,
         # with one exclusion: English "broth", which is shop-tier by decision and
         # which the prefix form `\bbrot` once matched.
         r"brot(?!h)|\bsemmel|knodel|klosse|\bkloss\b|\bzwieback\b|"
         r"\bpains?\b|\bpaine|\btoasts?\b|panettone|\bstollen\b|\bbrez(el|eln|en|n)\b|"
         r"\bbretzel|laugen|\bcozonac|\bfranzel|\bchifl|\bcovrig|\blipi(e|a|i|ile)\b|"
         r"\btartine",
         "wheat bread unless explicitly GF"),
    # `sauce` after the shape means the jar, not the pasta: "spaghetti sauce" and
    # "pasta sauce" are sauces. And Romanian pasta is "paste fainoase" — bare
    # `paste` collides with tomato paste, curry paste and wasabi paste.
    # The shapes, and this is the one rule where the list *is* the rule — a cook writes
    # "500 g rigatoni", not "500 g pasta". It named eight of them, so rigatoni, fusilli,
    # farfalle, tagliatelle, pappardelle, vermicelli, gnocchi, ziti, bucatini,
    # orecchiette, rotini, soba, spätzle and angel hair all scanned clean, on every
    # surface: `scanned` reported every rule run and nothing found, `evaluate` returned
    # "ok" for a celiac, the shopping list carried no flag, and the printed card put
    # "· GF" over 500 g of durum wheat (CLAUDE.md §1).
    #
    # A shape list can always be short, so this is the rule to add to on sight. There is
    # no closed rule to reach for instead: "ends in -ini" catches zucchini.
    Rule(r"\bpasta\b(?!\s*sauce)|\bpastina\b|\bspaghetti\b(?!\s*sauce)|linguin|"
         r"fettuccin|fettucin|\bpenne\b|macaroni|lasagn|ravioli|tortellin|tortelloni|"
         r"\bshells\b|\bbow ?ties?\b|\belbows\b|"
         r"\bnoodle|\budon\b|\bramen\b|\bsoba\b|nudel|\bspa(e)?tzle\b|paste fainoase|"
         r"rigatoni|fusilli|farfall|tagliatelle|pappardelle|vermicell|\bgnocch|"
         r"\bziti\b|bucatini|orecchiette|rotini|conchiglie|cavatappi|capellini|"
         r"angel hair|cannelloni|manicotti|gemelli|campanelle|paccheri|casarecce|"
         r"\btrofie\b|ditalini|agnolotti|cappelletti|\bfideo\b|\bstelline\b|"
         r"\bmafalde\b|\bbaked ziti\b|\bteigwaren\b|\bnouille|\bpates\b|"
         r"\bschnitzel\b|\blo mein\b|\bchow mein\b|maultasche|\bcoquillette|"
         r"\btaitei|\bgalust|\bgalusc|\bcoltunas|\bpastele\b|\bspaghete|\bmacaroane|"
         r"\bfidea",
         "wheat pasta unless explicitly GF"),
    # `teig` is bare for Blätterteig and Pizzateig; "steigt" (rises) is not dough.
    Rule(r"\bpastr(y|ies)\b|\bphyllo\b|\bfilo\b|pie crust|\bdoughs?\b|\bcroissant|"
         r"(?<!s)teig|\bbatters?\b|\bstuffing\b|\bbiscuit|\bstrudel|\bshortcrust|"
         r"puff pastry|\bpate (feuilletee|brisee|sablee|a pizza|a tarte|a choux|a pain|"
         r"a crepes?|levee|filo|phyllo)|\bfeuillet|\baluat|foi de placinta|\bplacint",
         "wheat pastry unless explicitly GF"),
    Rule(r"\broux\b", "a roux is flour and fat"),
    Rule(r"\bbreaded\b|\bbreading\b|\bbatter.?(ed|fried)\b|fish sticks?|"
         r"fish fingers?|\bschnitzel\b|\btempura\b|\bkatsu\b|\bmilanese\b",
         "a crumb or batter coating is wheat unless explicitly GF"),
    # `cakes?\b` is a suffix: cheesecake, cupcake, crab cake. Rice cakes and corn cakes
    # are cleared products and go first. Pancakes have a rule of their own below, so
    # they are excluded here rather than reported twice. `kuchen\b` keeps its boundary
    # because Küchenpapier folds to "kuchenpapier".
    Rule(r"\bcracker|\bpretzel|\bmatzo|\bmatzah\b|\brusks?\b|\bcookies?\b|"
         r"\bbrownies?\b|ladyfinger|\bwafers?\b|\bshortbread\b|\bbiscotti\b|"
         r"sponge cake|pound cake|angel food cake|sponge fingers?|\bsavoiardi\b|"
         r"\bgenoise\b|\bmadeleine|\bbiscuits?\b|\bfruitcake\b|\bshortcake\b|"
         r"\bcupcakes?\b|\bdoughnut|\bdonut|\bcake mix\b|(?<!pan)(?<!hot)cakes?\b|"
         r"\bpies?\b|\bpizza|\btarte?s?\b|\bquiches?\b|\bgateaux?\b|\bgalettes?\b|kuchen\b|"
         r"\btorten?\b|\bkeks|\bplatzchen\b|\bbiscott|\bgaufres?\b|\bwaffel|\bgogos|"
         r"\bpapanas|\bpiscot|\bnapolitane\b|\bchurro|\bbeignet|\bkrapfen\b|\bbuchtel|"
         r"yorkshire pudding",
         "wheat"),
    Rule(r"pie crust|pie shell|pizza crust|pizza base|pizza dough|tart shell|"
         r"pastry case|graham crust|\bcrepes?\b|\bcrepe\b|\bwaffles?\b|"
         r"\bpierogi|\bblini\b|\bblintz|\bpancakes?\b|\bhotcakes?\b|\bflapjacks?\b|"
         r"\bclatit",
         "wheat pastry or batter unless explicitly GF"),
    Rule(r"\bpitas?\b|\bnaans?\b|chapati|\bflour tortilla|\btortillas?\b|\bwraps?\b|"
         r"\bwrapper|\bdumpling|\bwonton|\bgyoza\b|\broti\b|\bparatha|\bpuri\b|"
         r"\blavash\b|\binjera\b",
         "wheat flatbread or wrapper unless explicitly GF"),
    # Bare "gluten" is vital wheat gluten. Inside "gluten-free" it is the claim's own
    # word, and `matches` never reports a term the claim itself contains.
    Rule(r"\bbulgur\b|\bfreekeh\b|\beinkorn\b|\bemmer\b|\bkamut\b|triticale|"
         r"\bdurum\b|\bgraham\b|vollkorn|\bmaida\b|\batta\b|\bfarina\b|"
         r"\btabbouleh\b|\btabouli\b|\bgluten\b|wheat ?germ|wheat bran|"
         r"\bbran\b",
         "wheat grain"),
]

# The shopping list warns about everything the recipe audit knows, and then some.
#
# It used to be a separate 23-term list that nothing derived from `gf_audit.RULES`, and
# the two had drifted apart in *both* directions. The shopping list was silent on flour,
# panko, barley, wheat, beer, couscous, seitan and wasabi — so "panko" went on the list
# with no flag, in the one place a cook is holding the package and can read the label.
# That is the wrong way round, and it is the same class of drift CLAUDE.md §14 exists to
# stop: one vocabulary defined twice, neither derived from the other.
#
# So the rules are the floor. `SHOP_ONLY` is what a *package* adds to them: things that
# are fine cooked from scratch and routinely hide wheat once someone has jarred them.
# Every term here is a deliberate divergence from the recipe audit, and
# `test_gluten_lists.py` fails on any new one.
SHOP_ONLY = (
    "paprika", "broth", "stock", "tomato paste", "tamari", "vinegar", "mustard",
    "curry powder", "spice blend", "seasoning", "sausage", "bacon",
    "imitation crab", "surimi", "oats",
    # The gf-reference card's "Bottled sauces" line names four; Worcestershire and
    # soy sauce are rules already, and these two were in no list at all.
    "bbq sauce", "barbecue sauce", "coleslaw dressing",
)


#: Clearing has two tiers, because one of them can be negated and the other cannot.
#:
#: `CLEARED_PRODUCT` names a thing in the pot — tamari, rice flour, buckwheat. Nobody
#: writes "not tamari" as a warning, so these clear outright.
#:
#: `CLEARED_CLAIM` is an assertion *about* the ingredient, and an assertion can be
#: reversed. The whole cleared list used to be one bare substring alternation tested
#: before any rule ran, so every one of these scanned clean:
#:
#:     "all-purpose flour"  note "not gluten free"
#:     "soy sauce"          note "need a GF sub"
#:     "soy sauce (not GF)"
#:     "Weizenmehl"         note "nicht glutenfrei"
#:
#: The note a celiac household writes to mark the dangerous bottle was the thing that
#: suppressed the warning, and `constraints.evaluate` then returned "ok" (CLAUDE.md §1).
#:
#: A negator blocklist alone leaks — "GF version TBD" contains no negation — so the test
#: is wider than negation: the claim is removed from the clause and whatever is left is
#: checked for doubt. "gluten-free tamari" leaves "tamari" and clears; "pas sans gluten"
#: leaves "pas" and does not. Removing the claim first is what lets `sans` and `fara`
#: count as doubt without breaking the French and Romanian clearings that contain them.
CLEARED_PRODUCT = re.compile(
    r"\btamari\b|"
    # Every GF flour by name, not just the common four. `without_products` removes the
    # product whole, so a compound whose head is a rule term — "buckwheat flour",
    # "cassava flour", "Buchweizenmehl" — must be named whole or the head is left behind
    # as a wheat warning on a gluten-free ingredient.
    r"rice flour|almond flour|corn flour|cornflour|chickpea flour|potato flour|"
    r"oat flour|buckwheat flour|sorghum flour|teff flour|millet flour|tapioca flour|"
    r"cassava flour|coconut flour|quinoa flour|amaranth flour|\barrowroot|"
    r"gram flour|besan\b|masa harina|\bcornmeal|\bpolenta\b|\bcornstarch|"
    r"corn starch|potato starch|tapioca starch|\bxanthan\b|\bpsyllium\b|"
    r"reismehl|mandelmehl|maismehl|kichererbsenmehl|kartoffelmehl|buchweizenmehl|"
    r"buchweizengrutze|buchweizenflocken|hirsemehl|teffmehl|sorghummehl|quinoamehl|"
    r"kokosmehl|tapiokamehl|maniokmehl|kastanienmehl|leinsamenmehl|sojamehl|"
    r"erbsenmehl|linsenmehl|amaranthmehl|hafermehl|maisstarke|kartoffelstarke|"
    r"farine de riz|farine d.amande|farine de mais|farine de pois chiche|"
    r"farine de sarrasin|farine de chataigne|farine de coco|farine de lentilles?|"
    r"farine de quinoa|farine de millet|farine de sorgho|farine de teff|"
    r"farine de manioc|farine de tapioca|fecule de mais|fecule de pomme de terre|"
    r"fecule de tapioca|\bmaizena\b|"
    r"faina de orez|faina de porumb|faina de hrisca|faina de migdale|faina de naut|"
    r"faina de cocos|\bmalai(ul)?\b|amidon de porumb|"
    r"buckwheat|buchweizen|sarrasin|ble noir|hrisca|"
    # The wheat-food rules above name a shape, not a grain, so the versions of that
    # shape made from something else have to be named here or every one of them
    # becomes a false warning.
    r"rice noodle|rice paper|rice pasta|glass noodle|bean thread|shirataki|"
    r"rice vermicelli|mung bean vermicelli|quinoa pasta|brown rice pasta|"
    r"potato gnocchi|cauliflower gnocchi|100.? buckwheat|buckwheat soba|"
    r"rice cracker|rice cake|corn cake|lettuce cup|rice wrapper|"
    r"summer roll|rice paper roll|"
    r"reisnudel|glasnudel|reispapier|maistortilla|reiswaffel|reiscracker|"
    r"vermicelles? de riz|nouilles de riz|galettes? de riz|feuilles? de riz|"
    r"galettes? de sarrasin|galettes? de ble noir|pates de riz|taitei de orez|"
    r"foi de orez|hartie de orez|"
    # Soft drinks the beer rule reaches by their names: `\bales?\b` finds the "ale" in
    # ginger ale, and none of these is brewed from barley. `constraints.py` already
    # cleared them for the *alcohol* constraint and the gluten rules never had.
    r"ginger ale|ginger beer|root beer|birch beer|sarsaparilla|"
    r"corn pasta|chickpea pasta|lentil pasta|corn tortilla|lettuce wrap|"
    r"seed cracker|zucchini noodle|courgette noodle|veggie noodle|"
    r"\bzoodle|spiralized|palmini",
    re.I,
)

#: A literal space in a rule also matches a hyphen: "soy sauce" finds "soy-sauce".
#: Only spaces *inside* a term, never the regex's own syntax.
def hyphenated(term: str) -> str:
    return term.replace(" ", "[ -]")


#: A cleared product, plus an inflection, and nothing more. See `without_products`.
#:
#: Longest alternative first, because regex alternation is leftmost-first: with
#: `buckwheat` listed before `buckwheat soba`, the short one matched and left "soba"
#: behind as a wheat warning on buckwheat noodles. And a literal space matches a hyphen,
#: exactly as it does in a rule, or "rice-flour" loses only "rice".
#:
#: It used to run to the end of the word (`\w*`), so that Buchweizenmehl went whole —
#: and so did Buchweizen**brot** and Buchweizen**nudeln**, whose tail is the wheat. In
#: the one language that compounds, the cleared head vouched for the gluten glued to it.
#: An inflection list is an enumeration that fails safe: a plural it does not know
#: leaves the product in place, where its own head word ("rice flour") reports a
#: warning a cook dismisses, and never a compound tail unreported (CLAUDE.md §1).
INFLECTION = r"(?:e?s|x|e?n|er|e|ul|a|le|i|ii|ile|uri|urile)?\b"
CLEARED_PRODUCT_WORD = re.compile(
    "(?:"
    + "|".join(hyphenated(alt) for alt in
               sorted(CLEARED_PRODUCT.pattern.split("|"), key=len, reverse=True))
    + ")" + INFLECTION,
    re.I,
)

CLEARED_CLAIM = re.compile(
    r"certified gf|gluten[- ]?free|gluten[- ]?frei|sans gluten|fara gluten|\bgf\b|"
    r"c(o)?eliac[- ]safe",
    re.I,
)

#: Words that turn a gluten-free claim into a question, a want, or its opposite. Checked
#: against the clause with the claim itself removed, so "sans" and "fara" can appear here
#: without disarming the clearings they are part of.
#: A question mark is structural and not a word: "gluten free?" is a question, and a
#: question is not an assertion however it is phrased. It leads the list because every
#: lexical entry after it is a guess at how somebody might have phrased one.
#:
#: The non-English half was negation only — nicht, kein, ohne, pas, aucun, nu, fără —
#: so "wahrscheinlich glutenfreie Sojasauce", "sauce soja probablement sans gluten" and
#: "sos de soia probabil fără gluten" all cleared, where their English twins did not.
#: A hedge is a hedge in every language the app captures in.
#: "kind of gluten free" is a hedge too, and "kind" and "of" are FILLER (for "the GF
#: kind"), so the phrase is named here, where doubt is read before filler.
DOUBT = re.compile(
    r"\?|\bis it\b|"
    r"\bcheck|\bverify|\bconfirm\b|\bprobably\b|\bmight\b|\bshould\b|"
    r"\bthink\b|\bassume\b|\bsupposedly\b|\bapparently\b|\bhopefully\b|"
    r"\bnot\b|\bno\b|\bnon\b|n't\b|\bwithout\b|\bunavailable\b|\bunless\b|"
    r"\bneed(s|ed)?\b|\bfind\b|\bsubstitut|\bsub\b|\balternative\b|\boption\b|"
    r"\binstead\b|\btbd\b|\bwhether\b|\bunsure\b|\bif\b|\bmaybe\b|"
    r"\bout of\b|\bran out\b|"
    r"\busually\b|\bnormally\b|\bgenerally\b|\btypically\b|\bmostly\b|\blikely\b|"
    r"\bpossibly\b|\bpresumably\b|\breportedly\b|\ballegedly\b|\bseems?\b|"
    r"\bseemingly\b|\bperhaps\b|\bguess\b|\bhope\b|\bbelieve\b|\bdoubt|\bunclear\b|"
    r"\bunknown\b|\buncertain\b|\bkind of\b|\bsort of\b|\bkinda\b|\bsorta\b|\bish\b|"
    r"\bnicht\b|\bkein|\bohne\b|\bwahrscheinlich\b|\bvermutlich\b|\bvielleicht\b|"
    r"\bhoffentlich\b|\beventuell\b|\bevtl\b|\bmoglicherweise\b|\bangeblich\b|"
    r"\bwohl\b|\bnormalerweise\b|\bmeistens\b|\bsollten?\b|\bglaube\b|\bdenke\b|"
    r"\bprufen\b|\bkontrollieren\b|\bnachsehen\b|\bunsicher\b|\bfraglich\b|"
    r"\bunklar\b|\bfalls\b|\bwenn\b|\bsofern\b|"
    r"\bpas\b|\baucun|\bprobablement\b|\bpeut.?etre\b|\bpossiblement\b|"
    r"\bsans doute\b|\beventuellement\b|\bnormalement\b|\bgeneralement\b|"
    r"\bapparemment\b|\bsupposement\b|\bdevraient?\b|\bpense\b|\bcrois\b|"
    r"\bverifier\b|\bverifiez\b|\bconfirmer\b|\bincertain|\bsi\b|"
    r"\bnu\b|\bfara\b|\bprobabil\b|\bposibil\b|\bpoate\b|\bcred(em)?\b|\bpresupun|"
    r"\bsper(am)?\b|\bde obicei\b|\bar trebui\b|\btrebuie\b|\bverifica\b|"
    r"\bverificati\b|\bde verificat\b|\bde confirmat\b|\bnesigur|\baparent\b|"
    r"\bse pare\b|\bdaca\b",
    re.I,
)


#: Words a gluten-free claim may be surrounded by and still be about the name beside it.
#:
#: `qualifies` used to ask the opposite question — "does the rest of this clause name
#: another ingredient?" — against `CLEARED_PRODUCT` and `RULES`. Those are the only two
#: food vocabularies this module has, so a claim about any *other* food read as having
#: no subject at all and travelled to the name:
#:
#:     "soy sauce"  note "the mirin is gluten free"       -> []
#:     "soy sauce"  note "everything else is gluten free" -> []
#:     "soy sauce"  note "der Reis ist glutenfrei"        -> []
#:
#: The last one is the note a celiac household writes to mark the *safe* bottle, and it
#: silenced the warning on the unsafe one — the same shape as the defect this module was
#: rewritten for, one vocabulary over.
#:
#: So the test is inverted: a claim travels only when everything else in the aside is
#: filler — articles, copulas, pro-forms for the ingredient ("the GF one", "that kind"),
#: and the four languages' equivalents. **This enumeration fails safe.** A word missing
#: from it means a claim does not travel, which reports a risk a cook then dismisses; a
#: food missing from the old test meant a warning disappeared (CLAUDE.md §1). That
#: asymmetry is the whole reason for the inversion, not the list's contents.
#:
#: The same test now decides whether a claim *inside* a name clears the term beside it
#: (see `matches`), so the units and the labelling words a cook writes between the two
#: are here as well: "500 g gluten-free flour", "flour marked GF".
FILLER = frozenset("""
    this that it its these those they them one ones both all
    is are was were be been s
    the a an and or of in on for
    certified verified guaranteed entirely completely fully totally definitely really
    100 percent pct
    version brand label bottle jar packet box kind type variety sort option
    we i you use used using buy bought get got have has had ours mine yours
    labelled labeled marked says said say reads read stamped printed product item
    thing stuff make made same still also just only yes ok okay fine good
    g kg mg ml l cl dl cup cups tbsp tbs tsp tb ts oz lb lbs pc pcs pkg pack
    ist sind das der die den dem es dieser diese dieses ganz
    steht drauf darauf laut packung etikett marke sorte flasche glas art auch nur
    schon ja gut gleich selbe selben dieselbe dieselben welche welcher welches
    ein eine einer einem einen eines el tl
    est sont le la les ce cet cette c de du tout
    etiquette marque bouteille paquet genre indique ecrit mentionne selon aussi
    seulement oui bien meme memes celui celle ceux celles un une des au aux
    este sunt e acest aceasta asta
    eticheta marca sticla pachet scrie conform tip fel doar numai da bun buna acelasi
    aceeasi acela aceea cel cea cei cele o niste
""".split())


def only_filler(text: str) -> bool:
    """Whether this text says nothing but grammar — no subject of its own.

    A bare number is grammar too: "gluten-free 1:1 flour" is one thing, and the
    substitutions table names it.
    """
    return all(token in FILLER or token.isdigit()
               for token in re.split(r"[^0-9a-z]+", text.lower()) if token)


def without_claims(text: str) -> str:
    """`text` with every gluten-free claim taken out of it.

    Used to ask whether a qualifier *doubts* anything, without the claim's own words
    counting as their own answer — "fara gluten" contains `fara`, which is doubt.
    """
    return CLEARED_CLAIM.sub(" ", text)


def without_products(text: str) -> str:
    """`text` with every cleared product taken out of it.

    A cleared product used to clear the whole clause it sat in, so it vouched for
    everything beside it: "Toss the rice noodles in oyster sauce" and "buckwheat
    pancake mix" both scanned clean, because one cleared word stopped the clause before
    any rule ran. A product is evidence about itself and nothing else — so it is
    removed, and whatever is left is still scanned (CLAUDE.md §1).
    """
    return CLEARED_PRODUCT_WORD.sub(" ", text)


def qualifies(text: str) -> bool:
    """Whether this aside asserts that the *name* beside it is gluten-free.

    Only the claim tier travels across the gap between a name and something qualifying
    it, and that asymmetry is the whole of the defect. A claim is an assertion about an
    ingredient; a product word is a second noun, and in an aside it has three readings
    that the row gives no way to tell apart:

        "soy sauce"         note "tamari"                  a replacement
        "all-purpose flour" note "rice flour for dusting"  a second ingredient
        "soy sauce"         note "out of tamari"           a thing you have run out of

    One of those three is a hospital (CLAUDE.md §1), so an aside's products clear the
    aside's own clauses and nothing else. The cost is that "soy sauce / tamari" now
    reports a swap — the app saying, about a row the cook has already resolved, exactly
    what the cook already wrote. That is the app agreeing, not crying wolf; a cook who
    wants silence writes "GF tamari", or puts the tamari in the name, where the pot is.

    And a claim needs a subject. "soy sauce (or tamari for gluten-free)" — a real line in
    this notebook — claims gluten-free *about the tamari*, and letting it travel would
    silence the soy sauce beside it. So the claim travels only when what is left of its
    clause names no other ingredient: no cleared product, and no rule term either.
    "this one is gluten-free" travels; "tamari for gluten-free" does not.
    """
    for reading in readings(text):
        for clause in clauses(reading):
            for form, line in ((clause, reading),
                               (clause.replace("-", " "), reading.replace("-", " "))):
                found = CLEARED_CLAIM.search(form)
                if found is None:
                    continue
                # Both tests read the whole aside, not the clause the claim sits in.
                # A separator was enough to defeat the clause-scoped version: "tamari,
                # gluten free" put the claim in a clause of its own, where it had no
                # subject and travelled — silencing the soy sauce it was next to.
                rest = line.replace(found.group(0), " ", 1)
                if DOUBT.search(rest) or not only_filler(rest):
                    continue
                return True
    return False


#: What a line says, and what it says in brackets.
#:
#: A parenthetical is a qualifier, not a second ingredient — "soy sauce (certified GF)"
#: is one thing described twice — and that was implemented by *not* splitting on it, so
#: the bracket contents sat in the same clause as the name. Which made it the note defect
#: one field over: "all-purpose flour (rice flour also works)" and "panko breadcrumbs
#: (rice flour ok)" both scanned clean, because a cleared product inside the bracket
#: cleared the clause it shared with the flour.
#:
#: An aside is a note that happens to be punctuated differently, so it is treated as one:
#: its claim qualifies the name, its products do not.
#:
#: Every bracket is a bracket. Only ASCII parentheses were, so "soy sauce [gluten-free
#: tamari]", the full-width （） an iOS keyboard in CJK mode writes, «», and a bracket
#: nobody closed all left the aside *inside* the name, where its claim vouched for the
#: soy sauce beside it — the exact defect `qualifies` was written to stop, one glyph over.
#: An unclosed bracket runs to the end of the line, which is what the cook meant.
PARENTHETICAL = re.compile(r"\(([^)]*)\)")
BRACKETS = str.maketrans({
    "[": "(", "]": ")", "{": "(", "}": ")", "\uff08": "(", "\uff09": ")",
    "\uff3b": "(", "\uff3d": ")", "\uff5b": "(", "\uff5d": ")", "\u00ab": "(", "\u00bb": ")",
    "\u300c": "(", "\u300d": ")", "\u300e": "(", "\u300f": ")", "\u3010": "(", "\u3011": ")",
    "\u3008": "(", "\u3009": ")", "\u300a": "(", "\u300b": ")", "\u27e8": "(", "\u27e9": ")",
    "\u2039": "(", "\u203a": ")",
})


def parts(field: str) -> tuple[str, list[str]]:
    """The text outside the brackets, and each bracketed aside."""
    field = field.translate(BRACKETS)
    asides = PARENTHETICAL.findall(field)
    head = PARENTHETICAL.sub(" ", field)
    if "(" in head:
        opened = head.index("(")
        asides.append(head[opened + 1:])
        head = head[:opened]
    return head.replace(")", " "), asides


#: Invisible characters that a word boundary must not see. Text pasted from a web page
#: or an OCR'd label carries zero-width spaces and soft hyphens, and they land between
#: the letters of a gluten word. Python's `re` treats them as non-word (so `\bbarley\b`
#: still matches), but ICU — which the Swift port uses — suppresses the boundary
#: entirely, so "pearl barley<ZWSP>" read as safe on the iPad and risky on the server.
#: Stripping them first means all three ports see the same letters. GF is load-bearing
#: (CLAUDE.md §1): a term that is only invisible is still gluten.
#: A soft hyphen is a hyphenation point *inside* a word, so it closes up: "bar-ley"
#: is "barley". Every other invisible separates, so it becomes a space: "wheat<ZWJ>flour"
#: is "wheat flour", not "wheatflour". Both readings must find the gluten.
#: A typographic apostrophe folds to an ASCII one. `n't` in DOUBT is ASCII, and every
#: keyboard, every OCR pass and every paste from a web page writes U+2019 — so
#: "isn’t gluten free" cleared the risk while "isn't gluten free" did not. The same
#: shape as the cedilla map inside `strip_diacritics`: one character, two spellings.
APOSTROPHE = re.compile("[" + "\u2018\u2019\u02bb\u02bc\u2032\uff07" + "]")
SOFT_HYPHEN = re.compile(r"\u00ad")
#: Unicode's **Default_Ignorable_Code_Point**, which is the definition this wanted all
#: along. The test was `category == "Cf"`, which was already the fourth attempt at
#: hand-describing "characters that are not part of the word" and still missed three
#: kinds of character, two of them differently on each port:
#:
#:   * **Hangul fillers** (U+115F, U+1160, U+3164, U+FFA0) are category *Lo* — letters.
#:     Python's and ICU's `\b` treat them as word characters and JavaScript's ASCII `\w`
#:     does not, so "pearl barley<U+3164>" scanned clean on the server and the iPad and
#:     flagged in the browser. An invisible letter is the exact shape that has hidden
#:     gluten three times in this phase.
#:   * **The combining grapheme joiner** (U+034F) and the **variation selectors**
#:     (U+FE00–FE0F, U+180B–180F) are category Mn with combining class *zero*, so
#:     Python's `unicodedata.combining(c)` returns 0 and keeps them while JavaScript's
#:     `\p{M}` strips them. Same input, opposite answers, and the canonical server was
#:     the one saying "ok".
#:
#: Python's `re` has no `\p{}` and `unicodedata` does not expose the property, so it is
#: spelled here as the ranges Unicode defines. The clients use their own native test —
#: `\p{Default_Ignorable_Code_Point}` in JavaScript, `isDefaultIgnorableCodePoint` in
#: Swift — and `gf_audit.is_separator` pins this table against both of them, so the two
#: native implementations are what prove the transcription.
IGNORABLE = (
    (0x00AD, 0x00AD), (0x034F, 0x034F), (0x061C, 0x061C), (0x115F, 0x1160),
    (0x17B4, 0x17B5), (0x180B, 0x180F), (0x200B, 0x200F), (0x202A, 0x202E),
    (0x2060, 0x206F), (0x3164, 0x3164), (0xFE00, 0xFE0F), (0xFEFF, 0xFEFF),
    (0xFFA0, 0xFFA0), (0xFFF0, 0xFFF8), (0x1BCA0, 0x1BCA3), (0x1D173, 0x1D17A),
    (0xE0000, 0xE0FFF),
)


def is_ignorable(ch: str) -> bool:
    """Whether this character is invisible ink rather than part of a word."""
    cp = ord(ch)
    return any(lo <= cp <= hi for lo, hi in IGNORABLE)


def is_separator(ch: str) -> bool:
    r"""Whether this character breaks a word: invisible, control or space.

    The control range is here because the three engines disagree about it. Python's `\s`
    matches the C0 separators U+001C–U+001F and JavaScript's and Swift's whitespace tests
    do not, so a pasted record separator collapsed to a space on the server — finding the
    gluten — and stayed put on both clients, which did not.
    """
    cp = ord(ch)
    return is_ignorable(ch) or ch.isspace() or cp <= 0x1F or 0x7F <= cp <= 0x9F


#: Runs of whitespace collapse to one, and that is not cosmetic.
#:
#: Turning an invisible into a space is right — "wheat<ZWJ>flour" is "wheat flour" — but
#: when the invisible sits *beside* a space it leaves two, and every multi-word rule
#: stops matching: "soy<ZWSP> sauce" became "soy  sauce", which `soy sauce` does not
#: find. The same for oyster sauce, bread crumbs, malt vinegar, stock cube, spice mix
#: and wasabi paste. The first invisible-character fix caught the single-word case —
#: "pearl barley<ZWSP>" — and left this one, which is the more common shape, because a
#: pasted ingredient carries its zero-width space at a word break.
SPACES = re.compile(r"\s+")

#: Letters that survive NFKD and are not what an ASCII rule can see.
#:
#: The premise of folding is "fold the text, and the rules can be ASCII". It held for
#: accents and ligatures and not for these: œ, æ, ø, ð, þ, đ, ł and ı have no
#: decomposition, so "bœuf" stayed "bœuf", "cœliaque" never became "coeliaque", and —
#: worse — three engines then disagreed about the boundary beside them. JavaScript's `\b`
#: is ASCII-only, so the browser read "GFœ" as the claim "GF" with nothing after it and
#: cleared the soy sauce beside it; Python and ICU read it as one word and did not.
#: Python's `re.IGNORECASE` alone knows that ı is i, so the server flagged "marmıte" and
#: both clients were silent. These are spelled out, in the one place all three fold.
LATIN_FOLD = str.maketrans({
    "\u0153": "oe", "\u0152": "OE", "\u00e6": "ae", "\u00c6": "AE", "\u00f8": "o",
    "\u00d8": "O", "\u0111": "d", "\u0110": "D", "\u0142": "l", "\u0141": "L",
    "\u00f0": "d", "\u00d0": "D", "\u00fe": "th", "\u00de": "TH", "\u0127": "h",
    "\u0126": "H", "\u014b": "n", "\u014a": "N", "\u0167": "t", "\u0166": "T",
    "\u0131": "i", "\u0138": "k", "\u017f": "s",
})
#: Every dash a keyboard, Word, Notes or a PDF writes, read as the ASCII hyphen. The
#: hyphen has been read both ways since the first sweep — "soy-sauce" is two words and
#: "bar-ley" is one — and only the ASCII one was: U+2011 (Word's non-breaking hyphen),
#: U+2010 (what PDF text extraction emits at a line break), the en and em dashes and
#: the minus sign each hid every multi-word term outright, on all three ports at once.
DASHES = re.compile("[\u2010\u2011\u2012\u2013\u2014\u2015\u2027\u2043\u2212\u2e3a\u2e3b]+|-{2,}")


def opaque(ch: str) -> bool:
    """A letter or a digit from a script no rule is written in.

    What is left after folding is either ASCII or a symbol every engine agrees is not a
    word character — except a letter from another script, which Python and ICU count as
    part of a word and JavaScript does not. That disagreement flipped "味噌miso" between
    the browser and the server. So a foreign letter becomes a question mark: it breaks
    the word on every port alike (the rule beside it still matches), and it is doubt, so
    a claim it touches never travels. An unknown letter is the safe direction on both
    counts (CLAUDE.md §1).
    """
    return ord(ch) > 0x7F and unicodedata.category(ch)[0] in "LN"


def strip_invisible(text: str) -> str:
    """Everything that must happen before a rule can match: invisibles, whitespace runs,
    and diacritics.

    Folding is the third thing the three engines forced. JavaScript's `\\b` and `\\w` are
    ASCII-only, so `\\bbl[ee]\\b` with an accent matches in Python and in ICU and *not* in
    the browser — the same shape as the ICU-versus-Python boundary bug that hid gluten on
    the iPad once already. Rather than write seven regexes that three engines happen to
    agree on, the text is folded and the rules are ASCII. `strip_diacritics` is the
    notebook's existing folder, pinned by its own fixture and ported to both clients.
    """
    text = APOSTROPHE.sub("'", SOFT_HYPHEN.sub("", text))
    # Before the diacritic fold, not after: folding is where the ports disagreed about
    # the combining grapheme joiner and the variation selectors, and a character that is
    # already a space is a character NFKD never sees.
    text = "".join(" " if is_separator(c) else c for c in text)
    text = DASHES.sub("-", strip_diacritics(text).translate(LATIN_FOLD))
    text = "".join("?" if opaque(c) else c for c in text)
    return SPACES.sub(" ", text)


def blank(text: str) -> bool:
    """Whether there is nothing here to scan — by the same fold the scan uses.

    Each port trimmed with its own idea of whitespace, so a row that was only a newline
    counted as an ingredient on the iPad and not on the server, and a lone NEL counted in
    the browser and not in Python: three "3 rows checked" that were not the same three
    rows. `is_separator` is the one definition the fixtures pin, so it decides here too.
    """
    return not strip_invisible(text).strip()


#: Where one ingredient line stops describing one thing and starts describing another.
#:
#: `CLEARED` used to be tested against the whole `name + note`, so a cleared phrase
#: *anywhere* in the row cleared every risk in it. "all-purpose flour, plus corn flour
#: for dusting" scanned clean: "corn flour" cleared the row and the wheat flour beside
#: it was never checked. So did "soy sauce" with the note "or use a rice flour slurry".
#: No exotic input — a comma. All three ports were identical, because parity guarantees
#: they are wrong together, and all 21 fixture cases tested a single clean phrase.
#:
#: Splitting is deliberately eager, and that asymmetry is the whole point: splitting too
#: much reports a risk a cook then dismisses, splitting too little feeds a celiac gluten
#: (CLAUDE.md §1). One of those is an annoyance and the other is a hospital.
#: Note what is *not* a separator: parentheses. "soy sauce (certified GF)" is one
#: thing described twice, the same way a note describes a name — splitting it would
#: flag a bottle the cook has already checked, and a warning that cries wolf is how
#: the one that matters gets ignored.
#: The conjunctions of all four languages. The splitter spoke English only, so
#: "Mehl und Reismehl" was one clause and the cleared "reismehl" cleared the wheat
#: flour beside it — the exact defect this whole module was rewritten for, still
#: live in German, French and Romanian because the joining word was not English.
#: `with`, `+`, `&` and `:` join two ingredients as readily as a comma, and none of
#: them was a separator: "all-purpose flour with rice flour for dusting" was one clause
#: and the rice flour cleared the wheat flour beside it. The colon excludes a following
#: digit, because "1:1" is a ratio and splitting it turned the substitutions table's own
#: "gluten-free 1:1 flour blend" into a wheat warning — and the full stop excludes one
#: for the same reason, so "1.5 kg" stays whole.
#:
#: A **sentence** boundary is a clause boundary too. It was not, so a prose step —
#: "Dust with rice flour. Then dredge the beef in flour." — was one clause, and the
#: cleared rice flour in the first sentence cleared the wheat flour in the second. That
#: is the module's founding defect again, in the text `scan_steps` had just started
#: reading (CLAUDE.md §1).
#:
#: A bullet, a pipe, a Japanese or a low comma: the punctuation a pasted list is made of.
#: Line breaks are handled in `readings`, because a line break is ambiguous in a way
#: a comma is not.
CLAUSE = re.compile(
    # A claim is about the thing beside it, and these all put something else between.
    # "Dust the pan with flour before adding the gluten free batter" was one clause, so
    # a claim about the *batter* cleared the *flour*; likewise "Serve the soy sauce on
    # the side for the gluten free guests". Splitting is the eager direction on purpose.
    # The list is not what makes that safe any more — `matches` lets a claim clear only
    # what it stands beside — but a clause that is two things is still two things.
    r"[,;/+&!|]|[:.](?!\d)|"
    "[\u00b7\u2022\u2023\u25e6\u25aa\u25a0\u25cf\u25ba\u25b8\u25b9\u3001\u201a]|"
    r"\bwith\b|\bmit\b|\bavec\b|\bcu\b|"
    r"\bfor\b|\bbefore\b|\bafter\b|\bfrom\b|\bexcept\b|\bbesides?\b|\bwhile\b|"
    r"\bthen\b|\buntil\b|\binto\b|\bonto\b|\bin\b|\bon\b|\bover\b|\bunder\b|"
    r"\bfur\b|\bvor\b|\bnach\b|\bpour\b|\bavant\b|\bapres\b|\bpentru\b|"
    r"\bor\b|\bplus\b|\band\b|\bund\b|\boder\b|\bet\b|\bou\b|\bsi\b|\bsau\b",
    re.I,
)


def clauses(text: str) -> list[str]:
    """The parts of an ingredient line that describe different things."""
    return [part for part in (p.strip() for p in CLAUSE.split(text)) if part]


#: A line break, a tab, a dash with air on both sides, an arrow: the ways a pasted list
#: separates its items, and none of them was a clause boundary. `strip_invisible` folds
#: a newline to a space and a space is not a separator, so "flour\nrice noodles (gluten
#: free)" was one clause, the bracket qualified the whole of it, and the flour vanished.
#: Pasted Notes text is the commonest shape of all, and on the method path a two-line
#: step is already in the fixtures.
#:
#: But a line break inside a term is real too — a narrow PDF column wraps "soy\nsauce" —
#: so the break is read both ways, exactly as the hyphen is: joined, and broken.
HARD_BREAK = re.compile("[\n\r\v\f\t\u0085\u2028\u2029]+")
SPACED_DASH = re.compile("(\\s)[-\u2010\u2011\u2012\u2013\u2014\u2015\u2212]+(?=\\s)")
ARROW = re.compile("\\s*(?:[-=]+>|[\u2192\u21d2\u2794\u279c\u27f6])\\s*")


def _joined(text: str) -> str:
    text = HARD_BREAK.sub(" ", text)
    text = SPACED_DASH.sub(r"\1 ", text)
    return ARROW.sub(" ", text)


def _broken(text: str) -> str:
    text = HARD_BREAK.sub(" ; ", text)
    text = SPACED_DASH.sub(r"\1; ", text)
    return ARROW.sub(" ; ", text)


def _has_break(text: str) -> bool:
    return bool(HARD_BREAK.search(text) or SPACED_DASH.search(text) or ARROW.search(text))


def readings(raw: str) -> list[str]:
    """Every way this text could be read once the invisibles are resolved.

    A hyphen and a zero-width character are the same ambiguity: "soy-sauce" and
    "soy<ZWSP>sauce" are two words joined, "bar-ley" and "bar<ZWSP>ley" are one word
    split. `strip_invisible` renders both as a space, which finds the first and loses the
    second — "bar<ZWSP>ley" became "bar ley" and matched nothing. Both readings, as the
    soft hyphen has always had.

    The closed reading closes the invisible **in place** and nothing else. It used to
    strip every space in the field, which rescued a name that was exactly one rule word
    ("bar<ZWSP>ley") and lost every other: "pearl bar<ZWSP>ley" read as "pearl bar ley"
    and as "pearlbarley", and `\\bbarley\\b` matches neither (CLAUDE.md §1).
    """
    out: list[str] = []
    variants = [raw]
    # A soft hyphen is the hyphen's ambiguity in invisible ink, so it gets the hyphen's
    # treatment: closed up ("bar-ley" is "barley") *and* opened out ("soy-sauce" is two
    # words). It was only ever closed up, so "soy<SHY>sauce" became "soysauce" and every
    # multi-word rule stopped matching — the same shape as the "soy<ZWSP> sauce" defect,
    # in the one invisible that had been handled first and never revisited.
    if SOFT_HYPHEN.search(raw):
        variants.append(SOFT_HYPHEN.sub(" ", raw))
    # Closed up, but only when a format character was actually there. The test used to
    # be `text != raw`, which is true of any fold — a diacritic or an apostrophe — so
    # "doesn’t say gluten free" also produced the space-free reading
    # "doesn'tsayglutenfree", where `n't\b` has no boundary to match and the doubt
    # vanished. It is the same test in all three ports, which `!= raw` was not.
    if any(is_ignorable(c) for c in raw):
        variants.append("".join(c for c in raw if not is_ignorable(c)))
    for variant in variants:
        forms = [_joined(variant)]
        if _has_break(variant):
            forms.append(_broken(variant))
        for form in forms:
            text = strip_invisible(form)
            for reading in (text, text.replace("-", "") if "-" in text else ""):
                if reading and reading not in out:
                    out.append(reading)
    return out


COMPILED = [(rule, re.compile(hyphenated(rule.term), re.I)) for rule in RULES]


def _masked(text: str, spans: list[tuple[int, int]]) -> str:
    chars = list(text)
    for start, end in spans:
        for i in range(start, end):
            chars[i] = " "
    return "".join(chars)


def matches(clause: str, doubted: bool = False) -> list[Rule]:
    """The rules this clause trips, once its cleared products are gone and a claim has
    cleared whatever it stands beside.

    A claim used to clear the whole clause it sat in. That is right for "gluten-free
    soy sauce" and wrong for "Add soy sauce to the gluten-free marinade", where the claim
    is about the marinade — and the splitter's joiner list was the only thing between the
    two. That list had "with" and "for" and "in" and not "to", so the commonest English
    joiner of all cleared the soy sauce, in every language, on every surface, and the
    next missing joiner would have done the same (CLAUDE.md §1).

    So a claim clears a term only when what stands between them is filler — "the",
    "500 g", "marked" — or another rule term, since "gluten-free flour tortilla" is one
    noun phrase. A joiner the splitter does not know is now a word that is *not filler*,
    and the claim stops at it. The enumeration fails safe.

    Every rule that matches is reported, not the first: "seitan soy sauce" is two things
    to swap, and the shopping list and the substitutions table key on the term.
    A term the claim itself contains — "gluten" inside "gluten-free" — is not a risk.
    """
    text = without_products(clause)
    claims = [m.span() for m in CLEARED_CLAIM.finditer(text)]
    found = [(rule, [m.span() for m in pattern.finditer(text)]) for rule, pattern in COMPILED]
    found = [(rule, spans) for rule, spans in found if spans]
    masked = _masked(text, [span for _, spans in found for span in spans])

    def covered(span: tuple[int, int]) -> bool:
        return any(c[0] < span[1] and span[0] < c[1] for c in claims)

    def vouched(span: tuple[int, int]) -> bool:
        if doubted:
            return False
        for c_start, c_end in claims:
            between = masked[c_end:span[0]] if c_end <= span[0] else masked[span[1]:c_start]
            if only_filler(between):
                return True
        return False

    # One word, one risk. "bread crumbs" trips the crumb rule and the bread rule on the
    # same letters, and "Weizenmehl" trips `weizen` and `mehl` on adjoining ones; the
    # cook needs to hear each once. Words apart are things apart: "seitan soy sauce" is
    # two swaps, and it is reported as two.
    taken: list[tuple[int, int]] = []
    out: list[Rule] = []
    for rule, spans in found:
        for span in spans:
            if covered(span) or vouched(span):
                continue
            if any(t[0] <= span[1] and span[0] <= t[1] for t in taken):
                continue
            taken.append(span)
            if rule not in out:
                out.append(rule)
    return out


def scan_ingredients(ingredients: list[dict]) -> list[dict]:
    """Risky rows: [{ingredient, term, why}] — a cleared phrasing passes its own clause.

    **A name and its note are scanned separately.** They used to be joined with a plain
    space and split on `CLAUSE`, and a plain space is not a separator, so the whole row
    was one clause and one cleared product word anywhere in it cleared every rule in it:

        "soy sauce"         note "out of tamari"               -> []
        "all-purpose flour" note "rice flour for dusting"      -> []
        "all-purpose flour" note "do not use rice flour"       -> []

    That is the "all-purpose flour, plus corn flour for dusting" defect this module was
    rewritten for, still live — the earlier fix only reached the phrasings that happen to
    contain a comma, "or", "plus" or "and". Fourteen of fourteen realistic notes on
    all-purpose flour and eight of eight on soy sauce scanned clean, `evaluate` returned
    `ok`, and `scanned()` reported twenty-five rules run and nothing found (CLAUDE.md §1).

    The name is the pot and everything else qualifies it — the note, and each bracketed
    aside, which is a note punctuated differently — so a *claim* in a qualifier clears
    the name (see `qualifies`) and a *product* in one does not.

    A hyphen is read both ways, because it means both things — see `readings`.
    """
    risks: list[dict] = []
    for ing in ingredients:
        name = str(ing.get("name", ""))
        note = str(ing.get("note") or "")
        seen: set[str] = set()
        principal, asides = parts(name)
        # Everything that qualifies the name, each kept **whole**, brackets and all.
        # They used to be split first, which put "gluten free" in one qualifier and
        # "(check the label)" in another — so the doubt never reached the claim it
        # doubts and "gluten free (check the label)" cleared. A bracket separates
        # things for the purpose of finding gluten and joins them for the purpose of
        # doubting a claim; both of those are the safe direction (CLAUDE.md §1).
        sources = [a for a in asides if not blank(a)]
        if not blank(note):
            sources.append(note)
        principal_readings = [] if blank(principal) else readings(principal)
        # A claim can only vouch for a single thing. It used to drop the whole
        # principal, so a bracket anywhere in a sentence silenced everything in it:
        # "Serve over rice noodles (gluten free) with soy sauce." scanned clean. If the
        # principal describes more than one thing — in *any* reading of it, and a line
        # break is read as a list as well as a wrap — a claim attached to one of them
        # cannot cover them all.
        single = all(len(clauses(r)) <= 1 for r in principal_readings)
        # Doubt is read across **everything** in the row, not one part at a time. A claim
        # in the bracket and the doubt in the note sat in different sources, so the doubt
        # never reached the claim: "soy sauce (GF)" noted "check the label" scanned
        # clean, and so did 1890 of 1890 combinations of that shape. Then the same
        # boundary one field over: `doubted` gated only the *travelling* claim, so a
        # claim written in the name — "gluten-free soy sauce" — with "check the label"
        # in the note cleared itself, and the doubt the app had just found was thrown
        # away. One flag for the row, read over the name too, and no claim anywhere in
        # the row clears anything while it is set (CLAUDE.md §1).
        # Folded before the claim is removed, not after: "fără gluten" with its
        # diacritics is a claim, and removing the ASCII spelling from the raw text left
        # "fara" behind to read as doubt.
        doubted = any(DOUBT.search(without_claims(strip_invisible(s))) for s in sources) or \
            any(DOUBT.search(without_claims(r)) for r in principal_readings)
        qualified = single and not doubted and any(qualifies(s) for s in sources)
        fields = [] if qualified else [principal]
        # The qualifiers are scanned on their own account, and *there* the brackets are
        # split out again, so a product inside one cannot clear the text around it.
        for source in sources:
            head, inner = parts(source)
            fields.append(head)
            fields.extend(inner)
        for field in fields:
            if blank(field):
                continue
            for reading in readings(field):
                for clause in clauses(reading):
                    for rule in matches(clause, doubted):
                        if rule.term not in seen:
                            seen.add(rule.term)
                            risks.append({"ingredient": name, "term": rule.term,
                                          "why": rule.why})
    return risks


def label_checks(ingredients: list[dict]) -> list[str]:
    """Rows the *shopping list* would ask a label question about, by name.

    The two tiers are a written decision (`SHOP_ONLY`): a broth or a paprika is fine
    made from scratch and routinely hides wheat once jarred, so the question belongs
    where you are holding the package. What was not decided is that a recipe page should
    print "nothing found" over a row its own shopping list will flag. Silence and a
    disagreement look identical, and the cook meets the disagreement in the shop.

    Blunt on purpose, like `ShoppingLine.check_gluten`: no clearing, no clause splitting.
    You are choosing between bottles and the one in your hand is not yet the one the
    recipe assumed.
    """
    out: list[str] = []
    for ing in ingredients:
        name = str(ing.get("name") or "")
        probe = strip_invisible(name).lower()
        if any(term in probe for term in SHOP_ONLY) and name not in out:
            out.append(name)
    return out


def scan_steps(steps: list[dict]) -> list[dict]:
    """Risky method steps: `[{step, text, term, why}]`, one entry per rule per step.

    The audit read ingredient rows and nothing else, so a recipe that dredges beef in
    flour, thickens with a roux or finishes with a splash of soy sauce — all of them
    written in the method, where a cook writes what happens rather than what to buy —
    scanned clean, and `scanned()` reported every rule run over every row and nothing
    found. A gluten-free ingredient list is not a gluten-free dish (CLAUDE.md §1).

    Kept apart from `scan_ingredients` rather than folded into it: a step is prose, so
    it is likelier to mention a food without putting it in the pot ("also good on cold
    noodles"), and a surface should be able to say *where* it found the thing. Same
    rules, same clearing, different question.

    `step` is the index in the list **as given**, blanks included. The number a cook is
    sent to is the number cook mode and the printed card put on the step, and those
    count the stored list; a blank step is skipped, never renumbered around.
    """
    risks: list[dict] = []
    for index, step in enumerate(steps):
        text = str(step.get("text") or "")
        if blank(text):
            continue
        for hit in scan_ingredients([{"name": text}]):
            risks.append({"step": index, "text": text, "term": hit["term"], "why": hit["why"]})
    return risks


def risks_for(ingredients, steps=None) -> list[dict]:
    """Every hidden-gluten risk in a recipe body — the rows **and** the method.

    One function rather than a copy at each call site. There were four, each computed
    from the ingredient rows alone, so a recipe whose gluten is only in the method
    (dredge in flour, thicken with a roux, toss in panko) was imported, printed and
    answered for with `gf_risks: []`. Copies is how they drifted (CLAUDE.md §1).

    Accepts dicts or pydantic models, because the callers hold both.
    """
    def as_dict(item):
        return item if isinstance(item, dict) else item.model_dump()

    rows = [as_dict(i) for i in (ingredients or [])]
    lines = [as_dict(s) for s in (steps or [])]
    return scan_ingredients(rows) + [
        {"ingredient": f"step {m['step'] + 1}", "term": m["term"], "why": m["why"]}
        for m in scan_steps(lines)
    ]


def scanned(ingredients: list[dict], steps: list[dict] | None = None) -> dict:
    """`{rules, checked, risks}` — what ran, over how much, and what it found.

    `scan_ingredients` returns `[]` for a clean recipe and `[]` for no recipe at all, so
    a screen cannot tell "eighteen rules ran over eleven rows and found nothing" from
    "nothing ran". Those are not the same statement and a cook with celiac should not be
    shown the same thing for both (CLAUDE.md §1).

    It is additive on purpose: `scan_ingredients` keeps its shape and its callers, and
    the surfaces that want to say what they checked ask for this instead.

    The method is scanned as stored, not with its blanks removed first: the step number
    in a method risk has to be the number every other surface prints, and this filtered
    the list and then numbered the survivors, so a blank second step sent a cook to
    "step 2" for gluten that was in step 3.
    """
    rows = [i for i in ingredients if not blank(str(i.get("name") or ""))]
    lines = list(steps or [])
    return {
        "rules": len(RULES),
        "checked": len(rows),
        "risks": scan_ingredients(rows),
        # What the method said, counted separately, because "nothing found" over eleven
        # ingredients is a different statement from "nothing found" over the dish.
        "steps_checked": sum(1 for s in lines if not blank(str(s.get("text") or ""))),
        "method_risks": scan_steps(lines),
        # And what the shopping list will ask about, so "nothing found" cannot read as
        # the app's final word when the app's own list disagrees with it.
        "label_checks": label_checks(rows),
    }


def is_reference(category) -> bool:
    """Whether a recipe is a card rather than a meal — and so not audited.

    What marks one is `category == "Reference"`, not `noscale`. `noscale` was standing in
    for it, and the two are different statements: "Reference" means this is a card rather
    than a meal, and `noscale` means the arithmetic does not apply — a single omelette, a
    bake that cannot be doubled. Ticking "Doesn't scale" on a real dinner took it out of
    the celiac sweep and printed the all-clear tick beside it (CLAUDE.md §1). The list
    and the audit were fixed; the diner-check route still read `noscale`, and refused a
    noscale dinner as "a reference card" while the list flagged it `swap`.
    """
    return str(category or "").strip().lower() == "reference"


def audit(recipes) -> list[dict]:
    """One row per recipe: verdict 'warning' (gf=true but risky), 'candidate'
    (not flagged gf and nothing risky), 'reference' (a card, not a meal), or 'ok'.

    A reference card is reported rather than skipped: the hidden-gluten card itself is
    one, and scanning it would flag every term it exists to list, but dropping it
    silently meant a recipe left the audit without saying so. A row that says "not
    audited, and why" is the difference between a decision and a disappearance.
    """
    out: list[dict] = []
    for recipe in recipes:
        current = next((v for v in recipe.versions if v.is_current), None)
        if current is None:
            continue
        if is_reference(getattr(recipe, "category", "")):
            out.append({"slug": recipe.slug, "title": recipe.title, "gf": recipe.gf,
                        "risks": [], "verdict": "reference"})
            continue
        # The method too. The sweep read ingredient rows only, so it printed the green
        # all-clear over a GF-flagged roux and offered to mark a flour-dredged braise
        # gluten-free — the page whose whole job is to catch that (CLAUDE.md §1).
        risks = risks_for(current.ingredients, current.steps or [])
        if recipe.gf and risks:
            verdict = "warning"
        elif not recipe.gf and not risks:
            verdict = "candidate"
        else:
            verdict = "ok"
        out.append(
            {
                "slug": recipe.slug,
                "title": recipe.title,
                "gf": recipe.gf,
                "risks": risks,
                "verdict": verdict,
            }
        )
    return out
