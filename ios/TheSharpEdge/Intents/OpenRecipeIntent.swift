import AppIntents

/// "Open the goulash in The Sharp Edge." Brings the app up on that recipe.
///
/// `openAppWhenRun` foregrounds the app but hands it nothing, so the route is left in
/// the App Group for `RootView` to take when the scene becomes active — the same
/// `Route.parse` path a widget tap goes through.
struct OpenRecipeIntent: AppIntent {
    static var title: LocalizedStringResource = "Open a recipe"
    static var description = IntentDescription("Opens a recipe in The Sharp Edge.")
    static var openAppWhenRun = true

    @Parameter(title: "Recipe")
    var recipe: RecipeEntity

    init() {}
    init(recipe: RecipeEntity) { self.recipe = recipe }

    static var parameterSummary: some ParameterSummary {
        Summary("Open \(\.$recipe)")
    }

    @MainActor
    func perform() async throws -> some IntentResult {
        PendingRoute.write(.recipe(recipe.id), to: IntentContext.defaults)
        return .result()
    }
}
