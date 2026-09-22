import Foundation

/// The rules a proposed menu must satisfy, checked before a suggestion is shown.
///
/// A literal port of `api/app/services/menu_grammar.py`, pinned case-for-case by
/// `shared/fixtures/menu_grammar.*.json` (CLAUDE.md §14). Classifies each dish
/// (protein, technique, heat, make-ahead), then checks the menu: slot fit, repeats,
/// every diner's constraints, oven and hob contention, make-ahead ratio. Issues, not
/// refusals, and a 0–100 score for re-ranking. The iPad composes a menu in local
/// notebook mode, so this file is the rule.
enum MenuGrammar {

    static let proteinGroups: [(String, [String])] = [
        ("beef", ["beef", "steak", "brisket", "oxtail", "short rib", "ground beef", "mince"]),
        ("veal", ["veal"]),
        ("pork", ["pork", "bacon", "ham", "prosciutto", "pancetta", "chorizo", "salami", "sausage",
                  "pepperoni", "guanciale", "lardon"]),
        ("lamb", ["lamb", "mutton"]),
        ("poultry", ["chicken", "turkey", "duck", "goose", "poussin", "quail"]),
        ("game", ["venison", "rabbit", "boar", "pheasant", "partridge"]),
        ("fish", ["fish", "salmon", "tuna", "cod", "trout", "halibut", "haddock", "sardine",
                  "mackerel", "anchovy", "anchovie", "sea bass", "bass", "snapper", "sole", "monkfish"]),
        ("shellfish", ["shrimp", "prawn", "crab", "lobster", "clam", "mussel", "oyster", "scallop",
                       "squid", "octopus", "calamari", "crayfish", "langoustine"]),
        ("egg", ["egg"]),
        ("cheese", ["cheese", "parmesan", "cheddar", "mozzarella", "feta", "ricotta", "gruyere",
                    "brie", "goat cheese", "halloumi", "paneer", "burrata"]),
        ("legume", ["lentil", "chickpea", "bean", "tofu", "tempeh"]),
    ]
    static let proteinSkip = ["stock", "broth", "bouillon", "sauce", "worcestershire", "paste", "powder"]

    enum Heat: String { case oven, hob, grill, none }

    /// (technique, terms on step text, heat, make-ahead friendly). Order breaks ties.
    static let techniques: [(name: String, terms: [String], heat: Heat, ahead: Bool)] = [
        ("braise", ["braise", "braised", "braising", "stew", "stewed", "stewing", "simmer", "simmered",
                    "simmering"], .hob, true),
        ("roast", ["roast", "roasted", "roasting"], .oven, false),
        ("bake", ["bake", "baked", "baking"], .oven, true),
        ("grill", ["grill", "grilled", "grilling", "barbecue", "barbecued", "bbq", "broil", "broiled",
                   "char"], .grill, false),
        ("fry", ["fry", "fried", "frying", "saute", "sauteed", "sauteing", "sear", "seared", "searing",
                 "pan fry", "deep fry", "stir fry", "stir fried", "brown", "browned"], .hob, false),
        ("poach", ["poach", "poached", "poaching"], .hob, true),
        ("steam", ["steam", "steamed", "steaming"], .hob, false),
        ("boil", ["boil", "boiled", "boiling", "blanch", "blanched"], .hob, false),
        ("confit", ["confit"], .oven, true),
        ("sous vide", ["sous vide"], .hob, true),
        ("smoke", ["smoke", "smoked", "smoking"], .grill, true),
        ("raw", ["raw", "ceviche", "tartare", "carpaccio", "crudo", "marinate", "marinated", "chill",
                 "chilled", "refrigerate"], .none, true),
    ]

    /// Which recipe categories fit a slot. Empty means any.
    static let slotCategories: [String: [String]] = [
        "amuse": ["Appetizers & Preserves", "Sauces & Salsas", "Salads", "Sides", "Soups & Stews"],
        "appetizer": ["Appetizers & Preserves", "Salads", "Soups & Stews", "Sides", "Pasta", "Sandwiches"],
        "soup": ["Soups & Stews"],
        "salad": ["Salads"],
        "fish": ["Entrées", "Appetizers & Preserves", "Pasta"],
        "intermezzo": ["Drinks", "Baking & Desserts", "Sauces & Salsas"],
        "main": ["Entrées", "Pasta", "Sandwiches"],
        "cheese": [],
        "dessert": ["Baking & Desserts", "Breakfast"],
        "mignardises": ["Baking & Desserts"],
    ]

    static let makeAheadTargets: [String: Double] = ["none": 0, "some": 0.3, "mostly": 0.6, "all": 1]

    struct Dish {
        var slug: String = ""
        var title: String = ""
        var category: String = ""
        var gf: Bool = false
        var ingredients: [Ingredient] = []
        var steps: [String] = []
        var makeAhead: Bool? = nil
    }

    struct Course {
        var slot: MenuStructure.Slot
        var recipe: Dish
    }

    struct Facts: Equatable {
        var protein: String?
        var technique: String?
        var heat: Heat
        var makeAhead: Bool
    }

    struct Issue: Equatable {
        /// `swap` rides through from the celiac check: a course that needs the gluten-free version of one ingredient is an instruction to the cook, not a menu that fails to hold together,
        /// so it does not count toward `fails`.
        enum Severity: String { case fail, swap, warn }
        var code: String
        var severity: Severity
        var index: Int? = nil
        var message: String
    }

    struct Check: Equatable {
        var score: Int
        var issues: [Issue]
        var courses: [Facts]
    }

    struct Equipment {
        var ovens: Int = 1
        var burners: Int = 4
    }

    private static func stepKey(_ text: String) -> String {
        let folded = TextFold.stripDiacritics(text.lowercased())
        var out = ""
        var lastSpace = true
        for scalar in folded.unicodeScalars {
            let ok = (scalar >= "a" && scalar <= "z") || (scalar >= "0" && scalar <= "9")
            if ok { out.unicodeScalars.append(scalar); lastSpace = false }
            else if !lastSpace { out.append(" "); lastSpace = true }
        }
        return out.trimmingCharacters(in: .whitespaces)
    }

    static func proteinOf(_ ingredients: [Ingredient]) -> String? {
        for ing in ingredients {
            let key = ShoppingMerge.normaliseName(ing.name)
            if key.isEmpty || proteinSkip.contains(where: { Density.hasTerm(key, $0) }) { continue }
            for (group, terms) in proteinGroups where terms.contains(where: { Density.hasTerm(key, $0) }) {
                return group
            }
        }
        return nil
    }

    static func techniqueOf(_ steps: [String]) -> String? {
        var counts: [String: Int] = [:]
        for step in steps {
            let words = stepKey(step).split(separator: " ").map(String.init)
            for t in techniques {
                for term in t.terms {
                    let tw = term.split(separator: " ").map(String.init)
                    if tw.isEmpty || tw.count > words.count { continue }
                    for i in 0...(words.count - tw.count) where Array(words[i..<(i + tw.count)]) == tw {
                        counts[t.name, default: 0] += 1
                    }
                }
            }
        }
        var best: String? = nil
        var bestN = 0
        for t in techniques {
            let n = counts[t.name] ?? 0
            if n > bestN { best = t.name; bestN = n }
        }
        return best
    }

    static func classify(_ recipe: Dish) -> Facts {
        let technique = techniqueOf(recipe.steps)
        var heat = Heat.none
        var ahead = false
        if let t = techniques.first(where: { $0.name == technique }) { heat = t.heat; ahead = t.ahead }
        if let override = recipe.makeAhead { ahead = override }
        return Facts(protein: proteinOf(recipe.ingredients), technique: technique, heat: heat, makeAhead: ahead)
    }

    static func fitsSlot(_ slotType: String, category: String, protein: String?) -> Bool {
        guard let allowed = slotCategories[slotType] else { return false }
        if allowed.isEmpty { return true }
        if !allowed.contains(category) { return false }
        if slotType == "fish" { return protein == "fish" || protein == "shellfish" }
        return true
    }

    /// How many base servings a slot needs for this many diners.
    static func servingsFor(_ portion: String, diners: Int) -> Int {
        if diners < 1 { return 0 }
        let factor = MenuStructure.portionFactor(portion) ?? 1
        return max(1, Int((Double(diners) * factor + 0.5).rounded(.down)))
    }

    static func check(_ courses: [Course], diners: [Constraints.Diner] = [],
                      equipment: Equipment = Equipment(), makeAhead: String = "none") -> Check {
        var issues: [Issue] = []
        var facts: [Facts] = []
        for (i, course) in courses.enumerated() {
            let c = classify(course.recipe)
            facts.append(c)
            if !fitsSlot(course.slot.type, category: course.recipe.category, protein: c.protein) {
                let title = course.recipe.title.isEmpty ? "This dish" : course.recipe.title
                issues.append(Issue(code: "slot-fit", severity: .warn, index: i,
                                    message: "\(title) is not a \(course.slot.type) course."))
            }
        }
        var seen: [String: Int] = [:]
        for (i, c) in facts.enumerated() {
            guard let p = c.protein, !["egg", "cheese", "legume"].contains(p) else { continue }
            if let first = seen[p] {
                issues.append(Issue(code: "protein-repeat", severity: .warn, index: i,
                                    message: "\(p) again after course \(first + 1)."))
            } else {
                seen[p] = i
            }
        }
        if facts.count > 1 {
            for i in 1..<facts.count {
                if let t = facts[i].technique, t == facts[i - 1].technique {
                    issues.append(Issue(code: "technique-repeat", severity: .warn, index: i,
                                        message: "Two \(t) courses in a row."))
                }
            }
        }
        if !diners.isEmpty {
            for (i, course) in courses.enumerated() {
                // `steps` too: this passed ingredients alone, so a GF-ticked dish
                // that dredges the beef in flour scored a clean menu.
                let result = Constraints.evaluate(gf: course.recipe.gf,
                                                  ingredients: course.recipe.ingredients,
                                                  // This port's recipe model flattens
                                                  // steps to plain strings.
                                                  steps: course.recipe.steps.map { Step(text: $0) },
                                                  diners: diners)
                for issue in result.issues {
                    let who = issue.diners.joined(separator: ", ")
                    issues.append(Issue(code: "constraint", severity: Issue.Severity(rawValue: issue.severity.rawValue) ?? .warn,
                                        index: i,
                                        message: "\(issue.ingredient ?? "This course"): \(issue.reason) (\(who))."))
                }
            }
        }
        if facts.count > 1 {
            for i in 1..<facts.count where facts[i].heat == .oven && facts[i - 1].heat == .oven && equipment.ovens < 2 {
                issues.append(Issue(code: "oven-contention", severity: .warn, index: i,
                                    message: "Two oven courses in a row with one oven."))
            }
        }
        var run = 0
        for (i, c) in facts.enumerated() {
            run = c.heat == .hob ? run + 1 : 0
            if run > equipment.burners {
                issues.append(Issue(code: "hob-contention", severity: .warn, index: i,
                                    message: "More consecutive hob courses than burners (\(equipment.burners))."))
                run = 0
            }
        }
        let target = makeAheadTargets[makeAhead] ?? 0
        if !courses.isEmpty, target > 0 {
            let ratio = Double(facts.filter(\.makeAhead).count) / Double(courses.count)
            if ratio + 1e-9 < target {
                issues.append(Issue(code: "make-ahead", severity: .warn,
                                    message: "\(Int((ratio * 100).rounded()))% of the menu can be made ahead; you asked for \(makeAhead)."))
            }
        }
        let fails = issues.filter { $0.severity == .fail }.count
        let warns = issues.count - fails
        return Check(score: max(0, 100 - 40 * fails - 10 * warns), issues: issues, courses: facts)
    }
}
