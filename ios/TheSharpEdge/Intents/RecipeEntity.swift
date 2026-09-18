import AppIntents

/// A recipe, as Siri and Shortcuts see it. The id is the slug — the same permanent
/// identifier the printed QR codes carry (CLAUDE.md §5), so a shortcut somebody built
/// a year ago still opens the right dish.
struct RecipeEntity: AppEntity {
    var id: String
    var title: String
    var category: String

    init(id: String, title: String, category: String) {
        self.id = id
        self.title = title
        self.category = category
    }

    init(_ card: RecipeCard) {
        self.init(id: card.slug, title: card.title, category: card.category)
    }

    init(_ card: RecentCard) {
        self.init(id: card.slug, title: card.title, category: card.category)
    }

    static var typeDisplayRepresentation: TypeDisplayRepresentation { "Recipe" }

    var displayRepresentation: DisplayRepresentation {
        DisplayRepresentation(title: "\(title)", subtitle: "\(category)")
    }

    static var defaultQuery = RecipeQuery()
}

/// Finds recipes by id and by what someone said.
///
/// An `EntityStringQuery` is what lets "add the goulash to my list" resolve without a
/// picker. Matching is on the title and the category, folded the way the rest of the
/// app folds text, so "creme" finds "Crème" and a spoken French title matches.
struct RecipeQuery: EntityStringQuery {

    func entities(for identifiers: [String]) async throws -> [RecipeEntity] {
        let wanted = Set(identifiers)
        let found = await Self.cards().filter { wanted.contains($0.id) }
        // A slug the notebook no longer lists (archived, or a different mode) still
        // resolves from the cache rather than silently dropping out of a shortcut.
        let missing = wanted.subtracting(found.map(\.id))
        let cached = await MainActor.run { RecentCards.read(from: IntentContext.defaults) }
        return found + cached.filter { missing.contains($0.slug) }.map(RecipeEntity.init)
    }

    func entities(matching string: String) async throws -> [RecipeEntity] {
        let needle = TextFold.fold(string)
        guard !needle.isEmpty else { return await Self.cards() }
        return await Self.cards().filter {
            TextFold.fold($0.title).contains(needle) || TextFold.fold($0.category).contains(needle)
        }
    }

    /// The Shortcuts picker, and the names a phrase can be matched against. Served
    /// from the cache: this is asked for while the app is not running.
    func suggestedEntities() async throws -> [RecipeEntity] {
        let cached = await MainActor.run { RecentCards.read(from: IntentContext.defaults) }
        if !cached.isEmpty { return cached.map(RecipeEntity.init) }
        return await Self.cards()
    }

    /// The notebook the app is showing, or the cache when it cannot be reached — a
    /// failed lookup answers with what it knows rather than throwing at Siri.
    static func cards() async -> [RecipeEntity] {
        let source = await MainActor.run { IntentContext.dataSource }
        if let cards = try? await source.listRecipes(), !cards.isEmpty {
            return cards.map(RecipeEntity.init)
        }
        return await MainActor.run { RecentCards.read(from: IntentContext.defaults) }
            .map(RecipeEntity.init)
    }
}
