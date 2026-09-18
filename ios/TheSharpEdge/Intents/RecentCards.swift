import Foundation

/// The recipe list as Siri and Shortcuts last saw it.
///
/// `RecipeQuery.suggestedEntities` is asked for names while the app is not running —
/// building the Shortcuts picker, or matching a phrase — and in server mode that
/// would mean a network request from a process with a fraction of a second to
/// answer. `RecipeListStore` caches every list load here instead, so the picker is
/// instant and works on a train; the live query is still what runs when a phrase
/// names something this cache has never heard of.
///
/// Titles and categories only, like the Spotlight index: the list can include
/// recipes drafted from copyrighted books (CLAUDE.md §1).
struct RecentCard: Codable, Equatable {
    var slug: String
    var title: String
    var category: String
}

enum RecentCards {
    static let key = "sharpedge.recentCards"
    /// Enough for the picker and any phrase worth matching; the whole notebook is a
    /// few dozen, and a runaway list in a defaults suite helps nobody.
    static let limit = 200

    static func write(_ cards: [RecipeCard], to defaults: UserDefaults) {
        let recent = cards.prefix(limit).map {
            RecentCard(slug: $0.slug, title: $0.title, category: $0.category)
        }
        guard let data = try? JSONEncoder().encode(recent) else { return }
        defaults.set(data, forKey: key)
    }

    /// Empty when nothing has been cached yet, never an error: an empty picker is a
    /// picker, and the live query still answers.
    static func read(from defaults: UserDefaults) -> [RecentCard] {
        guard let data = defaults.data(forKey: key),
              let list = try? JSONDecoder().decode([RecentCard].self, from: data) else { return [] }
        return list
    }
}
