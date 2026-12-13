import Foundation

/// A `DataSource` backed entirely by this device.
///
/// The fourth implementation of the protocol, alongside `APIClient`, `CachingDataSource`
/// and `SampleDataSource` — which is the point: hosting a notebook on the device is a
/// new backend, not a new architecture.
///
/// The premise is that recipes are tiny. The owner's whole corpus is about 51 KB, so
/// handing the app to somebody else does not need accounts on a shared server, an
/// `owner_id` on every row, or per-tenant slugs fighting the printed QR contract. It
/// needs a JSON directory.
///
/// It also settles the hardest constraint by topology rather than by code: a guest's
/// iPad has no route to the owner's cookbook corpus, because that corpus lives in the
/// owner's Qdrant behind the owner's tailnet. CLAUDE.md §1 says the private tier never
/// leaves the local deployment; here it cannot.
///
/// Everything a cook needs works: recipes, versions, scaling, cook mode, the shopping
/// list with aisle grouping, and dictation — all through the same fixture-pinned Domain
/// code the server mirrors. What does not work is the Library and Ask, which need that
/// corpus. Those throw `.localOnly`; the UI hides them entirely.
final class LocalDataSource: DataSource {

    private let store: LocalStore

    init(store: LocalStore = .shared) {
        self.store = store
        Task { await store.info() }     // stamp the notebook on first use
    }

    // MARK: - Recipes

    func listRecipes() async throws -> [RecipeCard] {
        await store.cards()
    }

    func recipe(_ slug: String) async throws -> RecipeFull {
        guard let full = try await store.recipe(slug).full else { throw APIError.notFound }
        return full
    }

    func versions(_ slug: String) async throws -> [VersionSummary] {
        // Newest first, matching the server's ordering.
        try await store.recipe(slug).versions
            .sorted { $0.version > $1.version }
            .map { VersionSummary(id: $0.id, version: $0.version, label: $0.label,
                                  isCurrent: $0.isCurrent, createdAt: $0.createdAt) }
    }

    func version(_ slug: String, _ n: Int) async throws -> VersionOut {
        guard let match = try await store.recipe(slug).versions.first(where: { $0.version == n })
        else { throw APIError.notFound }
        return match
    }

    func restoreVersion(_ slug: String, _ n: Int) async throws -> RecipeFull {
        try await store.restore(slug, version: n)
    }

    func scale(_ slug: String, target: Int) async throws -> ScaleResponse {
        let r = try await recipe(slug)
        return try ScalingEngine.offlineScaleResponse(r, target: target)
    }

    func updateRecipe(_ slug: String, _ body: RecipeUpdate) async throws -> RecipeFull {
        try await store.update(slug, body)
    }

    func createRecipe(_ body: RecipeCreate) async throws -> RecipeFull {
        try await store.create(body)
    }

    // MARK: - Text → structure
    // The same parser the server runs, pinned case for case by shared/fixtures.

    func parsePhoto(_ jpeg: Data) async throws -> PhotoDraft {
        throw APIError.localOnly("Photo import")
    }

    func drafts() async throws -> [RecipeCard] {
        await store.drafts()
    }

    // The importers fetch pages and run the vision model; a notebook on the device has neither.
    func importLinks(_ urls: [String]) async throws -> BatchResult { throw APIError.localOnly("Batch import") }
    func importPhotos(_ jpegs: [Data]) async throws -> BatchResult { throw APIError.localOnly("Batch import") }

    func parsePassage(_ req: PassageDraftRequest) async throws -> PassageDraft {
        // A device-hosted notebook has no corpus to draft from (CLAUDE.md §1).
        throw APIError.localOnly("Library import")
    }

    func parseText(_ req: TextDraftRequest) async throws -> PassageDraft {
        // Structured on this device: `PassageParse` is the server's line classifier,
        // fixture-pinned. No model stands behind it here, so prose comes back thin and
        // the paste screen says so.
        PassageParse.draft(fromPasted: req.text)
    }

    func translate(_ body: TranslateRequest) async throws -> TranslateResponse {
        throw APIError.localOnly("Translation")
    }

    func translation(_ slug: String, lang: String) async throws -> RecipeTranslation {
        RecipeTranslation(available: false)
    }

    func makeTranslation(_ slug: String, lang: String) async throws -> RecipeTranslation {
        throw APIError.localOnly("Translation")
    }

    func parseIngredients(_ lines: [String], lang: CaptureLanguage) async throws -> [Ingredient] {
        IngredientParse.parseLines(lines, lang: lang.rawValue, spoken: true)
    }

    func slug(for title: String) async throws -> SlugResponse {
        let slug = IngredientParse.slugify(title)
        let taken = await store.has(slug)
        return SlugResponse(slug: slug,
                            available: !slug.isEmpty && !taken,
                            valid: IngredientParse.isValidSlug(slug))
    }

    func category(for spoken: String, lang: CaptureLanguage) async throws -> String? {
        IngredientParse.matchCategory(spoken, lang: lang.rawValue)
    }

    // MARK: - Shopping

    func shoppingList() async throws -> [ShoppingItem] {
        await store.shopping()
    }

    func shoppingText() async throws -> String {
        ShoppingBasket(items: await store.shopping()).text()
    }

    func addToShopping(_ slug: String, targetYield: Int?) async throws -> [ShoppingItem] {
        let recipe = try await self.recipe(slug)
        var basket = ShoppingBasket(items: await store.shopping())
        let rows = ScalingEngine.scale(recipe.currentVersion.ingredients,
                                       baseYield: recipe.baseYield,
                                       targetYield: targetYield ?? recipe.baseYield)
        basket.add(rows, from: slug)
        await store.saveShopping(basket.items)
        return basket.items
    }

    func setShoppingChecked(_ id: UUID, _ checked: Bool) async throws -> ShoppingItem {
        var basket = ShoppingBasket(items: await store.shopping())
        let updated = try basket.setChecked(id, checked)
        await store.saveShopping(basket.items)
        return updated
    }

    func removeShoppingItem(_ id: UUID) async throws {
        try await removeShoppingItems([id])
    }

    func removeShoppingItems(_ ids: [UUID]) async throws {
        var basket = ShoppingBasket(items: await store.shopping())
        basket.remove(ids)
        await store.saveShopping(basket.items)
    }

    func clearShopping(checkedOnly: Bool) async throws {
        var basket = ShoppingBasket(items: await store.shopping())
        basket.clear(checkedOnly: checkedOnly)
        await store.saveShopping(basket.items)
    }

    // MARK: - Meal plan

    func weekPlan(_ week: String?) async throws -> WeekPlan {
        await store.plan().week(week ?? PlanWeek.monday())
    }

    func planUpsert(_ entry: PlanEntryCreate) async throws -> WeekPlan {
        let recipe = try await self.recipe(entry.recipeSlug)
        var book = await store.plan()
        book.upsert(entry, recipe: recipe)
        await store.savePlan(book)
        return book.week(PlanWeek.monday(of: PlanWeek.date(entry.date) ?? Date()))
    }

    func planRemove(_ id: UUID) async throws -> WeekPlan {
        var book = await store.plan()
        let week = book.remove(id)
        await store.savePlan(book)
        return book.week(week ?? PlanWeek.monday())
    }

    func planPushToShopping(week: String) async throws -> [ShoppingItem] {
        var items: [ShoppingItem] = await store.shopping()
        for entry in await store.plan().week(week).entries {
            items = try await addToShopping(entry.recipeSlug, targetYield: entry.scaledYield)
        }
        return items
    }

    // MARK: - Library and Ask
    // Absent, not merely unavailable. These read the owner's private, copyrighted
    // cookbook corpus, which is not part of what gets shared (CLAUDE.md §1).

    func sourcePage(path: String, page: Int) async throws -> Data {
        throw APIError.localOnly("Opening a cookbook page")
    }

    // MARK: - The kitchen (slice 4): kept on the device, deletions marked not erased

    func diners() async throws -> [Diner] { KitchenRows.liveDiners(await store.diners()) }
    func saveDiner(id: UUID?, _ body: DinerIn) async throws -> Diner {
        var rows = await store.diners()
        let row = try KitchenRows.saveDiner(&rows, id: id, body)
        await store.saveDiners(rows)
        return row
    }
    func deleteDiner(_ id: UUID) async throws {
        var rows = await store.diners()
        try KitchenRows.remove(&rows, where: { $0.id == id && $0.removedAt == nil }) { $0.removedAt = Date() }
        await store.saveDiners(rows)
    }
    func pantry() async throws -> [PantryItem] { KitchenRows.livePantry(await store.pantry()) }
    func pantryAdd(_ names: [String]) async throws -> [PantryItem] {
        var rows = await store.pantry()
        KitchenRows.addPantry(&rows, names: names)
        await store.savePantry(rows)
        return KitchenRows.livePantry(rows)
    }
    func pantryRemove(_ key: String) async throws {
        var rows = await store.pantry()
        try KitchenRows.remove(&rows, where: { $0.key == key && $0.removedAt == nil }) { $0.removedAt = Date() }
        await store.savePantry(rows)
    }
    func gear() async throws -> [Gear] { KitchenRows.liveGear(await store.gear()) }
    func saveGear(id: UUID?, _ body: GearIn) async throws -> Gear {
        var rows = await store.gear()
        let row = try KitchenRows.saveGear(&rows, id: id, body)
        await store.saveGear(rows)
        return row
    }
    func deleteGear(_ id: UUID) async throws {
        var rows = await store.gear()
        try KitchenRows.remove(&rows, where: { $0.id == id && $0.removedAt == nil }) { $0.removedAt = Date() }
        await store.saveGear(rows)
    }

    func whatCanIMake() async throws -> [PantryMatch] {
        let recipes = await store.all().filter { $0.status == "active" }
        return PantryMatch.rank(recipes.map { ($0.card, $0.current?.ingredients ?? []) },
                                pantry: KitchenRows.livePantry(await store.pantry()))
    }

    func search(_ q: String, topK: Int, book: String?, fast: Bool) async throws -> [ChunkOut] {
        throw APIError.localOnly("Library search")
    }

    func libraryStatus() async throws -> LibraryStatus {
        throw APIError.localOnly("The library")
    }

    func conversations() async throws -> [ConversationSummary] {
        throw APIError.localOnly("Saved answers")
    }

    func conversation(_ id: UUID) async throws -> ConversationFull {
        throw APIError.localOnly("Saved answers")
    }

    func ask(_ req: AskRequest) -> AsyncThrowingStream<SSEEvent, Error> {
        AsyncThrowingStream { $0.finish(throwing: APIError.localOnly("Ask")) }
    }

    // MARK: - Misc

    /// The notebook is on this device, so it is always reachable.
    func health() async throws -> Bool { true }

    /// A QR code encodes a URL on a server. There isn't one — and a code pointing at
    /// nothing is worse than no code, because it gets printed and glued into a notebook.
    func qrURL(_ slug: String) -> URL? { nil }
}
