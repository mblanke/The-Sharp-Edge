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


# An ingredient matching a rule is risky unless it also matches CLEARED.
#: The rules speak the four languages the app captures in.
#:
#: `services/ingredients.py` parses en, fr, de and ro — dictation, photo import, the
#: whole capture path — and these rules were English only. Every German, French and
#: Romanian ingredient scanned clean: Sojasauce, Weizenmehl, Gerste, Paniermehl, Bier,
#: sauce soja, farine de blé, orge, chapelure, sos de soia, făină de grâu. This notebook
#: already holds a German recipe and a Romanian one. A recipe captured in the language
#: the household actually cooks in was the one guaranteed to pass (CLAUDE.md §1).
#:
#: Two things the other languages force that English did not. German compounds, so the
#: stems match without a trailing boundary — `weizen` has to find *Weizenmehl* — which
#: is why `buchweizen` (buckwheat) and `reismehl` (rice flour) are in `CLEARED`: the
#: cleared list is checked first, per clause, and catches the compound that is fine.
#: And diacritics, spelled as character classes (`bl[ée]`, `f[ăa]in[ăa]`, `bi[èe]re`)
#: rather than folded, so nothing about how the existing English rules match changes.
RULES: list[Rule] = [
    Rule(r"soy sauce|soya sauce|sojaso(ss|s)e|sojasauce|sauce soja|sos de soia",
         "usually wheat-brewed — use GF tamari"),
    Rule(r"\bshoyu\b", "wheat-brewed soy sauce"),
    Rule(r"worcesters?(hire)? sauce|worcestershire",
         "often contains malt vinegar (US); Lea & Perrins Canada is GF"),
    Rule(r"\bmalt(ed|s)?\b|malt vinegar|malt extract|\bmalz",
         "malt is barley"),
    Rule(r"\bbarley\b|\bgerste|\borge\b|\borz\b", "gluten grain"),
    Rule(r"\brye\b|\broggen|\bseigle\b|\bsecara\b", "gluten grain"),
    Rule(r"\bwheat\b|\bweizen|\bble\b|\bgrau\b", "gluten grain"),
    # `mehl\b` is a suffix match, for the German compounds whose stem is at the end
    # (Weizenmehl). `\bmehl` is the prefix one, for Mehlschwitze — a roux — which the
    # suffix form could never reach.
    Rule(r"\bflours?\b|mehl\b|\bmehl|\bfarines?\b|\bfaina\b", "wheat unless explicitly GF"),
    Rule(r"\bpanko\b|breadcrumbs?|bread crumbs?|paniermehl|semmelbrosel|"
         r"\bchapelure\b|\bpesmet\b",
         "wheat bread"),
    Rule(r"\bcouscous\b|\bsemolina\b|\bfarro\b|\bspelt\b|\borzo\b|"
         r"\bgriess\b|\bsemoule\b|(?<!sel )\bgris\b|\bdinkel|\bepeautre\b",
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
    Rule(r"\bgravy\b|\bbisto\b", "gravy is thickened with flour unless it says otherwise"),
    # Above the shop tier, not in it: `SHOP_ONLY` is for things that are fine made from
    # scratch, and gravy from scratch is flour and fat — the roux rule one word away.
    Rule(r"oyster sauce|austernso(ss|s)e|sauce d.huitre", "often contains wheat"),
    Rule(r"\bmiso\b", "some miso is barley-based"),
    Rule(r"\bbeers?\b|\blagers?\b|\bstouts?\b|\bales?\b|\bporters?\b|\bpilsner|"
         r"\bipa\b|\bshandy\b|hefeweizen|witbier|\bbier\b|\bbiere\b|\bbere\b",
         "barley malt"),
    Rule(r"\bseitan\b", "is wheat gluten"),
    # Not `broth` or `stock`: those are fine made from scratch, so they are a shopping
    # warning and not a recipe one (`shopping.SHOP_ONLY`, and the `shop` tier in
    # test_the_card_and_the_code_agree.py). A bouillon cube is always a bought thing.
    Rule(r"bouillon|broth base|stock cube|bruhwurfel|\bbruhe\b",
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
         # German compounds run both ways: `\bbrot\b` found neither Butterbrot nor
         # Schwarzbrot, because the stem is at the end.
         # `brot\b` is the suffix form, for Butterbrot and Schwarzbrot, and it matches
         # a standalone "Brot" too. The prefix form `\bbrot` is *not* here: it matched
         # English "broth", which is shop-tier by decision — caught by the shop list's
         # own test and by the seeded goulash, not by me.
         r"brot\b|\bsemmel|\bbrotchen\b|\bknodel\b|\bzwieback\b|"
         r"\bpain\b|\bpaine\b",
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
         r"\bnoodle|\budon\b|\bramen\b|\bsoba\b|\bnudel|\bspa(e)?tzle\b|paste fainoase|"
         r"rigatoni|fusilli|farfall|tagliatelle|pappardelle|vermicelli|\bgnocch|"
         r"\bziti\b|bucatini|orecchiette|rotini|conchiglie|cavatappi|capellini|"
         r"angel hair|cannelloni|manicotti|gemelli|campanelle|paccheri|casarecce|"
         r"\btrofie\b|ditalini|agnolotti|cappelletti|\bfideo\b|\bstelline\b|"
         r"\bmafalde\b|\bbaked ziti\b|\bcouscous\b|\bteigwaren\b|\bnouille|\bpates\b|"
         r"\bschnitzel\b",
         "wheat pasta unless explicitly GF"),
    Rule(r"\bpastr(y|ies)\b|\bphyllo\b|\bfilo\b|pie crust|\bdoughs?\b|\bcroissant|"
         r"\bteig\b|\bbatters?\b|\bstuffing\b|\bbiscuit",
         "wheat pastry unless explicitly GF"),
    Rule(r"\broux\b", "a roux is flour and fat"),
    Rule(r"\bbreaded\b|\bbreading\b|\bbatter.?(ed|fried)\b|fish sticks?|"
         r"fish fingers?|\bschnitzel\b|\btempura\b|\bkatsu\b|\bmilanese\b",
         "a crumb or batter coating is wheat unless explicitly GF"),
    Rule(r"\bcracker|\bpretzel|\bmatzo|\bmatzah\b|\brusks?\b|\bcookies?\b|"
         r"\bbrownies?\b|ladyfinger|\bwafers?\b|\bshortbread\b|\bbiscotti\b|"
         r"sponge cake|pound cake|angel food cake|sponge fingers?|\bsavoiardi\b|"
         r"\bgenoise\b|\bmadeleine|\bbiscuits?\b|\bfruitcake\b|\bshortcake\b|"
         r"\bcupcakes?\b|\bdoughnut|\bdonut|\bcake mix\b",
         "wheat"),
    Rule(r"pie crust|pie shell|pizza crust|pizza base|pizza dough|tart shell|"
         r"pastry case|graham crust|\bcrepes?\b|\bcrepe\b|\bwaffles?\b|"
         r"\bpierogi|\bblini\b|\bblintz",
         "wheat pastry or batter unless explicitly GF"),
    Rule(r"\bpitas?\b|\bnaans?\b|chapati|\bflour tortilla|\btortillas?\b|\bwraps?\b|"
         r"\bwrapper|\bdumpling|\bwonton|\bgyoza\b|\broti\b|\bparatha|\bpuri\b|"
         r"\blavash\b|\binjera\b",
         "wheat flatbread or wrapper unless explicitly GF"),
    Rule(r"\bbulgur\b|\bfreekeh\b|\beinkorn\b|\bemmer\b|\bkamut\b|triticale|"
         r"\bdurum\b|\bgraham\b|\bvollkorn|\bmaida\b|\batta\b|\bfarina\b|"
         r"\btabbouleh\b|\btabouli\b|\bseitan\b",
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
    # product and the rest of its word, so a compound whose head is a rule term —
    # "buckwheat flour", "cassava flour" — must be named whole or the head is left
    # behind as a wheat warning on a gluten-free ingredient.
    r"rice flour|almond flour|corn flour|chickpea flour|potato flour|oat flour|"
    r"buckwheat flour|sorghum flour|teff flour|millet flour|tapioca flour|"
    r"cassava flour|coconut flour|quinoa flour|amaranth flour|\barrowroot|"
    r"gram flour|besan\b|masa harina|\bcornmeal|\bpolenta\b|\bcornstarch|"
    r"corn starch|potato starch|tapioca starch|\bxanthan\b|\bpsyllium\b|"
    r"reismehl|mandelmehl|maismehl|kichererbsenmehl|kartoffelmehl|"
    r"farine de riz|farine d.amande|farine de mais|farine de pois chiche|"
    r"faina de orez|faina de porumb|"
    r"buckwheat|buchweizen|sarrasin|hrisca|"
    # The wheat-food rules above name a shape, not a grain, so the versions of that
    # shape made from something else have to be named here or every one of them
    # becomes a false warning.
    r"rice noodle|rice paper|rice pasta|glass noodle|bean thread|shirataki|"
    r"rice vermicelli|mung bean vermicelli|quinoa pasta|brown rice pasta|"
    r"potato gnocchi|cauliflower gnocchi|100.? buckwheat|buckwheat soba|"
    r"rice cracker|rice cake|corn cake|lettuce cup|rice wrapper|"
    r"summer roll|rice paper roll|"
    # Soft drinks the beer rule reaches by their names: `\bales?\b` finds the "ale" in
    # ginger ale, and none of these is brewed from barley. `constraints.py` already
    # cleared them for the *alcohol* constraint and the gluten rules never had.
    r"ginger ale|ginger beer|root beer|birch beer|sarsaparilla|"
    r"corn pasta|chickpea pasta|lentil pasta|corn tortilla|lettuce wrap|"
    r"rice cracker|seed cracker|zucchini noodle|courgette noodle|veggie noodle|"
    r"\bzoodle|spiralized|palmini",
    re.I,
)

#: A literal space in a rule also matches a hyphen: "soy sauce" finds "soy-sauce".
#: Only spaces *inside* a term, never the regex's own syntax.
def hyphenated(term: str) -> str:
    return term.replace(" ", "[ -]")


def cleared_by(pattern: re.Pattern, clause: str, context: str | None = None) -> bool:
    """Whether `pattern` clears `text`: the term is there, and nothing around it doubts it.

    The doubt test used to guard the claim tier only — `CLEARED_PRODUCT` returned True on
    the first line of `clears`, before doubt was considered — on the reasoning that nobody
    writes "not tamari" as a warning. A celiac household writes exactly that:

        "soy sauce"         note "out of tamari"
        "all-purpose flour" note "do not use rice flour"

    A product is a noun and a claim is an assertion, but a *sentence* around either one can
    reverse it, and the sentence is what a cook actually types. One test, both tiers.
    """
    found = pattern.search(clause)
    if found is None:
        return False
    # Doubt is read over the whole line, not just the clause the term sits in. The
    # splitter exists so a cleared *term* in one clause cannot clear another — but it
    # was also separating a doubt word from the claim it doubts, so a comma disarmed
    # it: "gluten free, but not the one we have" and "not sure, gluten free?" both
    # cleared. A term still clears only its own clause; only the doubt test widens.
    rest = (clause if context is None else context).replace(found.group(0), " ", 1)
    return DOUBT.search(rest) is None


#: A cleared product, plus the rest of the word it starts. See `without_products`.
#:
#: Longest alternative first, because regex alternation is leftmost-first: with
#: `buckwheat` listed before `buckwheat soba`, the short one matched and left "soba"
#: behind as a wheat warning on buckwheat noodles. And a literal space matches a hyphen,
#: exactly as it does in a rule, or "rice-flour" loses only "rice".
CLEARED_PRODUCT_WORD = re.compile(
    "(?:"
    + "|".join(hyphenated(alt) for alt in
               sorted(CLEARED_PRODUCT.pattern.split("|"), key=len, reverse=True))
    + r")\w*",
    re.I,
)

CLEARED_CLAIM = re.compile(
    r"certified gf|gluten[- ]?free|glutenfrei|sans gluten|fara gluten|\bgf\b",
    re.I,
)

#: Words that turn a gluten-free claim into a question, a want, or its opposite. Checked
#: against the clause with the claim itself removed, so "sans" and "fara" can appear here
#: without disarming the clearings they are part of.
#: A question mark is structural and not a word: "gluten free?" is a question, and a
#: question is not an assertion however it is phrased. It leads the list because every
#: lexical entry after it is a guess at how somebody might have phrased one.
DOUBT = re.compile(
    r"\?|\bis it\b|"
    r"\bcheck\b|\bverify\b|\bconfirm\b|\bprobably\b|\bmight\b|\bshould\b|"
    r"\bthink\b|\bassume\b|\bsupposedly\b|\bapparently\b|\bhopefully\b|"
    r"\bnot\b|\bno\b|\bnon\b|n't\b|\bwithout\b|\bunavailable\b|\bunless\b|"
    r"\bneed(s|ed)?\b|\bfind\b|\bsubstitut|\bsub\b|\balternative\b|\boption\b|"
    r"\binstead\b|\btbd\b|\bwhether\b|\bunsure\b|\bif\b|\bmaybe\b|"
    r"\bout of\b|\bran out\b|"
    r"\bnicht\b|\bkein|\bohne\b|\bpas\b|\baucun|\bnu\b|\bfara\b",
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
FILLER = frozenset("""
    this that it its these those they them one ones both all
    is are was were be been s
    the a an and or of in on for
    certified verified guaranteed entirely completely fully totally definitely really
    100 percent pct
    version brand label bottle jar packet box kind type variety sort option
    we i you use used using using buy bought get got have has had ours mine yours
    ist sind das der die den dem es dieser diese dieses ganz
    est sont le la les ce cet cette c de du tout
    este sunt e acest aceasta asta
""".split())


def only_filler(text: str) -> bool:
    """Whether this text says nothing but grammar — no subject of its own."""
    return all(token in FILLER for token in re.split(r"[^0-9a-z]+", text.lower()) if token)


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

    The match runs to the end of its word, because German compounds put the head there:
    "Buchweizenmehl" must go entirely, or the `mehl` left behind is a wheat warning on
    buckwheat flour.
    """
    return CLEARED_PRODUCT_WORD.sub(" ", text)


def clears(clause: str, context: str | None = None) -> bool:
    """Whether this clause takes a risk off the table.

    Read with the hyphen as a space as well, for the same reason the rules are: a cook
    writes "rice-flour" and a line break writes "gluten-free". Clearing has to tolerate
    the hyphen exactly as far as the rules do, or reading it both ways turns a cleared
    ingredient into a warning.

    Both tiers are tried even when the first is blocked by doubt: "faina de orez fara
    gluten" has a product with `fara` beside it *and* a claim that survives, and it is the
    claim that clears it.
    """
    line = clause if context is None else context
    for text, seen in ((clause, line), (clause.replace("-", " "), line.replace("-", " "))):
        if cleared_by(CLEARED_CLAIM, text, seen):
            return True
    return False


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
PARENTHETICAL = re.compile(r"\(([^)]*)\)")


def parts(field: str) -> tuple[str, list[str]]:
    """The text outside the brackets, and each bracketed aside."""
    return PARENTHETICAL.sub(" ", field), PARENTHETICAL.findall(field)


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
    return SPACES.sub(" ", strip_diacritics(text))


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
CLAUSE = re.compile(
    # A claim is about the thing beside it, and these all put something else between.
    # "Dust the pan with flour before adding the gluten free batter" was one clause, so
    # a claim about the *batter* cleared the *flour*; likewise "Serve the soy sauce on
    # the side for the gluten free guests". Splitting is the eager direction on purpose.
    r"[,;/+&!]|[:.](?!\d)|\bwith\b|\bmit\b|\bavec\b|\bcu\b|"
    r"\bfor\b|\bbefore\b|\bafter\b|\bfrom\b|\bexcept\b|\bbesides?\b|\bwhile\b|"
    r"\bthen\b|\buntil\b|\binto\b|\bonto\b|\bin\b|\bon\b|\bover\b|\bunder\b|"
    r"\bfur\b|\bvor\b|\bnach\b|\bpour\b|\bavant\b|\bapres\b|\bpentru\b|"
    r"\bor\b|\bplus\b|\band\b|\bund\b|\boder\b|\bet\b|\bou\b|\bsi\b|\bsau\b",
    re.I,
)


def clauses(text: str) -> list[str]:
    """The parts of an ingredient line that describe different things."""
    return [part for part in (p.strip() for p in CLAUSE.split(text)) if part]


def readings(raw: str) -> list[str]:
    """Every way this text could be read once the invisibles are resolved.

    A hyphen and a zero-width character are the same ambiguity: "soy-sauce" and
    "soy<ZWSP>sauce" are two words joined, "bar-ley" and "bar<ZWSP>ley" are one word
    split. `strip_invisible` renders both as a space, which finds the first and loses the
    second — "bar<ZWSP>ley" became "bar ley" and matched nothing. Both readings, as the
    soft hyphen has always had.
    """
    out: list[str] = []
    # A soft hyphen is the hyphen's ambiguity in invisible ink, so it gets the hyphen's
    # treatment: closed up ("bar-ley" is "barley") *and* opened out ("soy-sauce" is two
    # words). It was only ever closed up, so "soy<SHY>sauce" became "soysauce" and every
    # multi-word rule stopped matching — the same shape as the "soy<ZWSP> sauce" defect,
    # in the one invisible that had been handled first and never revisited.
    for variant in (raw, SOFT_HYPHEN.sub(" ", raw)):
        text = strip_invisible(variant)
        for reading in (text, text.replace("-", "") if "-" in text else ""):
            if reading and reading not in out:
                out.append(reading)
        # Closed up, but only when a format character was actually folded into a space.
        # The test used to be `text != raw`, which is true of any fold — a diacritic or
        # an apostrophe — so "doesn’t say gluten free" also produced the space-free
        # reading "doesn'tsayglutenfree", where `n't\b` has no boundary to match and the
        # doubt vanished. It is also the same test in all three ports, which `!= raw`
        # was not: each one folds slightly differently.
        if any(is_ignorable(c) for c in variant):
            closed = SPACES.sub("", text)
            if closed and closed not in out:
                out.append(closed)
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
        sources = [a for a in asides if a.strip()]
        if note.strip():
            sources.append(note)
        # A claim can only vouch for a single thing. It used to drop the whole
        # principal, so a bracket anywhere in a sentence silenced everything in it:
        # "Serve over rice noodles (gluten free) with soy sauce." scanned clean. If the
        # principal describes more than one thing, a claim attached to one of them
        # cannot cover them all.
        single = len(clauses(strip_invisible(principal))) <= 1
        # Doubt is read across **every** qualifier, not one at a time. A claim in the
        # bracket and the doubt in the note sat in different sources, so the doubt never
        # reached the claim: "soy sauce (GF)" noted "check the label" scanned clean, and
        # so did 1890 of 1890 combinations of that shape. The same words in one
        # qualifier — "all-purpose flour (gluten free, verify)" — flagged correctly, so
        # it was the source boundary and never the wording (CLAUDE.md §1).
        doubted = any(DOUBT.search(strip_invisible(without_claims(s))) for s in sources)
        qualified = single and not doubted and any(qualifies(s) for s in sources)
        fields = [] if qualified else [principal]
        # The qualifiers are scanned on their own account, and *there* the brackets are
        # split out again, so a product inside one cannot clear the text around it.
        for source in sources:
            head, inner = parts(source)
            fields.append(head)
            fields.extend(inner)
        for field in fields:
            if not field.strip():
                continue
            for reading in readings(field):
                for clause in clauses(reading):
                    # `context` is the whole reading: doubt is read over the line, so a
                    # comma cannot separate a doubt word from the claim it doubts. Every
                    # production caller omitted it until now, which made the widening
                    # inert in the only path the surfaces use.
                    if clears(clause, reading):
                        continue
                    # A cleared product is evidence about itself, so it is removed and
                    # the rest of the clause is still scanned.
                    text = without_products(clause)
                    for rule in RULES:
                        if re.search(hyphenated(rule.term), text, re.I):
                            if rule.term not in seen:
                                seen.add(rule.term)
                                risks.append({"ingredient": name, "term": rule.term,
                                              "why": rule.why})
                            break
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
    """
    risks: list[dict] = []
    for index, step in enumerate(steps):
        text = str(step.get("text") or "")
        if not text.strip():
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
    """
    rows = [i for i in ingredients if str(i.get("name") or "").strip()]
    lines = [s for s in (steps or []) if str(s.get("text") or "").strip()]
    return {
        "rules": len(RULES),
        "checked": len(rows),
        "risks": scan_ingredients(rows),
        # What the method said, counted separately, because "nothing found" over eleven
        # ingredients is a different statement from "nothing found" over the dish.
        "steps_checked": len(lines),
        "method_risks": scan_steps(lines),
        # And what the shopping list will ask about, so "nothing found" cannot read as
        # the app's final word when the app's own list disagrees with it.
        "label_checks": label_checks(rows),
    }


def audit(recipes) -> list[dict]:
    """One row per recipe: verdict 'warning' (gf=true but risky), 'candidate'
    (not flagged gf and nothing risky), 'reference' (a card, not a meal), or 'ok'.

    A reference card is reported rather than skipped: the hidden-gluten card itself is
    one, and scanning it would flag every term it exists to list, but dropping it
    silently meant a recipe left the audit without saying so. A row that says "not
    audited, and why" is the difference between a decision and a disappearance.

    What marks one is `category == "Reference"`, not `noscale`. `noscale` was standing in
    for it, and the two are different statements: "Reference" means this is a card rather
    than a meal, and `noscale` means the arithmetic does not apply — a single omelette, a
    bake that cannot be doubled. Ticking "Doesn't scale" on a real dinner took it out of
    the celiac sweep and printed the all-clear tick beside it (CLAUDE.md §1).
    """
    out: list[dict] = []
    for recipe in recipes:
        current = next((v for v in recipe.versions if v.is_current), None)
        if current is None:
            continue
        if str(getattr(recipe, "category", "") or "").strip().lower() == "reference":
            out.append({"slug": recipe.slug, "title": recipe.title, "gf": recipe.gf,
                        "risks": [], "verdict": "reference"})
            continue
        # The method too. The sweep read ingredient rows only, so it printed the green
        # all-clear over a GF-flagged roux and offered to mark a flour-dredged braise
        # gluten-free — the page whose whole job is to catch that (CLAUDE.md §1).
        risks = scan_ingredients(current.ingredients)
        risks += [{"ingredient": f"step {m['step'] + 1}", "term": m["term"], "why": m["why"]}
                  for m in scan_steps(current.steps or [])]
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
