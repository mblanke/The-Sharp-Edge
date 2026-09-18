import SwiftUI

@MainActor
final class RecipeListStore: ObservableObject {
    @Published var sections: [Grouping.CategorySection] = []
    @Published var allCards: [RecipeCard] = []
    @Published var isLoading = false
    @Published var error: String?

    func load(_ source: DataSource, gfOnly: Bool) async {
        isLoading = true
        error = nil
        do {
            let cards = try await source.listRecipes()
            allCards = cards
            applyFilter(gfOnly: gfOnly)
            SpotlightIndex.reindex(cards)
            // What Siri and the Shortcuts picker offer while the app is not running.
            // Unfiltered on purpose: the GF toggle is a view of the list, not a
            // statement that the other recipes are gone.
            RecentCards.write(cards, to: IntentContext.defaults)
        } catch {
            self.error = (error as? APIError)?.errorDescription ?? error.localizedDescription
        }
        isLoading = false
    }

    func applyFilter(gfOnly: Bool) {
        let filtered = gfOnly ? allCards.filter { $0.gf } : allCards
        sections = Grouping.byCategory(filtered)
    }
}
