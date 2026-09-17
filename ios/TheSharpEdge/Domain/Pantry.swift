import Foundation

/// What can I make? Ranking recipes by what the pantry is missing.
///
/// A literal port of `api/app/services/pantry.py`, pinned case-for-case by
/// `shared/fixtures/pantry.*.json` (CLAUDE.md §14). Matching uses the shopping list's
/// merge key, so "Yellow Onions" in the pantry covers "yellow onion, diced" in a recipe
/// exactly the way two recipes' onions merge onto one shopping line. To-taste
/// ingredients (amount 0) are assumed on hand, as the list already assumes.
enum Pantry {

    /// The key a pantry item is stored and matched under.
    static func key(_ name: String) -> String { ShoppingMerge.normaliseName(name) }

    static func keys(_ names: [String]) -> Set<String> {
        Set(names.map(key).filter { !$0.isEmpty })
    }

    /// Keys of the measured ingredients the pantry does not cover, in recipe order,
    /// each listed once.
    static func missingIngredients(_ ingredients: [Ingredient], pantry: [String]) -> [String] {
        let have = keys(pantry)
        var out: [String] = []
        var seen = Set<String>()
        for ing in ingredients where ing.amount != 0 {
            let k = key(ing.name)
            if k.isEmpty || have.contains(k) || seen.contains(k) { continue }
            seen.insert(k)
            out.append(k)
        }
        return out
    }

    struct Candidate {
        var slug: String
        var title: String
        var noscale: Bool = false
        var ingredients: [Ingredient]
    }

    struct Ranked: Equatable {
        var slug: String
        var missing: Int
        var missingNames: [String]
    }

    /// Recipes ordered by how few ingredients they are missing, then by title, then
    /// slug. Reference cards (`noscale`) are not meals and are left out.
    static func rank(_ recipes: [Candidate], pantry: [String], maxMissing: Int? = nil) -> [Ranked] {
        var rows: [(key: (Int, String, String), row: Ranked)] = []
        for r in recipes where !r.noscale {
            let missing = missingIngredients(r.ingredients, pantry: pantry)
            if let cap = maxMissing, missing.count > cap { continue }
            rows.append(((missing.count, r.title.lowercased(), r.slug),
                         Ranked(slug: r.slug, missing: missing.count, missingNames: missing)))
        }
        rows.sort { a, b in
            if a.key.0 != b.key.0 { return a.key.0 < b.key.0 }
            if a.key.1 != b.key.1 { return a.key.1 < b.key.1 }
            return a.key.2 < b.key.2
        }
        return rows.map(\.row)
    }
}
