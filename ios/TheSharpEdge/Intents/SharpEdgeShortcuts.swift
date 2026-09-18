import AppIntents

/// The phrases that work without anyone building a shortcut first.
///
/// Four, deliberately: the things a cook says with their hands full. Every phrase
/// names the app, which is what lets Siri route it without a wake word for the app
/// itself, and the parameterised ones resolve through `RecipeQuery`.
struct SharpEdgeShortcuts: AppShortcutsProvider {
    static var appShortcuts: [AppShortcut] {
        AppShortcut(
            intent: StartTimerIntent(),
            phrases: [
                "Start a timer in \(.applicationName)",
                "Set a kitchen timer in \(.applicationName)",
            ],
            shortTitle: "Start a timer",
            systemImageName: "timer")

        AppShortcut(
            intent: OpenRecipeIntent(),
            phrases: [
                "Open \(\.$recipe) in \(.applicationName)",
                "Show me \(\.$recipe) in \(.applicationName)",
            ],
            shortTitle: "Open a recipe",
            systemImageName: "book")

        AppShortcut(
            intent: AddToShoppingIntent(),
            phrases: [
                "Add \(\.$recipe) to my list in \(.applicationName)",
                "Add \(\.$recipe) to my shopping list in \(.applicationName)",
            ],
            shortTitle: "Add to the list",
            systemImageName: "cart.badge.plus")

        AppShortcut(
            intent: StartRecipeStepTimerIntent(),
            phrases: [
                "Start a step timer in \(.applicationName)",
                "Start the step timer for \(\.$recipe) in \(.applicationName)",
            ],
            shortTitle: "Start a step timer",
            systemImageName: "flame")
    }
}
