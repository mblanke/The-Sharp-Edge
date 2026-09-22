import Foundation

/// The hidden-gluten audit, ported from `api/app/services/gf_audit.py` and pinned by
/// `shared/fixtures/gf_audit.scan_ingredients.json` (CLAUDE.md §14).
///
/// GF is load-bearing (§1). In local notebook mode nothing else checks a recipe for
/// a soy-sauce slip, so the rule regexes here are the contract, not a mirror.
enum GlutenAudit {

    struct Rule {
        let term: String   // regex, case-insensitive
        let why: String
    }

    struct Risk: Equatable {
        let ingredient: String
        let term: String
        let why: String
    }

    /// An ingredient matching a rule is risky unless it also matches `cleared`.
    /// The rules speak the four languages the app captures in (en/fr/de/ro).
    /// They were English only, so a recipe captured in German, French or Romanian scanned clean whatever was in it.
    /// German compounds, so the stems match without a trailing boundary — which is why buchweizen and reismehl are in the cleared list, checked first and per clause.
    /// The rules speak the four languages the app captures in (en/fr/de/ro).
    /// They were English only, so a recipe captured in German, French or Romanian scanned clean whatever was in it.
    /// They are ASCII because the text is diacritic-folded first: JavaScript's word boundary is ASCII-only, so an accented term matches in Python and ICU and not in the browser.
    static let rules: [Rule] = [
        Rule(term: #"soy sauce|soya sauce|sojaso(ss|s)e|sojasauce|sauce soja|sos de soia"#, why: "usually wheat-brewed — use GF tamari"),
        Rule(term: #"\bshoyu\b"#, why: "wheat-brewed soy sauce"),
        Rule(term: #"worcesters?(hire)? sauce|worcestershire"#, why: "often contains malt vinegar (US); Lea & Perrins Canada is GF"),
        Rule(term: #"\bmalt(ed|s)?\b|malt vinegar|malt extract|\bmalz"#, why: "malt is barley"),
        Rule(term: #"\bbarley\b|\bgerste|\borge\b|\borz\b"#, why: "gluten grain"),
        Rule(term: #"\brye\b|\broggen|\bseigle\b|\bsecara\b"#, why: "gluten grain"),
        Rule(term: #"\bwheat\b|\bweizen|\bble\b|\bgrau\b"#, why: "gluten grain"),
        Rule(term: #"\bflours?\b|mehl\b|\bmehl|\bfarines?\b|\bfaina\b"#, why: "wheat unless explicitly GF"),
        Rule(term: #"\bpanko\b|breadcrumbs?|bread crumbs?|paniermehl|semmelbrosel|\bchapelure\b|\bpesmet\b"#, why: "wheat bread"),
        Rule(term: #"\bcouscous\b|\bsemolina\b|\bfarro\b|\bspelt\b|\borzo\b|\bgriess\b|\bsemoule\b|(?<!sel )\bgris\b|\bdinkel|\bepeautre\b"#, why: "wheat product"),
        Rule(term: #"hoisin|teriyaki|\bponzu\b|\bmaggi\b|hp sauce|brown sauce|gochujang|shaoxing|kecap manis|char siu|black bean sauce|doenjang|\bmirin\b|\bsukiyaki\b|tonkatsu|okonomiyaki|yakisoba|\bponzu\b|sambal kecap|oyster.?flavou?red|\bunagi sauce\b|\bbulldog sauce\b"#, why: "commonly thickened with wheat"),
        Rule(term: #"\bmarmite\b|yeast extract|\bvegemite\b|\bbovril\b|brewer.?s? yeast"#, why: "brewer's yeast is a barley by-product"),
        Rule(term: #"cream of \w+ soup|condensed soup|soup mix|\bbisquick\b|(pancake|cake|brownie|muffin|waffle|batter|baking|cornbread|falafel|tempura|scone|biscuit|bread|pastry|stuffing|gravy|batter) mix"#, why: "a boxed or condensed mix is wheat-thickened unless it says otherwise"),
        Rule(term: #"corn ?flakes?|bran flakes?|\bkrispies\b|\bovaltine\b|\bhorlicks\b|\bweetabix\b|\bmuesli\b|\bgranola\b"#, why: "breakfast cereals are sweetened with barley malt"),
        Rule(term: #"\bgravy\b|\bbisto\b"#, why: "gravy is thickened with flour unless it says otherwise"),
        Rule(term: #"oyster sauce|austernso(ss|s)e|sauce d.huitre"#, why: "often contains wheat"),
        Rule(term: #"\bmiso\b"#, why: "some miso is barley-based"),
        Rule(term: #"\bbeers?\b|\blagers?\b|\bstouts?\b|\bales?\b|\bporters?\b|\bpilsner|\bipa\b|\bshandy\b|hefeweizen|witbier|\bbier\b|\bbiere\b|\bbere\b"#, why: "barley malt"),
        Rule(term: #"\bseitan\b"#, why: "is wheat gluten"),
        Rule(term: #"bouillon|broth base|stock cube|bruhwurfel|\bbruhe\b"#, why: "cheap bases can hide wheat"),
        Rule(term: #"\bpaprika blends?\b|spice mix|seasoning mix|gewurzmischung|melange d.epices"#, why: "anti-caking agents can be wheat"),
        Rule(term: #"wasabi (oil|paste|powder)"#, why: "often contains wheat — check the label"),
        Rule(term: #"\bbreads?\b|breadstick|\bbrioches?\b|\bbaguettes?\b|\bcrouton|\bcrumpet|\bbagel|\bsourdough\b|\bciabatta\b|\bfocaccia\b|\bpumpernickel\b|bread\b|\bchallah\b|\bbrioche\b|\bbuns?\b|\brolls\b|\bmuffins?\b|\bscones?\b|\b(kaiser|hoagie|sub|dinner|crusty|bread|sandwich|brioche|hot dog|burger|hamburger|onion|potato|sesame|milk|bread) rolls?\b|brot\b|\bsemmel|\bbrotchen\b|\bknodel\b|\bzwieback\b|\bpain\b|\bpaine\b"#, why: "wheat bread unless explicitly GF"),
        Rule(term: #"\bpasta\b(?!\s*sauce)|\bpastina\b|\bspaghetti\b(?!\s*sauce)|linguin|fettuccin|fettucin|\bpenne\b|macaroni|lasagn|ravioli|tortellin|tortelloni|\bshells\b|\bbow ?ties?\b|\belbows\b|\bnoodle|\budon\b|\bramen\b|\bsoba\b|\bnudel|\bspa(e)?tzle\b|paste fainoase|rigatoni|fusilli|farfall|tagliatelle|pappardelle|vermicelli|\bgnocch|\bziti\b|bucatini|orecchiette|rotini|conchiglie|cavatappi|capellini|angel hair|cannelloni|manicotti|gemelli|campanelle|paccheri|casarecce|\btrofie\b|ditalini|agnolotti|cappelletti|\bfideo\b|\bstelline\b|\bmafalde\b|\bbaked ziti\b|\bcouscous\b|\bteigwaren\b|\bnouille|\bpates\b|\bschnitzel\b"#, why: "wheat pasta unless explicitly GF"),
        Rule(term: #"\bpastr(y|ies)\b|\bphyllo\b|\bfilo\b|pie crust|\bdoughs?\b|\bcroissant|\bteig\b|\bbatters?\b|\bstuffing\b|\bbiscuit"#, why: "wheat pastry unless explicitly GF"),
        Rule(term: #"\broux\b"#, why: "a roux is flour and fat"),
        Rule(term: #"\bbreaded\b|\bbreading\b|\bbatter.?(ed|fried)\b|fish sticks?|fish fingers?|\bschnitzel\b|\btempura\b|\bkatsu\b|\bmilanese\b"#, why: "a crumb or batter coating is wheat unless explicitly GF"),
        Rule(term: #"\bcracker|\bpretzel|\bmatzo|\bmatzah\b|\brusks?\b|\bcookies?\b|\bbrownies?\b|ladyfinger|\bwafers?\b|\bshortbread\b|\bbiscotti\b|sponge cake|pound cake|angel food cake|sponge fingers?|\bsavoiardi\b|\bgenoise\b|\bmadeleine|\bbiscuits?\b|\bfruitcake\b|\bshortcake\b|\bcupcakes?\b|\bdoughnut|\bdonut|\bcake mix\b"#, why: "wheat"),
        Rule(term: #"pie crust|pie shell|pizza crust|pizza base|pizza dough|tart shell|pastry case|graham crust|\bcrepes?\b|\bcrepe\b|\bwaffles?\b|\bpierogi|\bblini\b|\bblintz"#, why: "wheat pastry or batter unless explicitly GF"),
        Rule(term: #"\bpitas?\b|\bnaans?\b|chapati|\bflour tortilla|\btortillas?\b|\bwraps?\b|\bwrapper|\bdumpling|\bwonton|\bgyoza\b|\broti\b|\bparatha|\bpuri\b|\blavash\b|\binjera\b"#, why: "wheat flatbread or wrapper unless explicitly GF"),
        Rule(term: #"\bbulgur\b|\bfreekeh\b|\beinkorn\b|\bemmer\b|\bkamut\b|triticale|\bdurum\b|\bgraham\b|\bvollkorn|\bmaida\b|\batta\b|\bfarina\b|\btabbouleh\b|\btabouli\b|\bseitan\b"#, why: "wheat grain"),
    ]

    /// Clearing has two tiers, because one of them can be negated and the other cannot.
    ///
    /// A product named in the pot — tamari, rice flour, buckwheat — clears outright;
    /// nobody writes "not tamari" as a warning. A gluten-free *claim* can be reversed,
    /// and the whole list used to be one bare substring test run before the rules, so
    /// "not GF", "need a GF sub" and "nicht glutenfrei" all silenced the warning: the
    /// note a celiac household writes to mark the dangerous bottle was the suppressor.
    /// The claim is removed from the clause and what is left is checked for doubt, which
    /// is what lets `sans` and `fara` count as doubt without disarming the French and
    /// Romanian clearings that contain them.
    static let clearedProductPattern = #"\btamari\b|rice flour|almond flour|corn flour|chickpea flour|potato flour|oat flour|buckwheat flour|sorghum flour|teff flour|millet flour|tapioca flour|cassava flour|coconut flour|quinoa flour|amaranth flour|\barrowroot|gram flour|besan\b|masa harina|\bcornmeal|\bpolenta\b|\bcornstarch|corn starch|potato starch|tapioca starch|\bxanthan\b|\bpsyllium\b|reismehl|mandelmehl|maismehl|kichererbsenmehl|kartoffelmehl|farine de riz|farine d.amande|farine de mais|farine de pois chiche|faina de orez|faina de porumb|buckwheat|buchweizen|sarrasin|hrisca|rice noodle|rice paper|rice pasta|glass noodle|bean thread|shirataki|rice vermicelli|mung bean vermicelli|quinoa pasta|brown rice pasta|potato gnocchi|cauliflower gnocchi|100.? buckwheat|buckwheat soba|rice cracker|rice cake|corn cake|lettuce cup|rice wrapper|summer roll|rice paper roll|ginger ale|ginger beer|root beer|birch beer|sarsaparilla|corn pasta|chickpea pasta|lentil pasta|corn tortilla|lettuce wrap|rice cracker|seed cracker|zucchini noodle|courgette noodle|veggie noodle|\bzoodle|spiralized|palmini"#
    static let clearedClaimPattern = #"certified gf|gluten[- ]?free|glutenfrei|sans gluten|fara gluten|\bgf\b"#
    static let doubtPattern = #"\?|\bis it\b|\bcheck\b|\bverify\b|\bconfirm\b|\bprobably\b|\bmight\b|\bshould\b|\bthink\b|\bassume\b|\bsupposedly\b|\bapparently\b|\bhopefully\b|\bnot\b|\bno\b|\bnon\b|n't\b|\bwithout\b|\bunavailable\b|\bunless\b|\bneed(s|ed)?\b|\bfind\b|\bsubstitut|\bsub\b|\balternative\b|\boption\b|\binstead\b|\btbd\b|\bwhether\b|\bunsure\b|\bif\b|\bmaybe\b|\bout of\b|\bran out\b|\bnicht\b|\bkein|\bohne\b|\bpas\b|\baucun|\bnu\b|\bfara\b"#

    /// Internal, not private: `ShoppingMerge.checkGluten` runs the same rules rather
    /// than keeping a second copy of them — one vocabulary, defined once (§14).
    static let compiledRules: [(Rule, NSRegularExpression)] = rules.compactMap { rule in
        (try? NSRegularExpression(pattern: rule.term, options: .caseInsensitive)).map { (rule, $0) }
    }
    private static let clearedProduct = try? NSRegularExpression(pattern: clearedProductPattern,
                                                                 options: .caseInsensitive)
    private static let clearedClaim = try? NSRegularExpression(pattern: clearedClaimPattern,
                                                               options: .caseInsensitive)
    private static let doubt = try? NSRegularExpression(pattern: doubtPattern,
                                                        options: .caseInsensitive)

    /// A literal space in a rule also matches a hyphen: "soy sauce" finds "soy-sauce".
    static func hyphenated(_ term: String) -> String {
        term.replacingOccurrences(of: " ", with: "[ -]")
    }

    /// Whether `re` clears `text`: the term is there, and nothing around it doubts it.
    ///
    /// The doubt test used to guard the claim tier only — the product tier returned true
    /// on the first line of `clears`, before doubt was considered — on the reasoning that
    /// nobody writes "not tamari" as a warning. A celiac household writes exactly that:
    /// "soy sauce" noted "out of tamari", "all-purpose flour" noted "do not use rice
    /// flour". A product is a noun and a claim is an assertion, but a *sentence* around
    /// either one can reverse it, and the sentence is what a cook types.
    static func clearedBy(_ re: NSRegularExpression, _ clause: String,
                          _ context: String? = nil) -> Bool {
        guard let m = re.firstMatch(in: clause, range: NSRange(clause.startIndex..., in: clause))
        else { return false }
        // Doubt is read over the whole line, not just the clause the term sits in. The
        // splitter exists so a cleared *term* in one clause cannot clear another — but
        // it was also separating a doubt word from the claim it doubts, so a comma
        // disarmed it: "gluten free, but not the one we have" cleared. A term still
        // clears only its own clause; only the doubt test widens.
        let found = (clause as NSString).substring(with: m.range)
        let rest = withoutFirst(found, in: context ?? clause)
        guard let doubt else { return true }
        return !matches(doubt, rest)
    }

    /// Whether this clause takes a risk off the table. Read with the hyphen as a space
    /// as well, exactly as far as the rules are. Both tiers are tried even when the
    /// first is blocked by doubt: "faina de orez fara gluten" has a product with `fara`
    /// beside it *and* a claim that survives, and it is the claim that clears it.
    /// A cleared product, plus the rest of the word it starts — longest alternative
    /// first, because alternation is leftmost-first and `buckwheat` before `buckwheat
    /// soba` left "soba" behind. A literal space matches a hyphen, as in a rule.
    private static let clearedProductWord: NSRegularExpression? = {
        let alternatives = clearedProductPattern
            .components(separatedBy: "|")
            .sorted { $0.count > $1.count }
            .map(hyphenated)
            .joined(separator: "|")
        return try? NSRegularExpression(pattern: "(?:\(alternatives))\\w*",
                                        options: .caseInsensitive)
    }()

    /// `text` with every cleared product taken out of it.
    ///
    /// A cleared product used to clear the whole clause it sat in, so it vouched for
    /// everything beside it: "Toss the rice noodles in oyster sauce" and "buckwheat
    /// pancake mix" both scanned clean. A product is evidence about itself, and
    /// whatever is left is still scanned (CLAUDE.md §1).
    /// `text` with every gluten-free claim taken out of it — used to ask whether a
    /// qualifier *doubts* anything, without the claim's own words counting as their own
    /// answer ("fara gluten" contains `fara`, which is doubt).
    static func withoutClaims(_ text: String) -> String {
        guard let clearedClaim else { return text }
        return clearedClaim.stringByReplacingMatches(
            in: text, range: NSRange(location: 0, length: (text as NSString).length),
            withTemplate: " ")
    }

    static func withoutProducts(_ text: String) -> String {
        guard let clearedProductWord else { return text }
        return clearedProductWord.stringByReplacingMatches(
            in: text, range: NSRange(location: 0, length: (text as NSString).length),
            withTemplate: " ")
    }

    static func clears(_ clause: String, _ context: String? = nil) -> Bool {
        let line = context ?? clause
        for (text, seen) in [(clause, line),
                             (clause.replacingOccurrences(of: "-", with: " "),
                              line.replacingOccurrences(of: "-", with: " "))] {
            if let clearedClaim, clearedBy(clearedClaim, text, seen) { return true }
        }
        return false
    }

    /// Whether this aside asserts that the *name* beside it is gluten-free.
    ///
    /// Only the claim tier travels across the gap between a name and something
    /// qualifying it. A claim is an assertion about an ingredient; a product word is a
    /// second noun, and in an aside it has three readings the row gives no way to tell
    /// apart: "soy sauce / tamari" is a replacement, "all-purpose flour / rice flour for
    /// dusting" is a second ingredient, "soy sauce / out of tamari" is a thing you have
    /// run out of. One of those three is a hospital (CLAUDE.md §1), so an aside's
    /// products clear the aside's own clauses and nothing else.
    ///
    /// And a claim needs a subject. "soy sauce (or tamari for gluten-free)" — a real
    /// line in this notebook — claims gluten-free *about the tamari*, and letting it
    /// travel would silence the soy sauce beside it. So the claim travels only when what
    /// is left of its clause names no other ingredient: no cleared product, no rule term.
    /// Words a gluten-free claim may be surrounded by and still be about the name
    /// beside it.
    ///
    /// This asked the opposite question — "does the rest name another ingredient?" —
    /// against the two food vocabularies this module has, so a claim about any *other*
    /// food read as subjectless and travelled: "soy sauce" noted "the mirin is gluten
    /// free" scanned clean. **This enumeration fails safe**: a word missing from it
    /// costs a warning a cook dismisses, where a food missing from the old test cost
    /// the warning entirely.
    static let filler: Set<String> = [
        "100", "a", "aceasta", "acest", "all", "an", "and", "are",
        "asta", "be", "been", "both", "bottle", "bought", "box", "brand",
        "buy", "c", "ce", "certified", "cet", "cette", "completely", "das",
        "de", "definitely", "dem", "den", "der", "die", "diese", "dieser",
        "dieses", "du", "e", "entirely", "es", "est", "este", "for",
        "fully", "ganz", "get", "got", "guaranteed", "had", "has", "have",
        "i", "in", "is", "ist", "it", "its", "jar", "kind",
        "la", "label", "le", "les", "mine", "of", "on", "one",
        "ones", "option", "or", "ours", "packet", "pct", "percent", "really",
        "s", "sind", "sont", "sort", "sunt", "that", "the", "them",
        "these", "they", "this", "those", "totally", "tout", "type", "use",
        "used", "using", "variety", "verified", "version", "was", "we", "were",
        "you", "yours",
    ]

    /// Whether this text says nothing but grammar — no subject of its own.
    static func onlyFiller(_ text: String) -> Bool {
        text.lowercased()
            .components(separatedBy: CharacterSet(charactersIn:
                "0123456789abcdefghijklmnopqrstuvwxyz").inverted)
            .filter { !$0.isEmpty }
            .allSatisfy { filler.contains($0) }
    }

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
    /// GF)" is one thing described twice — and that was implemented by *not* splitting on
    /// it, so the bracket contents sat in the same clause as the name. Which made it the
    /// note defect one field over: "all-purpose flour (rice flour also works)" and "panko
    /// breadcrumbs (rice flour ok)" both scanned clean. An aside is a note punctuated
    /// differently, so it is treated as one: its claim qualifies the name, its products
    /// do not.
    static let parentheticalPattern = #"\(([^)]*)\)"#
    private static let parenthetical = try? NSRegularExpression(pattern: parentheticalPattern)

    /// The text outside the brackets, and each bracketed aside.
    static func parts(_ field: String) -> (String, [String]) {
        guard let parenthetical else { return (field, []) }
        let ns = field as NSString
        let full = NSRange(location: 0, length: ns.length)
        let asides = parenthetical.matches(in: field, range: full).map {
            ns.substring(with: $0.range(at: 1))
        }
        return (parenthetical.stringByReplacingMatches(in: field, range: full, withTemplate: " "),
                asides)
    }

    /// `text` with the FIRST occurrence of `term` blanked out.
    ///
    /// `replacingOccurrences` replaces every occurrence, where Python's `str.replace(…, 1)`
    /// and JavaScript's string-pattern `.replace` both replace one. No fixture happens to
    /// repeat a term, so the three would have agreed until the day one did.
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
    /// server. Stripping them first means all three ports see the same letters. GF is
    /// load-bearing (CLAUDE.md §1): a term that is only invisible is still gluten.
    /// A soft hyphen is a hyphenation point *inside* a word, so it closes up: "bar-ley"
    /// is "barley". Every other invisible separates, so it becomes a space:
    /// "wheat<ZWJ>flour" is "wheat flour", not "wheatflour". Both readings find gluten.
    static let softHyphen: Unicode.Scalar = "\u{00ad}"
    static let apostrophes: Set<Unicode.Scalar> = [
        "\u{2018}", "\u{2019}", "\u{02bb}", "\u{02bc}", "\u{2032}", "\u{ff07}",
    ]
    /// Whether this scalar is invisible ink rather than part of a word.
    ///
    /// The test was `generalCategory == .format`, which was the fourth attempt at
    /// hand-describing "not part of the word" and still missed two kinds of character,
    /// each differently on each port. Hangul fillers (U+115F, U+1160, U+3164, U+FFA0)
    /// are category *Lo* — letters — so ICU's word boundary treats them as word
    /// characters while JavaScript's ASCII one does not: "pearl barley<U+3164>" scanned
    /// clean here and on the server and flagged in the browser. The combining grapheme
    /// joiner and the variation selectors are Mn with combining class zero, so Python
    /// kept them where JavaScript's `\p{M}` stripped them.
    ///
    /// `Default_Ignorable_Code_Point` is the property that means this, and Swift has it.
    /// Python does not, so it transcribes the ranges and `gf_audit.is_separator` checks
    /// that transcription against this answer.
    static func isIgnorable(_ scalar: Unicode.Scalar) -> Bool {
        scalar.properties.isDefaultIgnorableCodePoint
    }

    /// Whether this scalar breaks a word: invisible, control or space.
    ///
    /// The control range is separate because the engines disagree there too: Python's
    /// `\s` matches the C0 separators U+001C–U+001F and neither client's whitespace test
    /// does, so a pasted record separator collapsed to a space on the server — finding
    /// the gluten — and stayed put on both clients, which did not.
    static func isSeparator(_ scalar: Unicode.Scalar) -> Bool {
        isIgnorable(scalar) || scalar.properties.isWhitespace
            || scalar.value <= 0x1F || (0x7F...0x9F).contains(scalar.value)
    }

    /// Runs of whitespace collapse to one, and that is not cosmetic: turning an
    /// invisible into a space is right, but when it sits *beside* a space it leaves two,
    /// and every multi-word rule stops matching — "soy<ZWSP> sauce" became "soy  sauce",
    /// which `soy sauce` does not find. The first invisible fix caught the single-word
    /// case and left this one, which is the commoner shape: pasted text carries its
    /// zero-width space at a word break.
    static func stripInvisible(_ text: String) -> String {
        // `IngredientParse.stripDiacritics` is the notebook's folder and is already
        // fixture-pinned: cedilla map, ß -> ss, NFKD. The rules are ASCII because
        // JavaScript's word boundary is, so folding is what keeps all three agreeing.
        // A typographic apostrophe folds to an ASCII one: `n't` in the doubt pattern is
        // ASCII, and every keyboard, OCR pass and paste from a web page writes U+2019,
        // so "isn’t gluten free" cleared the risk while "isn't gluten free" did not.
        let folded = String(String.UnicodeScalarView(text.unicodeScalars.map {
            apostrophes.contains($0) ? "'" : $0
        }))
        // Separators become spaces *before* the diacritic fold, not after: folding is
        // where the ports disagreed about the combining grapheme joiner and the
        // variation selectors, and a scalar that is already a space is one NFKD never
        // sees.
        var spaced = String.UnicodeScalarView()
        for scalar in folded.unicodeScalars where scalar != softHyphen {
            spaced.append(isSeparator(scalar) ? " " : scalar)
        }
        let text = IngredientParse.stripDiacritics(String(spaced))
        var out = String.UnicodeScalarView()
        var lastWasSpace = false
        for scalar in text.unicodeScalars {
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

    /// Where one ingredient line stops describing one thing and starts describing another.
    ///
    /// `cleared` used to be tested against the whole name-plus-note, so a cleared phrase
    /// *anywhere* in the row cleared every risk in it: "all-purpose flour, plus corn flour
    /// for dusting" scanned clean, and the wheat flour beside it was never checked. No
    /// exotic input — a comma. Splitting is deliberately eager, because splitting too much
    /// reports a risk a cook then dismisses and splitting too little feeds a celiac gluten
    /// (CLAUDE.md §1): one is an annoyance, the other is a hospital.
    ///
    /// Not a separator: parentheses. "soy sauce (certified GF)" is one thing described
    /// twice, the way a note describes a name — and for the same reason, it is lifted
    /// out by `parts` and qualifies the name under the same rule a note does.
    static let clausePattern = #"[,;/+&!]|[:.](?!\d)|\bwith\b|\bmit\b|\bavec\b|\bcu\b|\bfor\b|\bbefore\b|\bafter\b|\bfrom\b|\bexcept\b|\bbesides?\b|\bwhile\b|\bthen\b|\buntil\b|\binto\b|\bonto\b|\bin\b|\bon\b|\bover\b|\bunder\b|\bfur\b|\bvor\b|\bnach\b|\bpour\b|\bavant\b|\bapres\b|\bpentru\b|\bor\b|\bplus\b|\band\b|\bund\b|\boder\b|\bet\b|\bou\b|\bsi\b|\bsau\b"#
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

    /// Every way this text could be read once the invisibles are resolved.
    ///
    /// A hyphen and a zero-width character are the same ambiguity: "soy-sauce" and
    /// "soy<ZWSP>sauce" are two words joined; "bar-ley" and "bar<ZWSP>ley" are one word
    /// split. `stripInvisible` renders both as a space, which finds the first and loses
    /// the second. Both readings, as the soft hyphen has always had.
    static func readings(_ raw: String) -> [String] {
        var out: [String] = []
        // A soft hyphen is the hyphen's ambiguity in invisible ink, so it gets the
        // hyphen's treatment: closed up ("bar-ley" is "barley") *and* opened out
        // ("soy-sauce" is two words). It was only ever closed up, so "soy<SHY>sauce"
        // became "soysauce" and every multi-word rule stopped matching.
        let opened = String(String.UnicodeScalarView(raw.unicodeScalars.map {
            $0 == softHyphen ? " " : $0
        }))
        for variant in [raw, opened] {
            let text = stripInvisible(variant)
            for reading in [text, text.contains("-")
                                    ? text.replacingOccurrences(of: "-", with: "") : ""]
            where !reading.isEmpty && !out.contains(reading) {
                out.append(reading)
            }
            // Closed up, but only when a format character was actually folded into a
            // space. The test used to be `text != raw`, which is true of any fold — a
            // diacritic or an apostrophe — so "doesn’t say gluten free" also produced
            // "doesn'tsayglutenfree", where `n't\b` has no boundary and doubt vanished.
            if variant.unicodeScalars.contains(where: isIgnorable) {
                let closed = text.components(separatedBy: .whitespaces).joined()
                if !closed.isEmpty && !out.contains(closed) { out.append(closed) }
            }
        }
        return out
    }

    /// Risky rows — a cleared phrasing passes its own clause, first matching rule per clause.
    ///
    /// **A name, its brackets and its note are scanned separately.** They used to be one
    /// string, joined with a plain space and split on `clausePattern` — and a plain space
    /// is not a separator, so the whole row was one clause and one cleared product word
    /// anywhere in it cleared every rule in it: "soy sauce / out of tamari",
    /// "all-purpose flour / rice flour for dusting" and "all-purpose flour (rice flour
    /// also works)" all scanned clean. That is the "all-purpose flour, plus corn flour
    /// for dusting" defect still live — the earlier fix only ever reached the phrasings
    /// that happen to contain a comma, "or", "plus" or "and".
    ///
    /// The name is the pot and everything else qualifies it, so a *claim* in a qualifier
    /// clears the name (see `qualifies`) and a *product* in one does not.
    static func scan(_ ingredients: [Ingredient]) -> [Risk] {
        var risks: [Risk] = []
        for ing in ingredients {
            var seen: Set<String> = []
            let (principal, asides) = parts(ing.name)
            // Every qualifier kept **whole**, brackets and all: they used to be split
            // first, which put "gluten free" in one and "(check the label)" in another,
            // so the doubt never reached the claim it doubts. A bracket separates
            // things for finding gluten and joins them for doubting a claim.
            var sources = asides.filter { !$0.trimmingCharacters(in: .whitespaces).isEmpty }
            let note = ing.note ?? ""
            if !note.trimmingCharacters(in: .whitespaces).isEmpty { sources.append(note) }
            // A claim can only vouch for a single thing. Dropping the whole principal
            // meant one bracket silenced a whole sentence.
            let single = clauses(stripInvisible(principal)).count <= 1
            // Doubt is read across **every** qualifier, not one at a time: a claim in
            // the bracket and the doubt in the note sat in different sources, so the
            // doubt never reached the claim.
            let doubted = sources.contains { source in
                guard let doubt else { return false }
                return matches(doubt, stripInvisible(withoutClaims(source)))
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
            for field in fields where !field.trimmingCharacters(in: .whitespaces).isEmpty {
                for reading in readings(field) {
                for clause in clauses(reading) {
                    // `context` is the whole reading: doubt is read over the line.
                    if clears(clause, reading) { continue }
                    let text = withoutProducts(clause)
                    for rule in rules
                    where (try? NSRegularExpression(pattern: hyphenated(rule.term),
                                                    options: .caseInsensitive))
                        .map({ matches($0, text) }) == true {
                        if !seen.contains(rule.term) {
                            seen.insert(rule.term)
                            risks.append(Risk(ingredient: ing.name, term: rule.term, why: rule.why))
                        }
                        break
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
    /// clean, and `scanned()` reported every rule run over every row and nothing found.
    /// A gluten-free ingredient list is not a gluten-free dish (CLAUDE.md §1).
    ///
    /// Kept apart from `scan` rather than folded into it: a step is prose, so it is
    /// likelier to mention a food without putting it in the pot ("also good on cold
    /// noodles"), and a surface should be able to say *where* it found the thing.
    static func scanSteps(_ steps: [Step]) -> [MethodRisk] {
        var risks: [MethodRisk] = []
        for (index, step) in steps.enumerated()
        where !step.text.trimmingCharacters(in: .whitespaces).isEmpty {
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
    static func scanned(_ ingredients: [Ingredient], _ steps: [Step] = []) -> Scanned {
        let rows = ingredients.filter { !$0.name.trimmingCharacters(in: .whitespaces).isEmpty }
        let lines = steps.filter { !$0.text.trimmingCharacters(in: .whitespaces).isEmpty }
        // The method is counted separately, because "nothing found" over eleven
        // ingredients is a different statement from "nothing found" over the dish.
        return Scanned(rules: rules.count, checked: rows.count, risks: scan(rows),
                       stepsChecked: lines.count, methodRisks: scanSteps(lines),
                       labelChecks: labelChecks(rows))
    }

}
