import Foundation

/// Who is eating, and whether a recipe is safe for them.
///
/// A literal port of `api/app/services/constraints.py`, pinned case-for-case by
/// `shared/fixtures/constraints.evaluate.json` (CLAUDE.md §14). Celiac reuses
/// `GlutenAudit`; the other constraints are word tables on the shopping merge key,
/// clearing terms first ("coconut milk" is not dairy, "oyster mushroom" is not
/// shellfish).
enum Constraints {

    static let all: [String] = [
        "celiac", "vegetarian", "vegan", "nut_free", "dairy_free",
        "egg_free", "shellfish_free", "pork_free", "alcohol_free",
    ]

    static let labels: [String: String] = [
        "celiac": "Celiac",
        "vegetarian": "Vegetarian",
        "vegan": "Vegan",
        "nut_free": "Nut-free",
        "dairy_free": "Dairy-free",
        "egg_free": "Egg-free",
        "shellfish_free": "Shellfish-free",
        "pork_free": "Pork-free",
        "alcohol_free": "Alcohol-free",
    ]

    static let meatTerms = [
        "beef", "steak", "veal", "lamb", "mutton", "pork", "bacon", "ham", "prosciutto",
        "pancetta", "chorizo", "salami", "sausage", "pepperoni", "chicken", "turkey", "duck",
        "goose", "venison", "rabbit", "mince", "lard", "gelatin", "gelatine", "bone broth",
        "anchovy", "anchovie", "fish sauce", "oyster sauce", "worcestershire", "fish",
        "salmon", "tuna", "cod", "trout", "halibut", "haddock", "sardine", "mackerel",
        "shrimp", "prawn", "crab", "lobster", "clam", "mussel", "oyster", "scallop", "squid",
        "octopus", "calamari",
    ]
    static let vegCleared = [
        "vegan", "vegetarian", "plant based", "veggie", "meat free", "meatless",
        "oyster mushroom", "king oyster mushroom", "crab apple",
    ]
    static let dairyTerms = [
        "milk", "butter", "cream", "cheese", "yogurt", "yoghurt", "buttermilk", "ghee", "whey",
        "parmesan", "parmigiano", "cheddar", "mozzarella", "feta", "ricotta", "mascarpone",
        "creme fraiche", "gruyere", "gouda", "brie", "paneer", "kefir", "custard", "ice cream",
        "condensed milk",
    ]
    static let dairyCleared = [
        "coconut milk", "almond milk", "oat milk", "soy milk", "rice milk", "cashew milk",
        "nut milk", "coconut cream", "cashew cream", "cocoa butter", "peanut butter",
        "almond butter", "cashew butter", "apple butter", "vegan butter", "vegan cheese",
        "dairy free", "coconut yogurt", "soy yogurt",
        // Named after a dairy thing without being one. Without these the app tells a
        // vegan that cream of tartar is dairy, which teaches cooks to ignore warnings.
        "cream of tartar", "sunflower seed butter", "seed butter", "plant based butter",
        "tofu ricotta", "vegan ricotta", "cashew ricotta", "shea butter", "body butter",
        "vegan sour cream", "coconut butter",
    ]
    static let eggTerms = ["egg", "mayonnaise", "mayo", "meringue", "aioli", "custard"]
    static let eggCleared = [
        "egg free", "vegan mayonnaise", "vegan mayo",
        // The standard egg replacers are named after the egg they replace.
        "flax egg", "chia egg", "egg replacer", "egg substitute", "vegan egg",
    ]
    static let nutTerms = [
        "almond", "walnut", "pecan", "cashew", "pistachio", "hazelnut", "macadamia", "pine nut",
        "peanut", "nut", "nuts", "marzipan", "praline", "nutella", "brazil nut", "frangipane",
    ]
    static let nutCleared = ["nut free"]
    static let shellfishTerms = [
        "shrimp", "prawn", "crab", "lobster", "clam", "mussel", "oyster", "scallop", "crayfish",
        "crawfish", "langoustine", "squid", "calamari", "octopus", "surimi", "imitation crab",
        "shrimp paste",
    ]
    static let shellfishCleared = ["oyster mushroom", "king oyster mushroom", "crab apple", "oyster plant"]
    static let porkTerms = [
        "pork", "bacon", "ham", "prosciutto", "pancetta", "chorizo", "salami", "lard", "sausage",
        "speck", "guanciale", "lardon", "pepperoni", "mortadella", "spam",
    ]
    static let porkCleared = [
        "turkey bacon", "chicken sausage", "beef sausage", "vegan sausage", "veggie sausage",
        "turkey ham", "lamb sausage",
    ]
    static let alcoholTerms = [
        "wine", "beer", "bourbon", "whisky", "whiskey", "tequila", "rum", "vodka", "gin", "brandy",
        "cognac", "sherry", "port", "vermouth", "sake", "mirin", "kirsch", "marsala", "liqueur",
        "lager", "stout", "ale", "cider", "champagne", "prosecco", "grappa", "calvados", "amaretto",
        "cointreau", "triple sec", "madeira", "armagnac", "pastis", "ouzo", "absinthe",
    ]
    static let alcoholCleared = ["vinegar", "ginger ale", "ginger beer", "root beer", "non alcoholic", "alcohol free"]
    static let veganTerms = meatTerms + dairyTerms + eggTerms + ["honey", "beeswax"]
    static let veganCleared = vegCleared + dairyCleared + eggCleared

    /// constraint → (flagging terms, clearing terms, reason)
    static let rules: [String: (terms: [String], cleared: [String], reason: String)] = [
        "vegetarian": (meatTerms, vegCleared, "meat or fish"),
        "vegan": (veganTerms, veganCleared, "animal product"),
        "nut_free": (nutTerms, nutCleared, "tree nut or peanut"),
        "dairy_free": (dairyTerms, dairyCleared, "dairy"),
        "egg_free": (eggTerms, eggCleared, "egg"),
        "shellfish_free": (shellfishTerms, shellfishCleared, "shellfish"),
        "pork_free": (porkTerms, porkCleared, "pork"),
        "alcohol_free": (alcoholTerms, alcoholCleared, "alcohol"),
    ]

    static let notMarkedGF = "not marked gluten-free"
    /// A GF-ticked recipe with nothing scannable got the same `ok` as one where the
    /// rules ran over eleven rows. Zero rows checked is not a scan; it is a doubt (§1).
    static let nothingToCheck = "nothing to check yet"

    /// A recipe marked gluten-free that still names a risky ingredient is not a doubt, it is an instruction: the dish is gluten-free with the GF version of that one thing, and the rule's reason names which.
    /// Scoring it the same as "nobody ticked the box on this clean recipe" told a celiac the same thing about two states needing opposite actions.
    static let swapRequired = "swap"

    struct Issue: Equatable {
        /// `fail` cannot be served as written · `swap` can, with the gluten-free
        /// version of the named ingredient · `warn` is a doubt, not an instruction.
        enum Severity: String { case fail, swap, warn }
        var constraint: String
        var ingredient: String?
        var term: String?
        var reason: String
        var severity: Severity
        var diners: [String] = []
    }

    enum Verdict: String { case ok, warn, swap, fail }

    struct Result: Equatable {
        var verdict: Verdict
        var issues: [Issue]
    }

    struct Diner {
        var name: String
        var constraints: [String]
    }

    private static func wanted(_ constraints: [String]) -> [String] {
        var out: [String] = []
        for c in constraints where all.contains(c) && !out.contains(c) { out.append(c) }
        return out
    }

    /// Constraints are checked in the order given (unknown ones ignored); issues are in
    /// constraint order, then ingredient order.
    /// The method counts. This read the ingredient rows alone, so a dish that dredges
    /// the beef in flour answered "ok" for a celiac (CLAUDE.md §1).
    static func evaluate(gf: Bool, ingredients: [Ingredient], steps: [Step] = [],
                         constraints: [String]) -> Result {
        var issues: [Issue] = []
        for c in wanted(constraints) {
            if c == "celiac" {
                let severity: Issue.Severity = gf ? .swap : .fail
                let risks = GlutenAudit.scan(ingredients)
                for r in risks {
                    issues.append(Issue(constraint: "celiac", ingredient: r.ingredient, term: r.term,
                                        reason: r.why, severity: severity))
                }
                // Named by the step it is in: there is no ingredient row to point at.
                let method = GlutenAudit.scanSteps(steps)
                for r in method {
                    issues.append(Issue(constraint: "celiac", ingredient: "step \(r.step + 1)",
                                        term: r.term, reason: r.why, severity: severity))
                }
                if !gf, risks.isEmpty, method.isEmpty {
                    issues.append(Issue(constraint: "celiac", reason: notMarkedGF, severity: .warn))
                }
                let rows = ingredients.filter { !GlutenAudit.blank($0.name) }.count
                let lines = steps.filter { !GlutenAudit.blank($0.text) }.count
                if gf, rows == 0, lines == 0 {
                    issues.append(Issue(constraint: "celiac", reason: nothingToCheck, severity: .warn))
                }
                continue
            }
            guard let rule = rules[c] else { continue }
            for ing in ingredients {
                let key = ShoppingMerge.normaliseName(ing.name)
                if key.isEmpty || rule.cleared.contains(where: { Density.hasTerm(key, $0) }) { continue }
                if let hit = rule.terms.first(where: { Density.hasTerm(key, $0) }) {
                    issues.append(Issue(constraint: c, ingredient: ing.name, term: hit,
                                        reason: rule.reason, severity: .fail))
                }
            }
        }
        // Loudest wins: fail > swap > warn > ok.
        let verdict: Verdict = issues.contains { $0.severity == .fail } ? .fail
            : issues.contains { $0.severity == .swap } ? .swap
            : (issues.isEmpty ? .ok : .warn)
        return Result(verdict: verdict, issues: issues)
    }

    /// `evaluate` over the union of the diners' constraints, each issue naming the
    /// diners it concerns.
    static func evaluate(gf: Bool, ingredients: [Ingredient], steps: [Step] = [],
                         diners: [Diner]) -> Result {
        var union: [String] = []
        var who: [String: [String]] = [:]
        for d in diners {
            for c in d.constraints where all.contains(c) {
                if !union.contains(c) { union.append(c) }
                who[c, default: []].append(d.name)
            }
        }
        var result = evaluate(gf: gf, ingredients: ingredients, steps: steps, constraints: union)
        for i in result.issues.indices { result.issues[i].diners = who[result.issues[i].constraint] ?? [] }
        return result
    }
}
