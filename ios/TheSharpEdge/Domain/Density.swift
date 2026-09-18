import Foundation

/// Weight from volume, baker's percentages, and pan scaling.
///
/// A literal port of `api/app/services/density.py`, pinned case-for-case by
/// `shared/fixtures/density.*.json` (CLAUDE.md §14). Ingredient matching reuses the
/// shopping merge key (`ShoppingMerge.normaliseName`); a table term matches when its
/// words appear contiguously in that key, so "olive oil" is found before "oil".
/// Rounding is half-up so the three ports agree to the digit.
enum Density {

    /// g per ml, by term in normalised form. Specific terms come before general ones.
    static let densityTable: [(String, Double)] = [
        ("brown sugar", 0.85), ("icing sugar", 0.56), ("powdered sugar", 0.56), ("caster sugar", 0.85),
        ("sugar", 0.85),
        ("bread flour", 0.55), ("whole wheat flour", 0.55), ("almond flour", 0.4), ("rice flour", 0.6),
        ("cornstarch", 0.55), ("corn starch", 0.55), ("cornmeal", 0.65), ("flour", 0.53),
        ("cocoa", 0.5), ("rolled oat", 0.4), ("oats", 0.4), ("oat", 0.4),
        ("peanut butter", 1.05), ("butter", 0.96),
        ("olive oil", 0.92), ("vegetable oil", 0.92), ("canola oil", 0.92), ("sesame oil", 0.92),
        ("coconut oil", 0.92), ("oil", 0.92),
        ("honey", 1.42), ("maple syrup", 1.33), ("molasses", 1.4), ("golden syrup", 1.4),
        ("heavy cream", 1.0), ("sour cream", 1.0), ("creme fraiche", 1.0), ("cream", 1.0), ("buttermilk", 1.03),
        ("coconut milk", 0.97), ("milk", 1.03), ("yogurt", 1.03), ("yoghurt", 1.03),
        ("water", 1.0), ("stock", 1.0), ("broth", 1.0), ("wine", 0.99), ("beer", 1.0),
        ("vinegar", 1.0), ("soy sauce", 1.2), ("tamari", 1.2), ("fish sauce", 1.2),
        ("worcestershire", 1.1), ("juice", 1.04),
        ("rice", 0.8), ("lentil", 0.85), ("chickpea", 0.75), ("quinoa", 0.75), ("couscous", 0.7),
        ("kosher salt", 0.7), ("flaky salt", 0.5), ("sea salt", 1.1), ("salt", 1.2),
        ("baking soda", 0.9), ("baking powder", 0.9), ("yeast", 0.75),
        ("paprika", 0.45), ("cumin", 0.5), ("cinnamon", 0.5), ("black pepper", 0.5), ("pepper", 0.5),
        ("chili powder", 0.45), ("garlic powder", 0.6), ("onion powder", 0.6), ("curry powder", 0.5),
        ("breadcrumb", 0.4), ("panko", 0.25),
        ("chocolate chip", 0.65), ("chocolate", 0.65),
        ("almond", 0.6), ("walnut", 0.55), ("pecan", 0.5), ("cashew", 0.6), ("peanut", 0.65),
        ("raisin", 0.7), ("tomato paste", 1.1), ("ketchup", 1.15), ("mayonnaise", 0.95),
        ("mustard", 1.05), ("jam", 1.3),
    ]

    /// g per piece for countables (unit ""), by term in normalised form.
    static let pieceWeights: [(String, Double)] = [
        ("egg white", 30), ("egg yolk", 18), ("egg", 50),
        ("garlic clove", 5), ("clove of garlic", 5), ("cloves of garlic", 5), ("clove garlic", 5),
        ("shallot", 30), ("red onion", 150), ("onion", 150),
        ("carrot", 70), ("sweet potato", 200), ("potato", 170),
        ("cherry tomato", 15), ("tomato", 120),
        ("lemon", 100), ("lime", 60), ("orange", 180), ("apple", 180),
        ("mango", 300), ("mangoe", 300), ("banana", 120), ("avocado", 170),
        ("jalapeno", 15), ("bell pepper", 150), ("cucumber", 300), ("zucchini", 200),
        ("chicken breast", 180), ("chicken thigh", 120), ("salmon fillet", 180),
        ("bay leaf", 0.2), ("bay leave", 0.2), ("cinnamon stick", 3),
        ("scallion", 15), ("green onion", 15), ("spring onion", 15),
        ("celery stalk", 40), ("celery rib", 40), ("celery", 40), ("leek", 200),
        ("corn tortilla", 30), ("tortilla", 45), ("slice of bread", 30), ("slice bread", 30),
    ]

    /// Terms that count toward hydration in a baker's formula.
    static let liquidTerms = ["water", "milk", "buttermilk", "beer", "juice", "stock", "broth"]

    struct Pan: Equatable {
        enum Shape: String { case round, square, rectangle }
        var shape: Shape
        var diameterCm: Double = 0
        var sideCm: Double = 0
        var widthCm: Double = 0
        var lengthCm: Double = 0
    }

    struct FormulaRow: Equatable {
        var name: String
        var grams: Double?
        var percent: Double?
    }

    struct Formula: Equatable {
        var flourG: Double
        var hydration: Double
        var rows: [FormulaRow]
    }

    private static func roundHalfUp(_ x: Double, places: Int) -> Double {
        let f = pow(10.0, Double(places))
        return (x * f + 0.5).rounded(.down) / f
    }

    static func hasTerm(_ key: String, _ term: String) -> Bool {
        let words = key.split(separator: " ").map(String.init)
        let tw = term.split(separator: " ").map(String.init)
        if tw.isEmpty || tw.count > words.count { return false }
        for i in 0...(words.count - tw.count) where Array(words[i..<(i + tw.count)]) == tw {
            return true
        }
        return false
    }

    private static func lookup(_ table: [(String, Double)], _ name: String) -> Double? {
        let key = ShoppingMerge.normaliseName(name)
        for (term, value) in table where hasTerm(key, term) { return value }
        return nil
    }

    /// g per ml for an ingredient, or nil when the table does not know it.
    static func densityFor(_ name: String) -> Double? { lookup(densityTable, name) }

    /// g per piece for a countable ingredient, or nil.
    static func pieceWeight(_ name: String) -> Double? { lookup(pieceWeights, name) }

    /// The weight of `amount unit name`, or nil when it cannot be known.
    static func toGrams(_ amount: Double, unit: String, name: String) -> Double? {
        // "Cannot be known" is already this function's answer, and every caller handles it.
        guard amount.isFinite, amount >= 0 else { return nil }
        if amount == 0 { return 0 }
        if unit == "g" { return amount }
        if let g = ScalingEngine.toG[unit] { return amount * g }
        if unit == "ml" || ScalingEngine.toMl[unit] != nil {
            guard let d = densityFor(name) else { return nil }
            let ml = unit == "ml" ? amount : amount * (ScalingEngine.toMl[unit] ?? 0)
            return ml * d
        }
        if unit.isEmpty {
            guard let w = pieceWeight(name) else { return nil }
            return amount * w
        }
        return nil
    }

    /// `toGrams` rendered the way every quantity in the app is rendered.
    static func gramsDisplay(_ amount: Double, unit: String, name: String) -> String? {
        guard let g = toGrams(amount, unit: unit, name: name) else { return nil }
        return ScalingEngine.formatAmount(g, unit: "g")
    }

    /// Every ingredient as a percentage of the flour, plus hydration. Nil when there is
    /// no flour or a flour weight cannot be known.
    static func bakersPercent(_ ingredients: [Ingredient]) -> Formula? {
        var rows: [(name: String, key: String, g: Double?)] = []
        var flourG = 0.0
        var sawFlour = false
        for ing in ingredients {
            let g = toGrams(ing.amount, unit: ing.unit, name: ing.name)
            let key = ShoppingMerge.normaliseName(ing.name)
            if hasTerm(key, "flour") {
                sawFlour = true
                guard let g else { return nil }
                flourG += g
            }
            rows.append((ing.name, key, g))
        }
        if !sawFlour || flourG <= 0 { return nil }
        var liquid = 0.0
        var out: [FormulaRow] = []
        for row in rows {
            let percent = row.g.map { roundHalfUp($0 / flourG * 100, places: 1) }
            if let g = row.g, liquidTerms.contains(where: { hasTerm(row.key, $0) }) { liquid += g }
            out.append(FormulaRow(name: row.name, grams: row.g.map { roundHalfUp($0, places: 1) }, percent: percent))
        }
        return Formula(flourG: roundHalfUp(flourG, places: 1),
                       hydration: roundHalfUp(liquid / flourG * 100, places: 1),
                       rows: out)
    }

    /// Area of a tin in cm².
    static func panArea(_ pan: Pan) -> Double {
        switch pan.shape {
        case .round:
            let r = pan.diameterCm / 2
            return Double.pi * r * r
        case .square:
            return pan.sideCm * pan.sideCm
        case .rectangle:
            return pan.widthCm * pan.lengthCm
        }
    }

    /// Multiply a recipe by this to move it from one tin to another (area ratio, 2 dp).
    static func panFactor(from: Pan, to: Pan) -> Double {
        roundHalfUp(panArea(to) / panArea(from), places: 2)
    }
}
