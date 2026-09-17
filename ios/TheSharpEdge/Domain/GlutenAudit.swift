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
    static let rules: [Rule] = [
        Rule(term: #"soy sauce"#, why: "usually wheat-brewed — use GF tamari"),
        Rule(term: #"\bshoyu\b"#, why: "wheat-brewed soy sauce"),
        Rule(term: #"worcestershire"#, why: "often contains malt vinegar (US); Lea & Perrins Canada is GF"),
        Rule(term: #"\bmalt(ed)?\b|malt vinegar|malt extract"#, why: "malt is barley"),
        Rule(term: #"\bbarley\b"#, why: "gluten grain"),
        Rule(term: #"\brye\b"#, why: "gluten grain"),
        Rule(term: #"\bwheat\b"#, why: "gluten grain"),
        Rule(term: #"\bflour\b"#, why: "wheat unless explicitly GF"),
        Rule(term: #"\bpanko\b|breadcrumbs?|bread crumbs?"#, why: "wheat bread"),
        Rule(term: #"\bcouscous\b|\bsemolina\b|\bfarro\b|\bspelt\b|\borzo\b"#, why: "wheat product"),
        Rule(term: #"hoisin"#, why: "commonly thickened with wheat"),
        Rule(term: #"oyster sauce"#, why: "often contains wheat"),
        Rule(term: #"\bmiso\b"#, why: "some miso is barley-based"),
        Rule(term: #"\bbeer\b|\blager\b|\bstout\b|\bale\b"#, why: "barley malt"),
        Rule(term: #"\bseitan\b"#, why: "is wheat gluten"),
        Rule(term: #"bouillon|broth base|stock cube"#, why: "cheap bases can hide wheat"),
        Rule(term: #"\bpaprika blend\b|spice mix|seasoning mix"#, why: "anti-caking agents can be wheat"),
        Rule(term: #"wasabi (oil|paste|powder)"#, why: "often contains wheat — check the label"),
    ]

    static let clearedPattern = #"gluten[- ]free|\bgf\b|certified gf|tamari|rice flour|almond flour|corn flour|chickpea flour|buckwheat|potato flour|oat flour"#

    private static let compiled: [(Rule, NSRegularExpression)] = rules.compactMap { rule in
        (try? NSRegularExpression(pattern: rule.term, options: .caseInsensitive)).map { (rule, $0) }
    }
    private static let cleared = try? NSRegularExpression(pattern: clearedPattern, options: .caseInsensitive)

    private static func matches(_ re: NSRegularExpression, _ text: String) -> Bool {
        re.firstMatch(in: text, range: NSRange(text.startIndex..., in: text)) != nil
    }

    /// Risky rows — cleared phrasings pass, first matching rule wins.
    static func scan(_ ingredients: [Ingredient]) -> [Risk] {
        var risks: [Risk] = []
        for ing in ingredients {
            let text = "\(ing.name) \(ing.note ?? "")"
            if let cleared, matches(cleared, text) { continue }
            for (rule, re) in compiled where matches(re, text) {
                risks.append(Risk(ingredient: ing.name, term: rule.term, why: rule.why))
                break
            }
        }
        return risks
    }
}
