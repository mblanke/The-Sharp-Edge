import Foundation

/// The hidden-gluten audit, ported from `api/app/services/gf_audit.py` and pinned by
/// `shared/fixtures/gf_audit.scan_ingredients.json` (CLAUDE.md §14).
///
/// GF is load-bearing (§1). In local notebook mode nothing else checks a recipe for
/// a soy-sauce slip, so the rule regexes here are the contract, not a mirror.
///
/// The vocabulary — rules, the cleared and doubt patterns, the clause splitter, the
/// inflection class, the filler words and the shop tier — is written into this file by
/// `api/scripts/port_gf_to_clients.py`. The logic around it is ported by hand, and the
/// fixtures are what prove the port; a logic change needs a case that fails on the old
/// logic (shared/fixtures/README.md).
enum GlutenAudit {

    struct Rule: Equatable {
        let term: String   // regex, case-insensitive
        let why: String
    }

    struct Risk: Equatable {
        let ingredient: String
        let term: String
        let why: String
    }

    /// An ingredient matching a rule is risky unless a gluten-free claim stands beside it.
    /// The rules speak the four languages the app captures in (en/fr/de/ro), and they are
    /// ASCII because the text is folded first: JavaScript's word boundary is ASCII-only,
    /// so an accented term matches in Python and ICU and not in the browser.
    static let rules: [Rule] = [
        Rule(term: #"soy sauce|soya sauce|sauce (de |au )?so[jy]a|soja ?so(ss|s)e|soja ?sauce|sos(ul)? (de )?soia"#, why: "usually wheat-brewed — use GF tamari"),
        Rule(term: #"\bshoyu\b"#, why: "wheat-brewed soy sauce"),
        Rule(term: #"worcester"#, why: "often contains malt vinegar (US); Lea & Perrins Canada is GF"),
        Rule(term: #"\bmalt(ed|s|e|es|ee|ees)?\b|malt vinegar|malt extract|malz"#, why: "malt is barley"),
        Rule(term: #"\bbarley\b|gerste|graupen|\borge\b|\borz(ul)?\b|\barpacas"#, why: "gluten grain"),
        Rule(term: #"\brye\b|roggen|\bseigle\b|\bsecara\b"#, why: "gluten grain"),
        Rule(term: #"\bwheat\b|weizen|\bble\b|\bgrau(l|lui)?\b|\bfroment\b|\bgrunkern\b"#, why: "gluten grain"),
        Rule(term: #"\bflour(?!less)|mehl|\bfarine|\bfaina\b"#, why: "wheat unless explicitly GF"),
        Rule(term: #"\bpanko\b|breadcrumb|bread crumb|\bcrumb(s|ed)?\b|\bcrumble\b|paniermehl|semmelbrosel|brosel|\bpanade\b|\bpanier(t|te|ten|ter|tes|en|ung)\b|\bchapelure|\bpesmet|\bpanure\b|\bpane(e|es|ees)?\b"#, why: "wheat bread"),
        Rule(term: #"\bcouscous\b|\bcous cous\b|\bcuscus\b|\bsemolina\b|\bfarro\b|\bspelt\b|\borzo\b|griess|\bsemoule\b|(?<!sel )\bgris(ul)?\b|dinkel|\bepeautre\b|\bboulgour\b|\bbulgar\b"#, why: "wheat product"),
        Rule(term: #"hoisin|teriyaki|\bponzu\b|\bmaggi\b|hp sauce|brown sauce|gochujang|shaoxing|kecap manis|char siu|black bean sauce|doenjang|\bmirin\b|\bsukiyaki\b|tonkatsu|okonomiyaki|yakisoba|\bponzu\b|sambal kecap|oyster.?flavou?red|\bunagi sauce\b|\bbulldog sauce\b"#, why: "commonly thickened with wheat"),
        Rule(term: #"\bmarmite\b|yeast extract|\bvegemite\b|\bbovril\b|brewer.?s? yeast"#, why: "brewer's yeast is a barley by-product"),
        Rule(term: #"cream of \w+ soup|condensed soup|soup mix|\bbisquick\b|(pancake|cake|brownie|muffin|waffle|batter|baking|cornbread|falafel|tempura|scone|biscuit|bread|pastry|stuffing|gravy|batter) mix"#, why: "a boxed or condensed mix is wheat-thickened unless it says otherwise"),
        Rule(term: #"corn ?flakes?|bran flakes?|\bkrispies\b|\bovaltine\b|\bhorlicks\b|\bweetabix\b|\bmuesli\b|\bgranola\b"#, why: "breakfast cereals are sweetened with barley malt"),
        Rule(term: #"\bgravy\b|\bbisto\b|\bbechamel|\bveloute\b|\bespagnole\b|\bmornay\b|sauce blanche|white sauce"#, why: "gravy is thickened with flour unless it says otherwise"),
        Rule(term: #"oyster sauce|austernso(ss|s)e|sauce (d.|aux? )huitres?"#, why: "often contains wheat"),
        Rule(term: #"\bmiso\b"#, why: "some miso is barley-based"),
        Rule(term: #"\bbeers?\b|\blagers?\b|\bstouts?\b|\bales?\b|\bporters?\b|\bpilsner|\bipa\b|\bshandy\b|hefeweizen|witbier|bier\b|\bbier|\bbiere\b|\bbere(a)?\b|malzbier"#, why: "barley malt"),
        Rule(term: #"\bseitan\b"#, why: "is wheat gluten"),
        Rule(term: #"bouillon|broth base|stock (cube|powder|pot)s?|\boxo\b|bruhwurfel|\bbruhe\b|cubes? de bouillon|cub(ul|uri|urile)? de supa|concentrat de supa"#, why: "cheap bases can hide wheat"),
        Rule(term: #"\bpaprika blends?\b|spice mix|seasoning mix|gewurzmischung|melange d.epices"#, why: "anti-caking agents can be wheat"),
        Rule(term: #"wasabi (oil|paste|powder)"#, why: "often contains wheat — check the label"),
        Rule(term: #"\bbreads?\b|breadstick|\bbrioches?\b|\bbaguettes?\b|\bcrouton|\bcrumpet|\bbagel|\bsourdough\b|\bciabatta\b|\bfocaccia\b|\bpumpernickel\b|bread\b|\bchallah\b|\bbrioche\b|\bbuns?\b|\brolls\b|\bmuffins?\b|\bscones?\b|\b(kaiser|hoagie|sub|dinner|crusty|bread|sandwich|brioche|hot dog|burger|hamburger|onion|potato|sesame|milk|bread) rolls?\b|brot(?!h)|\bsemmel|knodel|klosse|\bkloss\b|\bzwieback\b|\bpains?\b|\bpaine|\btoasts?\b|panettone|\bstollen\b|\bbrez(el|eln|en|n)\b|\bbretzel|laugen|\bcozonac|\bfranzel|\bchifl|\bcovrig|\blipi(e|a|i|ile)\b|\btartine"#, why: "wheat bread unless explicitly GF"),
        Rule(term: #"\bpasta\b(?!\s*sauce)|\bpastina\b|\bspaghetti\b(?!\s*sauce)|linguin|fettuccin|fettucin|\bpenne\b|macaroni|lasagn|ravioli|tortellin|tortelloni|\bshells\b|\bbow ?ties?\b|\belbows\b|\bnoodle|\budon\b|\bramen\b|\bsoba\b|nudel|\bspa(e)?tzle\b|paste fainoase|rigatoni|fusilli|farfall|tagliatelle|pappardelle|vermicell|\bgnocch|\bziti\b|bucatini|orecchiette|rotini|conchiglie|cavatappi|capellini|angel hair|cannelloni|manicotti|gemelli|campanelle|paccheri|casarecce|\btrofie\b|ditalini|agnolotti|cappelletti|\bfideo\b|\bstelline\b|\bmafalde\b|\bbaked ziti\b|\bteigwaren\b|\bnouille|\bpates\b|\bschnitzel\b|\blo mein\b|\bchow mein\b|maultasche|\bcoquillette|\btaitei|\bgalust|\bgalusc|\bcoltunas|\bpastele\b|\bspaghete|\bmacaroane|\bfidea"#, why: "wheat pasta unless explicitly GF"),
        Rule(term: #"\bpastr(y|ies)\b|\bphyllo\b|\bfilo\b|pie crust|\bdoughs?\b|\bcroissant|(?<!s)teig|\bbatters?\b|\bstuffing\b|\bbiscuit|\bstrudel|\bshortcrust|puff pastry|\bpate (feuilletee|brisee|sablee|a pizza|a tarte|a choux|a pain|a crepes?|levee|filo|phyllo)|\bfeuillet|\baluat|foi de placinta|\bplacint"#, why: "wheat pastry unless explicitly GF"),
        Rule(term: #"\broux\b"#, why: "a roux is flour and fat"),
        Rule(term: #"\bbreaded\b|\bbreading\b|\bbatter.?(ed|fried)\b|fish sticks?|fish fingers?|\bschnitzel\b|\btempura\b|\bkatsu\b|\bmilanese\b"#, why: "a crumb or batter coating is wheat unless explicitly GF"),
        Rule(term: #"\bcracker|\bpretzel|\bmatzo|\bmatzah\b|\brusks?\b|\bcookies?\b|\bbrownies?\b|ladyfinger|\bwafers?\b|\bshortbread\b|\bbiscotti\b|sponge cake|pound cake|angel food cake|sponge fingers?|\bsavoiardi\b|\bgenoise\b|\bmadeleine|\bbiscuits?\b|\bfruitcake\b|\bshortcake\b|\bcupcakes?\b|\bdoughnut|\bdonut|\bcake mix\b|(?<!pan)(?<!hot)cakes?\b|\bpies?\b|\bpizza|\btarte?s?\b|\bquiches?\b|\bgateaux?\b|\bgalettes?\b|kuchen\b|\btorten?\b|\bkeks|\bplatzchen\b|\bbiscott|\bgaufres?\b|\bwaffel|\bgogos|\bpapanas|\bpiscot|\bnapolitane\b|\bchurro|\bbeignet|\bkrapfen\b|\bbuchtel|yorkshire pudding"#, why: "wheat"),
        Rule(term: #"pie crust|pie shell|pizza crust|pizza base|pizza dough|tart shell|pastry case|graham crust|\bcrepes?\b|\bcrepe\b|\bwaffles?\b|\bpierogi|\bblini\b|\bblintz|\bpancakes?\b|\bhotcakes?\b|\bflapjacks?\b|\bclatit"#, why: "wheat pastry or batter unless explicitly GF"),
        Rule(term: #"\bpitas?\b|\bnaans?\b|chapati|\bflour tortilla|\btortillas?\b|\bwraps?\b|\bwrapper|\bdumpling|\bwonton|\bgyoza\b|\broti\b|\bparatha|\bpuri\b|\blavash\b|\binjera\b"#, why: "wheat flatbread or wrapper unless explicitly GF"),
        Rule(term: #"\bbulgur\b|\bfreekeh\b|\beinkorn\b|\bemmer\b|\bkamut\b|triticale|\bdurum\b|\bgraham\b|vollkorn|\bmaida\b|\batta\b|\bfarina\b|\btabbouleh\b|\btabouli\b|\bgluten\b|wheat ?germ|wheat bran|\bbran\b"#, why: "wheat grain"),
    ]

    /// Clearing has two tiers, because one of them can be negated and the other cannot.
    /// A product named in the pot — tamari, rice flour, buckwheat — clears outright;
    /// nobody writes "not tamari" as a warning. A gluten-free *claim* can be reversed,
    /// so the claim is removed from the clause and what is left is checked for doubt.
    static let clearedProductPattern = #"\btamari\b|rice flour|almond flour|corn flour|cornflour|chickpea flour|potato flour|oat flour|buckwheat flour|sorghum flour|teff flour|millet flour|tapioca flour|cassava flour|coconut flour|quinoa flour|amaranth flour|\barrowroot|gram flour|besan\b|masa harina|\bcornmeal|\bpolenta\b|\bcornstarch|corn starch|potato starch|tapioca starch|\bxanthan\b|\bpsyllium\b|reismehl|mandelmehl|maismehl|kichererbsenmehl|kartoffelmehl|buchweizenmehl|buchweizengrutze|buchweizenflocken|hirsemehl|teffmehl|sorghummehl|quinoamehl|kokosmehl|tapiokamehl|maniokmehl|kastanienmehl|leinsamenmehl|sojamehl|erbsenmehl|linsenmehl|amaranthmehl|hafermehl|maisstarke|kartoffelstarke|farine de riz|farine d.amande|farine de mais|farine de pois chiche|farine de sarrasin|farine de chataigne|farine de coco|farine de lentilles?|farine de quinoa|farine de millet|farine de sorgho|farine de teff|farine de manioc|farine de tapioca|fecule de mais|fecule de pomme de terre|fecule de tapioca|\bmaizena\b|faina de orez|faina de porumb|faina de hrisca|faina de migdale|faina de naut|faina de cocos|\bmalai(ul)?\b|amidon de porumb|buckwheat|buchweizen|sarrasin|ble noir|hrisca|rice noodle|rice paper|rice pasta|glass noodle|bean thread|shirataki|rice vermicelli|mung bean vermicelli|quinoa pasta|brown rice pasta|potato gnocchi|cauliflower gnocchi|100.? buckwheat|buckwheat soba|rice cracker|rice cake|corn cake|lettuce cup|rice wrapper|summer roll|rice paper roll|reisnudel|glasnudel|reispapier|maistortilla|reiswaffel|reiscracker|vermicelles? de riz|nouilles de riz|galettes? de riz|feuilles? de riz|galettes? de sarrasin|galettes? de ble noir|pates de riz|taitei de orez|foi de orez|hartie de orez|ginger ale|ginger beer|root beer|birch beer|sarsaparilla|corn pasta|chickpea pasta|lentil pasta|corn tortilla|lettuce wrap|seed cracker|zucchini noodle|courgette noodle|veggie noodle|\bzoodle|spiralized|palmini"#
    static let clearedClaimPattern = #"certified gf|gluten[- ]?free|gluten[- ]?frei|sans gluten|fara gluten|\bgf\b|c(o)?eliac[- ]safe"#
    static let doubtPattern = #"\?|\bis it\b|\bcheck|\bverify|\bconfirm\b|\bprobably\b|\bmight\b|\bshould\b|\bthink\b|\bassume\b|\bsupposedly\b|\bapparently\b|\bhopefully\b|\bnot\b|\bno\b|\bnon\b|n't\b|\bwithout\b|\bunavailable\b|\bunless\b|\bneed(s|ed)?\b|\bfind\b|\bsubstitut|\bsub\b|\balternative\b|\boption\b|\binstead\b|\btbd\b|\bwhether\b|\bunsure\b|\bif\b|\bmaybe\b|\bout of\b|\bran out\b|\busually\b|\bnormally\b|\bgenerally\b|\btypically\b|\bmostly\b|\blikely\b|\bpossibly\b|\bpresumably\b|\breportedly\b|\ballegedly\b|\bseems?\b|\bseemingly\b|\bperhaps\b|\bguess\b|\bhope\b|\bbelieve\b|\bdoubt|\bunclear\b|\bunknown\b|\buncertain\b|\bkind of\b|\bsort of\b|\bkinda\b|\bsorta\b|\bish\b|\bnicht\b|\bkein|\bohne\b|\bwahrscheinlich\b|\bvermutlich\b|\bvielleicht\b|\bhoffentlich\b|\beventuell\b|\bevtl\b|\bmoglicherweise\b|\bangeblich\b|\bwohl\b|\bnormalerweise\b|\bmeistens\b|\bsollten?\b|\bglaube\b|\bdenke\b|\bprufen\b|\bkontrollieren\b|\bnachsehen\b|\bunsicher\b|\bfraglich\b|\bunklar\b|\bfalls\b|\bwenn\b|\bsofern\b|\bpas\b|\baucun|\bprobablement\b|\bpeut.?etre\b|\bpossiblement\b|\bsans doute\b|\beventuellement\b|\bnormalement\b|\bgeneralement\b|\bapparemment\b|\bsupposement\b|\bdevraient?\b|\bpense\b|\bcrois\b|\bverifier\b|\bverifiez\b|\bconfirmer\b|\bincertain|\bsi\b|\bnu\b|\bfara\b|\bprobabil\b|\bposibil\b|\bpoate\b|\bcred(em)?\b|\bpresupun|\bsper(am)?\b|\bde obicei\b|\bar trebui\b|\btrebuie\b|\bverifica\b|\bverificati\b|\bde verificat\b|\bde confirmat\b|\bnesigur|\baparent\b|\bse pare\b|\bdaca\b"#
    /// What may follow a cleared product and still be that product: a plural, a German
    /// or Romanian ending. It used to be `\w*`, so that Buchweizenmehl went whole — and
    /// so did Buchweizen**brot**, whose tail is the wheat. An inflection list fails safe.
    static let inflectionPattern = #"(?:e?s|x|e?n|er|e|ul|a|le|i|ii|ile|uri|urile)?\b"#

    /// Internal, not private: `ShoppingMerge.checkGluten` runs the same rules rather
    /// than keeping a second copy of them — one vocabulary, defined once (§14).
    static let compiledRules: [(Rule, NSRegularExpression)] = rules.compactMap { rule in
        (try? NSRegularExpression(pattern: hyphenated(rule.term), options: .caseInsensitive))
            .map { (rule, $0) }
    }
    private static let clearedClaim = try? NSRegularExpression(pattern: clearedClaimPattern,
                                                               options: .caseInsensitive)
    private static let doubt = try? NSRegularExpression(pattern: doubtPattern,
                                                        options: .caseInsensitive)

    /// A literal space in a rule also matches a hyphen: "soy sauce" finds "soy-sauce".
    static func hyphenated(_ term: String) -> String {
        term.replacingOccurrences(of: " ", with: "[ -]")
    }

    /// A cleared product plus an inflection — longest alternative first, because
    /// alternation is leftmost-first and `buckwheat` before `buckwheat soba` left
    /// "soba" behind. A literal space matches a hyphen, as in a rule.
    private static let clearedProductWord: NSRegularExpression? = {
        let alternatives = clearedProductPattern
            .components(separatedBy: "|")
            .sorted { $0.count > $1.count }
            .map(hyphenated)
            .joined(separator: "|")
        return try? NSRegularExpression(pattern: "(?:\(alternatives))" + inflectionPattern,
                                        options: .caseInsensitive)
    }()

    /// `text` with every gluten-free claim taken out of it — used to ask whether a
    /// qualifier *doubts* anything, without the claim's own words counting as their own
    /// answer ("fara gluten" contains `fara`, which is doubt).
    static func withoutClaims(_ text: String) -> String {
        guard let clearedClaim else { return text }
        return clearedClaim.stringByReplacingMatches(
            in: text, range: NSRange(location: 0, length: (text as NSString).length),
            withTemplate: " ")
    }

    /// `text` with every cleared product taken out of it. A cleared product used to
    /// clear the whole clause it sat in, so it vouched for everything beside it. A
    /// product is evidence about itself, and whatever is left is still scanned (§1).
    static func withoutProducts(_ text: String) -> String {
        guard let clearedProductWord else { return text }
        return clearedProductWord.stringByReplacingMatches(
            in: text, range: NSRange(location: 0, length: (text as NSString).length),
            withTemplate: " ")
    }

    /// Words a gluten-free claim may be surrounded by and still be about the name
    /// beside it. **This enumeration fails safe**: a word missing from it costs a
    /// warning a cook dismisses, where a food missing from the old test cost the
    /// warning entirely. The same test decides whether a claim inside a name clears the
    /// term beside it (see `matches`).
    static let filler: Set<String> = [
        "100",
        "a",
        "aceasta",
        "aceea",
        "aceeasi",
        "acela",
        "acelasi",
        "acest",
        "all",
        "also",
        "an",
        "and",
        "are",
        "art",
        "asta",
        "au",
        "auch",
        "aussi",
        "aux",
        "be",
        "been",
        "bien",
        "both",
        "bottle",
        "bought",
        "bouteille",
        "box",
        "brand",
        "bun",
        "buna",
        "buy",
        "c",
        "ce",
        "cea",
        "cei",
        "cel",
        "cele",
        "celle",
        "celles",
        "celui",
        "certified",
        "cet",
        "cette",
        "ceux",
        "cl",
        "completely",
        "conform",
        "cup",
        "cups",
        "da",
        "darauf",
        "das",
        "de",
        "definitely",
        "dem",
        "den",
        "der",
        "des",
        "die",
        "diese",
        "dieselbe",
        "dieselben",
        "dieser",
        "dieses",
        "dl",
        "doar",
        "drauf",
        "du",
        "e",
        "ecrit",
        "ein",
        "eine",
        "einem",
        "einen",
        "einer",
        "eines",
        "el",
        "entirely",
        "es",
        "est",
        "este",
        "eticheta",
        "etikett",
        "etiquette",
        "fel",
        "fine",
        "flasche",
        "for",
        "fully",
        "g",
        "ganz",
        "genre",
        "get",
        "glas",
        "gleich",
        "good",
        "got",
        "guaranteed",
        "gut",
        "had",
        "has",
        "have",
        "i",
        "in",
        "indique",
        "is",
        "ist",
        "it",
        "item",
        "its",
        "ja",
        "jar",
        "just",
        "kg",
        "kind",
        "l",
        "la",
        "label",
        "labeled",
        "labelled",
        "laut",
        "lb",
        "lbs",
        "le",
        "les",
        "made",
        "make",
        "marca",
        "marke",
        "marked",
        "marque",
        "meme",
        "memes",
        "mentionne",
        "mg",
        "mine",
        "ml",
        "niste",
        "numai",
        "nur",
        "o",
        "of",
        "ok",
        "okay",
        "on",
        "one",
        "ones",
        "only",
        "option",
        "or",
        "oui",
        "ours",
        "oz",
        "pachet",
        "pack",
        "packet",
        "packung",
        "paquet",
        "pc",
        "pcs",
        "pct",
        "percent",
        "pkg",
        "printed",
        "product",
        "read",
        "reads",
        "really",
        "s",
        "said",
        "same",
        "say",
        "says",
        "schon",
        "scrie",
        "selbe",
        "selben",
        "selon",
        "seulement",
        "sind",
        "sont",
        "sort",
        "sorte",
        "stamped",
        "steht",
        "sticla",
        "still",
        "stuff",
        "sunt",
        "tb",
        "tbs",
        "tbsp",
        "that",
        "the",
        "them",
        "these",
        "they",
        "thing",
        "this",
        "those",
        "tip",
        "tl",
        "totally",
        "tout",
        "ts",
        "tsp",
        "type",
        "un",
        "une",
        "use",
        "used",
        "using",
        "variety",
        "verified",
        "version",
        "was",
        "we",
        "welche",
        "welcher",
        "welches",
        "were",
        "yes",
        "you",
        "yours",
    ]

    /// Whether this text says nothing but grammar — no subject of its own. A bare
    /// number is grammar too: "gluten-free 1:1 flour" is one thing.
    static func onlyFiller(_ text: String) -> Bool {
        text.lowercased()
            .components(separatedBy: CharacterSet(charactersIn:
                "0123456789abcdefghijklmnopqrstuvwxyz").inverted)
            .filter { !$0.isEmpty }
            .allSatisfy { filler.contains($0) || $0.allSatisfy(\.isNumber) }
    }

    /// Whether this aside asserts that the *name* beside it is gluten-free.
    ///
    /// Only the claim tier travels across the gap between a name and something
    /// qualifying it. A claim is an assertion about an ingredient; a product word is a
    /// second noun, and in an aside it has three readings the row gives no way to tell
    /// apart: "soy sauce / tamari" is a replacement, "all-purpose flour / rice flour for
    /// dusting" is a second ingredient, "soy sauce / out of tamari" is a thing you have
    /// run out of. One of those three is a hospital (CLAUDE.md §1), so an aside's
    /// products clear the aside's own clauses and nothing else. And a claim needs a
    /// subject: it travels only when what is left of the aside is filler.
    static func qualifies(_ text: String) -> Bool {
        guard let clearedClaim else { return false }
        for reading in readings(text) {
            for clause in clauses(reading) {
                for (form, line) in [(clause, reading),
                                     (clause.replacingOccurrences(of: "-", with: " "),
                                      reading.replacingOccurrences(of: "-", with: " "))] {
                    guard let m = clearedClaim.firstMatch(
                        in: form, range: NSRange(form.startIndex..., in: form)) else { continue }
                    let ns = form as NSString
                    let found = ns.substring(with: m.range)
                    // Both tests read the whole aside, not the clause the claim sits
                    // in: a separator was enough to give the claim a clause of its own
                    // with no subject in it.
                    let rest = withoutFirst(found, in: line)
                    if let doubt, matches(doubt, rest) { continue }
                    if !onlyFiller(rest) { continue }
                    return true
                }
            }
        }
        return false
    }

    /// What a line says, and what it says in brackets.
    ///
    /// A parenthetical is a qualifier, not a second ingredient — "soy sauce (certified
    /// GF)" is one thing described twice. An aside is a note punctuated differently, so
    /// it is treated as one: its claim qualifies the name, its products do not.
    ///
    /// Every bracket is a bracket. Only ASCII parentheses were, so "soy sauce
    /// [gluten-free tamari]", the full-width （） a CJK keyboard writes, «», and a
    /// bracket nobody closed all left the aside *inside* the name, where its claim
    /// vouched for the soy sauce beside it. An unclosed bracket runs to the end of the
    /// line, which is what the cook meant.
    static let parentheticalPattern = #"\(([^)]*)\)"#
    private static let parenthetical = try? NSRegularExpression(pattern: parentheticalPattern)
    private static let brackets: [Unicode.Scalar: Unicode.Scalar] = [
        "[": "(", "]": ")", "{": "(", "}": ")", "\u{ff08}": "(", "\u{ff09}": ")",
        "\u{ff3b}": "(", "\u{ff3d}": ")", "\u{ff5b}": "(", "\u{ff5d}": ")",
        "\u{00ab}": "(", "\u{00bb}": ")", "\u{300c}": "(", "\u{300d}": ")",
        "\u{300e}": "(", "\u{300f}": ")", "\u{3010}": "(", "\u{3011}": ")",
        "\u{3008}": "(", "\u{3009}": ")", "\u{300a}": "(", "\u{300b}": ")",
        "\u{27e8}": "(", "\u{27e9}": ")", "\u{2039}": "(", "\u{203a}": ")",
    ]

    /// The text outside the brackets, and each bracketed aside.
    static func parts(_ field: String) -> (String, [String]) {
        let normalised = String(String.UnicodeScalarView(field.unicodeScalars.map {
            brackets[$0] ?? $0
        }))
        guard let parenthetical else { return (normalised, []) }
        let ns = normalised as NSString
        let full = NSRange(location: 0, length: ns.length)
        var asides = parenthetical.matches(in: normalised, range: full).map {
            ns.substring(with: $0.range(at: 1))
        }
        var head = parenthetical.stringByReplacingMatches(in: normalised, range: full,
                                                          withTemplate: " ")
        if let opened = head.range(of: "(") {
            asides.append(String(head[opened.upperBound...]))
            head = String(head[..<opened.lowerBound])
        }
        return (head.replacingOccurrences(of: ")", with: " "), asides)
    }

    /// `text` with the FIRST occurrence of `term` blanked out.
    ///
    /// `replacingOccurrences` replaces every occurrence, where Python's `str.replace(…, 1)`
    /// and JavaScript's string-pattern `.replace` both replace one.
    static func withoutFirst(_ term: String, in text: String) -> String {
        guard let found = text.range(of: term) else { return text }
        return text.replacingCharacters(in: found, with: " ")
    }

    private static func matches(_ re: NSRegularExpression, _ text: String) -> Bool {
        re.firstMatch(in: text, range: NSRange(text.startIndex..., in: text)) != nil
    }

    /// Invisible characters that a word boundary must not see. Text pasted from a web
    /// page or an OCR'd label carries zero-width spaces and soft hyphens, and they land
    /// between the letters of a gluten word. ICU suppresses the boundary entirely when
    /// one is adjacent, so "pearl barley<ZWSP>" read as safe here and risky on the
    /// server. Stripping them first means all three ports see the same letters.
    static let softHyphen: Unicode.Scalar = "\u{00ad}"
    static let apostrophes: Set<Unicode.Scalar> = [
        "\u{2018}", "\u{2019}", "\u{02bb}", "\u{02bc}", "\u{2032}", "\u{ff07}",
    ]

    /// Whether this scalar is invisible ink rather than part of a word:
    /// `Default_Ignorable_Code_Point`, which Swift has and Python transcribes, and
    /// `gf_audit.is_separator` checks that transcription against this answer.
    static func isIgnorable(_ scalar: Unicode.Scalar) -> Bool {
        scalar.properties.isDefaultIgnorableCodePoint
    }

    /// Whether this scalar breaks a word: invisible, control or space. The control range
    /// is separate because the engines disagree there: Python's `\s` matches the C0
    /// separators U+001C–U+001F and neither client's whitespace test does.
    static func isSeparator(_ scalar: Unicode.Scalar) -> Bool {
        isIgnorable(scalar) || scalar.properties.isWhitespace
            || scalar.value <= 0x1F || (0x7F...0x9F).contains(scalar.value)
    }

    /// Letters that survive NFKD and are not what an ASCII rule can see: œ, æ, ø, ð, þ,
    /// đ, ł and ı have no decomposition, so "cœliaque" never became "coeliaque" and three
    /// engines disagreed about the boundary beside them. Python's `re.IGNORECASE` alone
    /// knows that ı is i. Spelled out, in the one place all three fold.
    private static let latinFold: [Unicode.Scalar: String] = [
        "\u{0153}": "oe", "\u{0152}": "OE", "\u{00e6}": "ae", "\u{00c6}": "AE", "\u{00f8}": "o",
        "\u{00d8}": "O", "\u{0111}": "d", "\u{0110}": "D", "\u{0142}": "l", "\u{0141}": "L",
        "\u{00f0}": "d", "\u{00d0}": "D", "\u{00fe}": "th", "\u{00de}": "TH", "\u{0127}": "h",
        "\u{0126}": "H", "\u{014b}": "n", "\u{014a}": "N", "\u{0167}": "t", "\u{0166}": "T",
        "\u{0131}": "i", "\u{0138}": "k", "\u{017f}": "s",
    ]
    /// Every dash a keyboard, Word, Notes or a PDF writes, read as the ASCII hyphen —
    /// which is read both ways. Only the ASCII one was.
    private static let dashes: Set<Unicode.Scalar> = [
        "\u{2010}", "\u{2011}", "\u{2012}", "\u{2013}", "\u{2014}", "\u{2015}",
        "\u{2027}", "\u{2043}", "\u{2212}", "\u{2e3a}", "\u{2e3b}",
    ]
    private static let dashRun = try? NSRegularExpression(pattern: "-{2,}")

    /// A letter or a digit from a script no rule is written in. What is left after
    /// folding is either ASCII or a symbol every engine agrees is not a word character
    /// — except a letter from another script, which ICU and Python count as part of a
    /// word and JavaScript does not; that flipped "味噌miso" between the browser and the
    /// server. So a foreign letter becomes a question mark: it breaks the word on every
    /// port alike, and it is doubt, so a claim it touches never travels.
    static func isOpaque(_ scalar: Unicode.Scalar) -> Bool {
        guard scalar.value > 0x7F else { return false }
        switch scalar.properties.generalCategory {
        case .uppercaseLetter, .lowercaseLetter, .titlecaseLetter, .modifierLetter,
             .otherLetter, .decimalNumber, .letterNumber, .otherNumber:
            return true
        default:
            return false
        }
    }

    /// Runs of whitespace collapse to one, and that is not cosmetic: turning an
    /// invisible into a space is right, but when it sits *beside* a space it leaves two,
    /// and every multi-word rule stops matching — "soy<ZWSP> sauce" became "soy  sauce".
    static func stripInvisible(_ text: String) -> String {
        // `IngredientParse.stripDiacritics` is the notebook's folder and is already
        // fixture-pinned: cedilla map, ß -> ss, NFKD, every mark. A typographic
        // apostrophe folds to an ASCII one: `n't` in the doubt pattern is ASCII, and
        // every keyboard, OCR pass and paste from a web page writes U+2019.
        let folded = String(String.UnicodeScalarView(text.unicodeScalars.map {
            apostrophes.contains($0) ? "'" : $0
        }))
        // Separators become spaces *before* the diacritic fold, not after: a scalar
        // that is already a space is one NFKD never sees.
        var spaced = String.UnicodeScalarView()
        for scalar in folded.unicodeScalars where scalar != softHyphen {
            spaced.append(isSeparator(scalar) ? " " : scalar)
        }
        var latin = ""
        for scalar in IngredientParse.stripDiacritics(String(spaced)).unicodeScalars {
            if let mapped = latinFold[scalar] {
                latin += mapped
            } else if dashes.contains(scalar) {
                latin += "-"
            } else if isOpaque(scalar) {
                latin += "?"
            } else {
                latin.unicodeScalars.append(scalar)
            }
        }
        if let dashRun {
            latin = dashRun.stringByReplacingMatches(
                in: latin, range: NSRange(location: 0, length: (latin as NSString).length),
                withTemplate: "-")
        }
        var out = String.UnicodeScalarView()
        var lastWasSpace = false
        for scalar in latin.unicodeScalars {
            if scalar.properties.isWhitespace {
                if !lastWasSpace { out.append(" ") }
                lastWasSpace = true
            } else {
                out.append(scalar)
                lastWasSpace = false
            }
        }
        return String(out)
    }

    /// Whether there is nothing here to scan — by the same fold the scan uses. Each port
    /// trimmed with its own idea of whitespace, so a row that was only a newline counted
    /// as an ingredient here and not on the server.
    static func blank(_ text: String) -> Bool {
        stripInvisible(text).trimmingCharacters(in: .whitespaces).isEmpty
    }

    /// Where one ingredient line stops describing one thing and starts describing another.
    ///
    /// `cleared` used to be tested against the whole name-plus-note, so a cleared phrase
    /// *anywhere* in the row cleared every risk in it: "all-purpose flour, plus corn flour
    /// for dusting" scanned clean. No exotic input — a comma. Splitting is deliberately
    /// eager (CLAUDE.md §1). Bullets, pipes and the Japanese and low commas are the
    /// punctuation a pasted list is made of; line breaks are handled in `readings`.
    ///
    /// Not a separator: parentheses — those are lifted out by `parts`.
    static let clausePattern = #"[,;/+&!|]|[:.](?!\d)|[·•‣◦▪■●►▸▹、‚]|\bwith\b|\bmit\b|\bavec\b|\bcu\b|\bfor\b|\bbefore\b|\bafter\b|\bfrom\b|\bexcept\b|\bbesides?\b|\bwhile\b|\bthen\b|\buntil\b|\binto\b|\bonto\b|\bin\b|\bon\b|\bover\b|\bunder\b|\bfur\b|\bvor\b|\bnach\b|\bpour\b|\bavant\b|\bapres\b|\bpentru\b|\bor\b|\bplus\b|\band\b|\bund\b|\boder\b|\bet\b|\bou\b|\bsi\b|\bsau\b"#
    private static let clauseRe = try? NSRegularExpression(pattern: clausePattern,
                                                           options: .caseInsensitive)

    /// The parts of an ingredient line that describe different things.
    static func clauses(_ text: String) -> [String] {
        guard let clauseRe else { return [text] }
        let ns = text as NSString
        var pieces: [String] = []
        var start = 0
        clauseRe.enumerateMatches(in: text, range: NSRange(location: 0, length: ns.length)) { m, _, _ in
            guard let m else { return }
            pieces.append(ns.substring(with: NSRange(location: start, length: m.range.location - start)))
            start = m.range.location + m.range.length
        }
        pieces.append(ns.substring(from: start))
        return pieces.map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }
    }

    /// A line break, a tab, a dash with air on both sides, an arrow: the ways a pasted
    /// list separates its items, and none of them was a clause boundary. But a line
    /// break inside a term is real too, so the break is read both ways, exactly as the
    /// hyphen is: joined, and broken.
    private static let hardBreak = try? NSRegularExpression(
        pattern: "[\n\r\u{0b}\u{0c}\t\u{85}\u{2028}\u{2029}]+")
    private static let spacedDash = try? NSRegularExpression(
        pattern: "(\\s)[-\u{2010}\u{2011}\u{2012}\u{2013}\u{2014}\u{2015}\u{2212}]+(?=\\s)")
    private static let arrow = try? NSRegularExpression(
        pattern: "\\s*(?:[-=]+>|[\u{2192}\u{21d2}\u{2794}\u{279c}\u{27f6}])\\s*")

    private static func replacing(_ re: NSRegularExpression?, in text: String,
                                  with template: String) -> String {
        guard let re else { return text }
        return re.stringByReplacingMatches(
            in: text, range: NSRange(location: 0, length: (text as NSString).length),
            withTemplate: template)
    }

    private static func joined(_ text: String) -> String {
        replacing(arrow, in: replacing(spacedDash, in: replacing(hardBreak, in: text, with: " "),
                                       with: "$1 "),
                  with: " ")
    }

    private static func broken(_ text: String) -> String {
        replacing(arrow, in: replacing(spacedDash, in: replacing(hardBreak, in: text, with: " ; "),
                                       with: "$1; "),
                  with: " ; ")
    }

    private static func hasBreak(_ text: String) -> Bool {
        [hardBreak, spacedDash, arrow].contains { re in
            guard let re else { return false }
            return matches(re, text)
        }
    }

    /// Every way this text could be read once the invisibles are resolved.
    ///
    /// A hyphen and a zero-width character are the same ambiguity: "soy-sauce" and
    /// "soy<ZWSP>sauce" are two words joined; "bar-ley" and "bar<ZWSP>ley" are one word
    /// split. Both readings, as the soft hyphen has always had.
    ///
    /// The closed reading closes the invisible **in place** and nothing else. It used to
    /// strip every space in the field, which rescued a name that was exactly one rule
    /// word and lost every other: "pearl bar<ZWSP>ley" read as "pearl bar ley" and as
    /// "pearlbarley", and neither is barley.
    static func readings(_ raw: String) -> [String] {
        var out: [String] = []
        var variants = [raw]
        // A soft hyphen is the hyphen's ambiguity in invisible ink, so it gets the
        // hyphen's treatment: closed up ("bar-ley" is "barley") *and* opened out.
        if raw.unicodeScalars.contains(softHyphen) {
            variants.append(String(String.UnicodeScalarView(raw.unicodeScalars.map {
                $0 == softHyphen ? " " : $0
            })))
        }
        // Closed up, but only when a format character was actually there.
        if raw.unicodeScalars.contains(where: isIgnorable) {
            variants.append(String(String.UnicodeScalarView(raw.unicodeScalars.filter {
                !isIgnorable($0)
            })))
        }
        for variant in variants {
            var forms = [joined(variant)]
            if hasBreak(variant) { forms.append(broken(variant)) }
            for form in forms {
                let text = stripInvisible(form)
                for reading in [text, text.contains("-")
                                        ? text.replacingOccurrences(of: "-", with: "") : ""]
                where !reading.isEmpty && !out.contains(reading) {
                    out.append(reading)
                }
            }
        }
        return out
    }

    private static func spans(of re: NSRegularExpression, in text: String) -> [(Int, Int)] {
        re.matches(in: text, range: NSRange(location: 0, length: (text as NSString).length))
            .map { ($0.range.location, $0.range.location + $0.range.length) }
    }

    /// The rules this clause trips, once its cleared products are gone and a claim has
    /// cleared whatever it stands beside.
    ///
    /// A claim used to clear the whole clause it sat in. That is right for "gluten-free
    /// soy sauce" and wrong for "Add soy sauce to the gluten-free marinade", where the
    /// claim is about the marinade — and the splitter's joiner list was the only thing
    /// between the two. Now a claim clears a term only when what stands between them is
    /// filler ("the", "500 g", "marked") or another rule term; a joiner the splitter does
    /// not know is a word that is *not filler*, and the claim stops at it.
    ///
    /// Every rule a distinct word trips is reported: "seitan soy sauce" is two swaps. One
    /// word is one risk, so "bread crumbs" and "Weizenmehl" are reported once. A term the
    /// claim itself contains — "gluten" inside "gluten-free" — is not a risk.
    static func matches(_ clause: String, doubted: Bool = false) -> [Rule] {
        let text = withoutProducts(clause)
        let claims = clearedClaim.map { spans(of: $0, in: text) } ?? []
        let found: [(Rule, [(Int, Int)])] = compiledRules
            .map { ($0.0, spans(of: $0.1, in: text)) }
            .filter { !$0.1.isEmpty }
        var masked = Array((text as NSString).substring(from: 0).utf16)
        for (_, spans) in found {
            for (start, end) in spans where start < masked.count {
                for i in start..<min(end, masked.count) { masked[i] = 32 }
            }
        }
        let maskedText = String(utf16CodeUnits: masked, count: masked.count) as NSString
        func covered(_ span: (Int, Int)) -> Bool {
            claims.contains { $0.0 < span.1 && span.0 < $0.1 }
        }
        func vouched(_ span: (Int, Int)) -> Bool {
            if doubted { return false }
            return claims.contains { claim in
                let between = claim.1 <= span.0
                    ? maskedText.substring(with: NSRange(location: claim.1, length: span.0 - claim.1))
                    : maskedText.substring(with: NSRange(location: span.1, length: max(0, claim.0 - span.1)))
                return onlyFiller(between)
            }
        }
        var taken: [(Int, Int)] = []
        var out: [Rule] = []
        for (rule, spans) in found {
            for span in spans {
                if covered(span) || vouched(span) { continue }
                if taken.contains(where: { $0.0 <= span.1 && span.0 <= $0.1 }) { continue }
                taken.append(span)
                if !out.contains(rule) { out.append(rule) }
            }
        }
        return out
    }

    /// Risky rows — a cleared phrasing passes its own clause.
    ///
    /// **A name, its brackets and its note are scanned separately.** They used to be one
    /// string, joined with a plain space and split on `clausePattern` — and a plain space
    /// is not a separator, so the whole row was one clause and one cleared product word
    /// anywhere in it cleared every rule in it: "soy sauce / out of tamari" scanned clean.
    ///
    /// The name is the pot and everything else qualifies it, so a *claim* in a qualifier
    /// clears the name (see `qualifies`) and a *product* in one does not.
    static func scan(_ ingredients: [Ingredient]) -> [Risk] {
        var risks: [Risk] = []
        for ing in ingredients {
            var seen: Set<String> = []
            let (principal, asides) = parts(ing.name)
            // Every qualifier kept **whole**, brackets and all, so the doubt in one part
            // reaches the claim in another.
            var sources = asides.filter { !blank($0) }
            let note = ing.note ?? ""
            if !blank(note) { sources.append(note) }
            let principalReadings = blank(principal) ? [] : readings(principal)
            // A claim can only vouch for a single thing — in *every* reading of the
            // name, and a line break is read as a list as well as a wrap.
            let single = principalReadings.allSatisfy { clauses($0).count <= 1 }
            // Doubt is read across **everything** in the row. It gated only the
            // travelling claim, so a claim written in the name — "gluten-free soy sauce"
            // — with "check the label" in the note cleared itself. One flag for the row,
            // and no claim anywhere in it clears anything while it is set. Folded before
            // the claim is removed, so "fără gluten" is a claim and not the doubt "fara".
            let doubted = sources.contains { source in
                guard let doubt else { return false }
                return matches(doubt, withoutClaims(stripInvisible(source)))
            } || principalReadings.contains { reading in
                guard let doubt else { return false }
                return matches(doubt, withoutClaims(reading))
            }
            var fields: [String] = single && !doubted && sources.contains(where: qualifies)
                ? [] : [principal]
            // The qualifiers are scanned on their own account, and there the brackets
            // split out again, so a product inside one cannot clear the text around it.
            for source in sources {
                let (head, inner) = parts(source)
                fields.append(head)
                fields.append(contentsOf: inner)
            }
            for field in fields where !blank(field) {
                for reading in readings(field) {
                    for clause in clauses(reading) {
                        for rule in matches(clause, doubted: doubted) where !seen.contains(rule.term) {
                            seen.insert(rule.term)
                            risks.append(Risk(ingredient: ing.name, term: rule.term, why: rule.why))
                        }
                    }
                }
            }
        }
        return risks
    }

    /// What a *package* adds to the rules: things fine cooked from scratch that
    /// routinely hide wheat once someone has jarred them. The shopping list asks about
    /// these and the recipe page does not — a written decision, because that is where
    /// you hold the jar. What was not decided is that a recipe page should print
    /// "nothing found" over a row its own shopping list flags (CLAUDE.md §1).
    static let shopOnly: [String] = [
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
    ]

    /// Rows the shopping list would ask a label question about. Blunt on purpose: no
    /// clearing and no clause splitting — you are choosing between bottles.
    static func labelChecks(_ ingredients: [Ingredient]) -> [String] {
        var out: [String] = []
        for ing in ingredients {
            let probe = stripInvisible(ing.name).lowercased()
            if shopOnly.contains(where: { probe.contains($0) }) && !out.contains(ing.name) {
                out.append(ing.name)
            }
        }
        return out
    }

    /// Every flagged line, rows then method, as "soy sauce (why)" / "step 3 (why)" —
    /// the shape of the server's `risks_for`, which the draft gate reads.
    static func riskLines(_ ingredients: [Ingredient], _ steps: [Step]) -> [String] {
        scan(ingredients).map { "\($0.ingredient) (\($0.why))" }
            + scanSteps(steps).map { "step \($0.step + 1) (\($0.why))" }
    }

    struct MethodRisk: Equatable {
        let step: Int
        let text: String
        let term: String
        let why: String
    }

    struct Scanned: Equatable {
        let rules: Int
        let checked: Int
        let risks: [Risk]
        let stepsChecked: Int
        let methodRisks: [MethodRisk]
        let labelChecks: [String]
    }

    /// Risky method steps — one entry per rule per step.
    ///
    /// The audit read ingredient rows and nothing else, so a recipe that dredges beef in
    /// flour, thickens with a roux or finishes with a splash of soy sauce — all written
    /// in the method, where a cook writes what happens rather than what to buy — scanned
    /// clean. A gluten-free ingredient list is not a gluten-free dish (CLAUDE.md §1).
    ///
    /// `step` is the index in the list **as given**, blanks included: the number a cook
    /// is sent to is the number cook mode and the printed card put on the step.
    static func scanSteps(_ steps: [Step]) -> [MethodRisk] {
        var risks: [MethodRisk] = []
        for (index, step) in steps.enumerated() where !blank(step.text) {
            for hit in scan([Ingredient(amount: 1, unit: "", name: step.text)]) {
                risks.append(MethodRisk(step: index, text: step.text,
                                        term: hit.term, why: hit.why))
            }
        }
        return risks
    }

    /// What ran, over how much, and what it found.
    /// `scanIngredients` returns [] for a clean recipe and [] for no recipe at all, so a screen cannot tell "eighteen rules over eleven rows, nothing found" from "nothing ran".
    /// Those are not the same statement, and a cook with celiac should not be shown the same thing for both.
    /// The method is scanned as stored, not with its blanks removed first, so the step index is the one every other surface prints.
    static func scanned(_ ingredients: [Ingredient], _ steps: [Step] = []) -> Scanned {
        let rows = ingredients.filter { !blank($0.name) }
        // The method is counted separately, because "nothing found" over eleven
        // ingredients is a different statement from "nothing found" over the dish.
        return Scanned(rules: rules.count, checked: rows.count, risks: scan(rows),
                       stepsChecked: steps.filter { !blank($0.text) }.count,
                       methodRisks: scanSteps(steps),
                       labelChecks: labelChecks(rows))
    }

}
