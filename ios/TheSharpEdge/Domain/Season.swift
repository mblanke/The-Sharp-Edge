import Foundation

/// What is in season: a produce calendar the planner and the composer consult.
///
/// A literal port of `api/app/services/season.py`, pinned case-for-case by
/// `shared/fixtures/season.*.json` (CLAUDE.md §14). Northern temperate months, a
/// southern mirror six months out, and a tropical region where everything is always
/// in. Unknown produce is neither in nor out.
enum Season {

    static let regions = ["northern-temperate", "southern-temperate", "tropical"]
    static let defaultRegion = "northern-temperate"

    /// (term in normalised form, months 1–12 in season, northern temperate). Specific-first.
    static let calendar: [(String, [Int])] = [
        ("wild leek", [4, 5]), ("ramp", [4, 5]), ("fiddlehead", [5]), ("nettle", [4, 5]),
        ("garlic scape", [6, 7]), ("morel", [5, 6]), ("chanterelle", [8, 9, 10]),
        ("squash blossom", [6, 7, 8]), ("new potato", [6, 7]), ("sweet potato", [9, 10, 11, 12]),
        ("winter squash", [9, 10, 11, 12]), ("summer squash", [6, 7, 8, 9]),
        ("green bean", [7, 8, 9]), ("fava bean", [5, 6]), ("brussels sprout", [9, 10, 11, 12]),
        ("sweet corn", [7, 8, 9]), ("cherry tomato", [7, 8, 9, 10]),
        ("asparagus", [4, 5, 6]), ("rhubarb", [4, 5, 6]), ("pea", [5, 6, 7]), ("sorrel", [4, 5, 6]),
        ("radish", [4, 5, 6, 7, 8, 9, 10]), ("spinach", [4, 5, 6, 9, 10]), ("lettuce", [5, 6, 7, 8, 9, 10]),
        ("artichoke", [3, 4, 5, 9, 10]), ("strawberry", [5, 6, 7]), ("cherry", [6, 7]),
        ("apricot", [7]), ("raspberry", [7, 8]), ("blueberry", [7, 8]), ("currant", [7]),
        ("blackberry", [8, 9]), ("peach", [7, 8]), ("nectarine", [7, 8]), ("plum", [8, 9]),
        ("melon", [8, 9]), ("watermelon", [7, 8, 9]), ("corn", [7, 8, 9]),
        ("tomato", [7, 8, 9, 10]), ("cucumber", [6, 7, 8, 9]), ("zucchini", [6, 7, 8, 9]),
        ("eggplant", [7, 8, 9]), ("pepper", [7, 8, 9, 10]), ("basil", [6, 7, 8, 9]),
        ("beet", [7, 8, 9, 10, 11]), ("carrot", [7, 8, 9, 10, 11]), ("potato", [7, 8, 9, 10, 11, 12]),
        ("cauliflower", [6, 7, 8, 9, 10, 11]), ("broccoli", [6, 7, 8, 9, 10, 11]),
        ("fennel", [9, 10, 11]), ("fig", [8, 9, 10]), ("grape", [9, 10]), ("apple", [8, 9, 10, 11]),
        ("pear", [9, 10, 11]), ("quince", [10, 11]), ("cranberry", [9, 10, 11]),
        ("pumpkin", [9, 10, 11]), ("butternut", [9, 10, 11, 12]), ("squash", [9, 10, 11, 12]),
        ("kale", [9, 10, 11, 12]), ("cabbage", [9, 10, 11, 12, 1, 2]), ("leek", [9, 10, 11, 12, 1, 2, 3]),
        ("parsnip", [10, 11, 12, 1, 2, 3]), ("celeriac", [10, 11, 12, 1, 2, 3]), ("turnip", [9, 10, 11, 12]),
        ("persimmon", [10, 11, 12]), ("pomegranate", [10, 11, 12, 1]), ("chestnut", [10, 11, 12]),
        ("hazelnut", [9, 10]), ("maple syrup", [3, 4]), ("oyster", [9, 10, 11, 12, 1, 2, 3, 4]),
        ("mussel", [9, 10, 11, 12, 1, 2, 3, 4]), ("mackerel", [5, 6, 7, 8, 9]), ("wild salmon", [6, 7, 8, 9]),
        ("halibut", [3, 4, 5, 6, 7, 8, 9, 10, 11]), ("lamb", [4, 5, 6]), ("game", [10, 11, 12, 1]),
        ("venison", [10, 11, 12, 1]),
    ]

    struct Score: Equatable {
        var inSeason: Int
        var out: Int
        var unknown: Int
        var outNames: [String]
    }

    private static func shift(_ months: [Int], by: Int) -> [Int] {
        months.map { (($0 - 1 + by) % 12) + 1 }.sorted()
    }

    /// The months a table term is in season in a region; nil for an unknown term.
    static func monthsFor(_ term: String, region: String = defaultRegion) -> [Int]? {
        for (t, months) in calendar where t == term {
            if region == "tropical" { return Array(1...12) }
            if region == "southern-temperate" { return shift(months, by: 6) }
            return months
        }
        return nil
    }

    /// The merge key drops one trailing "s", so "tomatoes" is "tomatoe" and
    /// "strawberries" is "strawberrie"; put the last word back into a form the
    /// calendar lists.
    private static func repair(_ key: String) -> String {
        var words = key.split(separator: " ").map(String.init)
        guard var last = words.last else { return key }
        if last.count > 3, last.hasSuffix("ie") {
            last = String(last.dropLast(2)) + "y"
        } else if last.hasSuffix("oe") {
            last = String(last.dropLast())
        } else if last.hasSuffix("she") || last.hasSuffix("che") {
            last = String(last.dropLast())
        }
        words[words.count - 1] = last
        return words.joined(separator: " ")
    }

    /// The first table term found in an ingredient name, or nil.
    static func term(for name: String) -> String? {
        let key = repair(ShoppingMerge.normaliseName(name))
        if key.isEmpty { return nil }
        for (t, _) in calendar where Density.hasTerm(key, t) { return t }
        return nil
    }

    /// true/false for known produce, nil for anything the calendar does not know.
    static func inSeason(_ name: String, month: Int, region: String = defaultRegion) -> Bool? {
        guard let t = term(for: name), (1...12).contains(month) else { return nil }
        return (monthsFor(t, region: region) ?? []).contains(month)
    }

    static func score(_ ingredients: [Ingredient], month: Int, region: String = defaultRegion) -> Score {
        var s = Score(inSeason: 0, out: 0, unknown: 0, outNames: [])
        for ing in ingredients {
            switch inSeason(ing.name, month: month, region: region) {
            case nil: s.unknown += 1
            case true?: s.inSeason += 1
            case false?: s.out += 1; s.outNames.append(ing.name)
            }
        }
        return s
    }

    /// Table terms in season this month, in table order.
    static func whatsGood(month: Int, region: String = defaultRegion) -> [String] {
        guard (1...12).contains(month) else { return [] }
        return calendar.map(\.0).filter { (monthsFor($0, region: region) ?? []).contains(month) }
    }
}
