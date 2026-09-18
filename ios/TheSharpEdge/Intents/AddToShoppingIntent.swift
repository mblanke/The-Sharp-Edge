import AppIntents

/// "Add the goulash to my list in The Sharp Edge." Runs in place, at the scale asked
/// for — the same server-side merge the recipe screen's button uses, so a second
/// recipe adds to a line rather than replacing it.
///
/// In server mode the write needs the bearer token, which `APIClient` already reads
/// from the Keychain; the Keychain item is `kSecAttrAccessibleAfterFirstUnlock`, so a
/// phrase works with the phone locked.
struct AddToShoppingIntent: AppIntent {
    static var title: LocalizedStringResource = "Add a recipe to the shopping list"
    static var description = IntentDescription("Adds a recipe's ingredients to the running shopping list.")
    static var openAppWhenRun = false

    @Parameter(title: "Recipe")
    var recipe: RecipeEntity

    /// Nil cooks the recipe as written; a number scales it first, like the stepper.
    @Parameter(title: "Servings", inclusiveRange: (1, 400))
    var servings: Int?

    init() {}
    init(recipe: RecipeEntity, servings: Int? = nil) {
        self.recipe = recipe
        self.servings = servings
    }

    static var parameterSummary: some ParameterSummary {
        Summary("Add \(\.$recipe) to the shopping list") {
            \.$servings
        }
    }

    @MainActor
    func perform() async throws -> some IntentResult & ProvidesDialog {
        let source = IntentContext.dataSource
        let items = try await source.addToShopping(recipe.id, targetYield: servings)
        return .result(dialog: IntentDialog(stringLiteral:
            IntentPhrase.addedToList(title: recipe.title, lines: items.count)))
    }
}
