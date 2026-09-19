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
        Rule(term: #"\bmalt(ed)?\b|malt vinegar|malt extract|\bmalz"#, why: "malt is barley"),
        Rule(term: #"\bbarley\b|\bgerste|\borge\b|\borz\b"#, why: "gluten grain"),
        Rule(term: #"\brye\b|\broggen|\bseigle\b|\bsecara\b"#, why: "gluten grain"),
        Rule(term: #"\bwheat\b|\bweizen|\bble\b|\bgrau\b"#, why: "gluten grain"),
        Rule(term: #"\bflour\b|mehl\b|\bfarine\b|\bfaina\b"#, why: "wheat unless explicitly GF"),
        Rule(term: #"\bpanko\b|breadcrumbs?|bread crumbs?|paniermehl|semmelbrosel|\bchapelure\b|\bpesmet\b"#, why: "wheat bread"),
        Rule(term: #"\bcouscous\b|\bsemolina\b|\bfarro\b|\bspelt\b|\borzo\b|\bgriess\b|\bsemoule\b|\bgris\b|\bdinkel|\bepeautre\b"#, why: "wheat product"),
        Rule(term: #"hoisin"#, why: "commonly thickened with wheat"),
        Rule(term: #"oyster sauce|austernso(ss|s)e|sauce d.huitre"#, why: "often contains wheat"),
        Rule(term: #"\bmiso\b"#, why: "some miso is barley-based"),
        Rule(term: #"\bbeer\b|\blager\b|\bstout\b|\bale\b|\bbier\b|\bbiere\b|\bbere\b"#, why: "barley malt"),
        Rule(term: #"\bseitan\b"#, why: "is wheat gluten"),
        Rule(term: #"bouillon|broth base|stock cube|bruhwurfel|\bbruhe\b"#, why: "cheap bases can hide wheat"),
        Rule(term: #"\bpaprika blend\b|spice mix|seasoning mix|gewurzmischung|melange d.epices"#, why: "anti-caking agents can be wheat"),
        Rule(term: #"wasabi (oil|paste|powder)"#, why: "often contains wheat — check the label"),
        Rule(term: #"\bbread\b|breadstick|\bbrioche\b|\bbaguette\b|\bcrouton|\bcrumpet|\bbrot\b|\bpain\b|\bpaine\b"#, why: "wheat bread unless explicitly GF"),
        Rule(term: #"\bpasta\b(?!\s*sauce)|\bspaghetti\b(?!\s*sauce)|linguine|fettuccin|\bpenne\b|macaroni|lasagn|ravioli|tortellini|\bnoodle|\budon\b|\bramen\b|\bnudel|paste fainoase"#, why: "wheat pasta unless explicitly GF"),
        Rule(term: #"\bpastry\b|\bphyllo\b|\bfilo\b|pie crust|\bdough\b|\bcroissant|\bteig\b"#, why: "wheat pastry unless explicitly GF"),
        Rule(term: #"\broux\b"#, why: "a roux is flour and fat"),
        Rule(term: #"\bcracker|\bpretzel|\bmatzo|\bmatzah\b|\brusk\b"#, why: "wheat"),
        Rule(term: #"\bpita\b|\bnaan\b|chapati|\bflour tortilla|\bwrap\b|\bdumpling|\bwonton|\bgyoza\b"#, why: "wheat flatbread or wrapper unless explicitly GF"),
        Rule(term: #"\bbulgur\b|\bfreekeh\b|\beinkorn\b|\bemmer\b|\bkamut\b|triticale|\bdurum\b|\bgraham\b|\bvollkorn"#, why: "wheat grain"),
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
    static let clearedProductPattern = #"tamari|rice flour|almond flour|corn flour|chickpea flour|potato flour|oat flour|reismehl|mandelmehl|maismehl|kichererbsenmehl|kartoffelmehl|farine de riz|farine d.amande|farine de mais|farine de pois chiche|faina de orez|faina de porumb|buckwheat|buchweizen|sarrasin|hrisca|rice noodle|rice paper|rice pasta|glass noodle|bean thread|shirataki|corn pasta|chickpea pasta|lentil pasta|corn tortilla|lettuce wrap|rice cracker|seed cracker|zucchini noodle|courgette noodle|veggie noodle|\bzoodle|spiralized|palmini"#
    static let clearedClaimPattern = #"certified gf|gluten[- ]?free|glutenfrei|sans gluten|fara gluten|\bgf\b"#
    static let doubtPattern = #"\bnot\b|\bno\b|\bnon\b|n't\b|\bwithout\b|\bunavailable\b|\bunless\b|\bneed(s|ed)?\b|\bfind\b|\bsubstitut|\bsub\b|\balternative\b|\boption\b|\binstead\b|\btbd\b|\bwhether\b|\bunsure\b|\bif\b|\bmaybe\b|\bnicht\b|\bkein|\bohne\b|\bpas\b|\baucun|\bnu\b|\bfara\b"#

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

    /// Whether this clause takes a risk off the table. Read with the hyphen as a space
    /// as well, exactly as far as the rules are.
    static func clears(_ clause: String) -> Bool {
        for text in Set([clause, clause.replacingOccurrences(of: "-", with: " ")]) {
            if let clearedProduct, matches(clearedProduct, text) { return true }
            guard let clearedClaim,
                  let m = clearedClaim.firstMatch(in: text, range: NSRange(text.startIndex..., in: text))
            else { continue }
            let ns = text as NSString
            let rest = ns.substring(to: m.range.location) + " "
                + ns.substring(from: m.range.location + m.range.length)
            if let doubt, !matches(doubt, rest) { return true }
        }
        return false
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
    static let invisible: Set<Unicode.Scalar> = [
        "\u{200b}", "\u{200c}", "\u{200d}", "\u{200e}", "\u{200f}", "\u{2060}", "\u{feff}",
    ]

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
        let text = IngredientParse.stripDiacritics(text)
        var out = String.UnicodeScalarView()
        var lastWasSpace = false
        for scalar in text.unicodeScalars {
            if scalar == softHyphen { continue }
            // Every Unicode format character, not a hand-picked seven: there are 170,
            // and U+180E hid "soy sauce" outright.
            let isSpace = scalar.properties.generalCategory == .format
                || scalar.properties.isWhitespace
            if isSpace {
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
    /// twice, the way a note describes a name.
    static let clausePattern = #"[,;/]|\bor\b|\bplus\b|\band\b|\bund\b|\boder\b|\bet\b|\bou\b|\bsi\b|\bsau\b"#
    private static let clauseRe = try? NSRegularExpression(pattern: clausePattern,
                                                           options: .caseInsensitive)

    /// The parts of an ingredient line that describe different things.
    static func clauses(_ text: String) -> [String] {
        guard let clauseRe else { return [text] }
        let ns = text as NSString
        var parts: [String] = []
        var start = 0
        clauseRe.enumerateMatches(in: text, range: NSRange(location: 0, length: ns.length)) { m, _, _ in
            guard let m else { return }
            parts.append(ns.substring(with: NSRange(location: start, length: m.range.location - start)))
            start = m.range.location + m.range.length
        }
        parts.append(ns.substring(from: start))
        return parts.map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }
    }

    /// Risky rows — a cleared phrasing passes its own clause, first matching rule per clause.
    ///
    /// A note qualifies the name, so it rides along with every clause of it: "soy sauce"
    /// noted "gluten-free" is cleared. A note that offers an *alternative* becomes its own
    /// clause and clears only itself.
    static func scan(_ ingredients: [Ingredient]) -> [Risk] {
        var risks: [Risk] = []
        for ing in ingredients {
            var seen: Set<String> = []
            let text = stripInvisible("\(ing.name) \(ing.note ?? "")")
            // A hyphen means two things and both hid gluten: "soy-sauce" is two words
            // joined, "bar-ley" is one word a line break split. Read both.
            // A hyphen and a zero-width character are the same ambiguity: "soy-sauce"
            // and "soy<ZWSP>sauce" are two words joined; "bar-ley" and "bar<ZWSP>ley"
            // are one word split. Both readings, as the soft hyphen has always had.
            var readings = [text]
            if text.contains("-") { readings.append(text.replacingOccurrences(of: "-", with: "")) }
            let raw = "\(ing.name) \(ing.note ?? "")"
            if text != raw {
                let closed = stripInvisible("\(ing.name)\(ing.note ?? "")")
                    .components(separatedBy: .whitespaces).joined()
                if !closed.isEmpty && !readings.contains(closed) { readings.append(closed) }
            }
            for clause in readings.flatMap({ clauses($0) }) {
                if clears(clause) { continue }
                for rule in rules
                where (try? NSRegularExpression(pattern: hyphenated(rule.term), options: .caseInsensitive))
                    .map({ matches($0, clause) }) == true {
                    if !seen.contains(rule.term) {
                        seen.insert(rule.term)
                        risks.append(Risk(ingredient: ing.name, term: rule.term, why: rule.why))
                    }
                    break
                }
            }
        }
        return risks
    }

    struct Scanned: Equatable {
        let rules: Int
        let checked: Int
        let risks: [Risk]
    }

    /// What ran, over how much, and what it found.
    /// `scanIngredients` returns [] for a clean recipe and [] for no recipe at all, so a screen cannot tell "eighteen rules over eleven rows, nothing found" from "nothing ran".
    /// Those are not the same statement, and a cook with celiac should not be shown the same thing for both.
    static func scanned(_ ingredients: [Ingredient]) -> Scanned {
        let rows = ingredients.filter { !$0.name.trimmingCharacters(in: .whitespaces).isEmpty }
        return Scanned(rules: rules.count, checked: rows.count, risks: scan(rows))
    }

}
