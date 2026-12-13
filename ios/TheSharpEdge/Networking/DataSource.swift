import Foundation

/// Abstracts recipe/library/ask access so screens work identically against the live
/// backend or bundled sample fixtures.
protocol DataSource: AnyObject {
    func listRecipes() async throws -> [RecipeCard]
    func recipe(_ slug: String) async throws -> RecipeFull
    func versions(_ slug: String) async throws -> [VersionSummary]
    /// Full body of one past version — /versions carries metadata only.
    func version(_ slug: String, _ n: Int) async throws -> VersionOut
    /// Brings a past version back as a NEW version, so the restore is itself undoable.
    func restoreVersion(_ slug: String, _ n: Int) async throws -> RecipeFull
    func scale(_ slug: String, target: Int) async throws -> ScaleResponse
    func updateRecipe(_ slug: String, _ body: RecipeUpdate) async throws -> RecipeFull
    func createRecipe(_ body: RecipeCreate) async throws -> RecipeFull

    // Deterministic text→structure helpers, shared with web so both clients behave
    // identically. Unauthenticated; no model in the loop.
    func parseIngredients(_ lines: [String], lang: CaptureLanguage) async throws -> [Ingredient]
    /// A photo of the cook's own page → structured draft, read by the local vision
    /// model on the server. Server mode only; local/sample throw `.localOnly`.
    func parsePhoto(_ jpeg: Data) async throws -> PhotoDraft
    // Batch import (slice 5): many links or photographed pages land as drafts on the
    // server, each reviewed before it goes live. Server mode only.
    /// The review queue, each card with its hidden-gluten count.
    func drafts() async throws -> [RecipeCard]
    func importLinks(_ urls: [String]) async throws -> BatchResult
    func importPhotos(_ jpegs: [Data]) async throws -> BatchResult
    func parsePassage(_ req: PassageDraftRequest) async throws -> PassageDraft
    /// Pasted recipe text → structured draft. Server mode only; local/sample throw `.localOnly`.
    func parseText(_ req: TextDraftRequest) async throws -> PassageDraft
    /// A recipe's words in another language. Server mode only.
    func translate(_ body: TranslateRequest) async throws -> TranslateResponse
    /// A cached translation of a saved recipe, if one exists. Reading needs no token.
    func translation(_ slug: String, lang: String) async throws -> RecipeTranslation
    /// Make one and keep it, so later reads are instant.
    func makeTranslation(_ slug: String, lang: String) async throws -> RecipeTranslation
    func slug(for title: String) async throws -> SlugResponse
    func category(for spoken: String, lang: CaptureLanguage) async throws -> String?

    // Shopping list. Reads need no token so it opens on a phone in a shop;
    // writes need one, like every other write route.
    func shoppingList() async throws -> [ShoppingItem]
    func shoppingText() async throws -> String
    func addToShopping(_ slug: String, targetYield: Int?) async throws -> [ShoppingItem]
    func setShoppingChecked(_ id: UUID, _ checked: Bool) async throws -> ShoppingItem
    func removeShoppingItem(_ id: UUID) async throws
    func removeShoppingItems(_ ids: [UUID]) async throws
    func clearShopping(checkedOnly: Bool) async throws

    // Meal plan. A week is keyed by its Monday (YYYY-MM-DD); nil = this week.
    func weekPlan(_ week: String?) async throws -> WeekPlan
    func planUpsert(_ entry: PlanEntryCreate) async throws -> WeekPlan
    func planRemove(_ id: UUID) async throws -> WeekPlan
    /// Push every planned recipe at its scale into the running shopping list.
    func planPushToShopping(week: String) async throws -> [ShoppingItem]

    /// `fast`: hybrid order with no rerank, ~10x quicker; the full search replaces it.
    func search(_ q: String, topK: Int, book: String?, fast: Bool) async throws -> [ChunkOut]

    // MARK: The kitchen (slice 4) — who eats, what is in the house, the gear it owns.
    // Each list comes back without removed rows; `id: nil` creates, an id updates.
    func diners() async throws -> [Diner]
    func saveDiner(id: UUID?, _ body: DinerIn) async throws -> Diner
    func deleteDiner(_ id: UUID) async throws
    func pantry() async throws -> [PantryItem]
    /// Returns the whole pantry, as the server does.
    func pantryAdd(_ names: [String]) async throws -> [PantryItem]
    func pantryRemove(_ key: String) async throws
    func gear() async throws -> [Gear]
    func saveGear(id: UUID?, _ body: GearIn) async throws -> Gear
    func deleteGear(_ id: UUID) async throws
    /// Recipes in "what can I make" order: fewest missing ingredients first.
    func whatCanIMake() async throws -> [PantryMatch]
    /// One page of a source book as PDF bytes. Fetched rather than linked because the
    /// route needs the bearer token — it returns actual book content (CLAUDE.md §1).
    func sourcePage(path: String, page: Int) async throws -> Data
    func libraryStatus() async throws -> LibraryStatus
    func conversations() async throws -> [ConversationSummary]
    func conversation(_ id: UUID) async throws -> ConversationFull
    func ask(_ req: AskRequest) -> AsyncThrowingStream<SSEEvent, Error>

    func health() async throws -> Bool
    func qrURL(_ slug: String) -> URL?
}
