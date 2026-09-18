import AppIntents
import Foundation

/// "Start a 12 minute timer in The Sharp Edge." Runs in place — no app on screen,
/// because the cook's hands are in the bowl.
///
/// An ad-hoc timer has no recipe, so it takes the reserved slug `adhoc` and a step
/// number that only has to be unique. The counter is persisted: two timers that
/// collided on an id would be one timer, and the second would silently replace a
/// running first.
struct StartTimerIntent: AppIntent {
    static var title: LocalizedStringResource = "Start a timer"
    static var description = IntentDescription("Starts a kitchen timer.")
    static var openAppWhenRun = false

    @Parameter(title: "Minutes", default: 10, inclusiveRange: (1, 600))
    var minutes: Int

    @Parameter(title: "Name", requestValueDialog: "What is the timer for?")
    var label: String?

    init() {}
    init(minutes: Int, label: String? = nil) {
        self.minutes = minutes
        self.label = label
    }

    static var parameterSummary: some ParameterSummary {
        Summary("Start a \(\.$minutes) minute timer for \(\.$label)")
    }

    /// The slug an ad-hoc timer files under. Not a recipe, and never minted as one —
    /// slugs are the printed QR contract (CLAUDE.md §5).
    static let adhocSlug = "adhoc"
    static let counterKey = "sharpedge.adhocStep"

    static func nextStep(in defaults: UserDefaults) -> Int {
        let next = defaults.integer(forKey: counterKey) + 1
        defaults.set(next, forKey: counterKey)
        return next
    }

    @MainActor
    func perform() async throws -> some IntentResult & ProvidesDialog {
        let minutes = max(1, self.minutes)
        let name = label?.trimmingCharacters(in: .whitespaces)
        let title = (name?.isEmpty == false) ? name! : "Timer"
        let step = Self.nextStep(in: IntentContext.defaults)
        let timers = IntentContext.timers
        let timer = timers.ensure(slug: Self.adhocSlug, title: title, step: step,
                                  total: TimeInterval(minutes * 60))
        timers.start(id: timer.id)
        return .result(dialog: IntentDialog(stringLiteral: IntentPhrase.startedTimer(minutes: minutes, label: name)))
    }
}

/// "Start the step 4 timer for the goulash." The recipe's own duration, so the braise
/// gets its hour and a half rather than whatever was guessed aloud.
struct StartRecipeStepTimerIntent: AppIntent {
    static var title: LocalizedStringResource = "Start a recipe step timer"
    static var description = IntentDescription("Starts the timer a recipe step carries.")
    static var openAppWhenRun = false

    @Parameter(title: "Recipe")
    var recipe: RecipeEntity

    /// The number a cook reads on screen, not the 0-based index the store keeps.
    @Parameter(title: "Step", default: 1, inclusiveRange: (1, 99))
    var step: Int

    init() {}
    init(recipe: RecipeEntity, step: Int) {
        self.recipe = recipe
        self.step = step
    }

    static var parameterSummary: some ParameterSummary {
        Summary("Start the step \(\.$step) timer for \(\.$recipe)")
    }

    @MainActor
    func perform() async throws -> some IntentResult & ProvidesDialog {
        let source = IntentContext.dataSource
        let full = try await source.recipe(recipe.id)
        let steps = full.currentVersion.steps
        let index = step - 1
        guard steps.indices.contains(index), let seconds = steps[index].timerSeconds else {
            return .result(dialog: IntentDialog(stringLiteral:
                IntentPhrase.noTimerOnStep(title: full.title, step: step)))
        }
        let timers = IntentContext.timers
        let timer = timers.ensure(slug: full.slug, title: full.title, step: index,
                                  stepCount: steps.count, total: TimeInterval(seconds))
        if timer.isDone(at: timers.now) { timers.reset(id: timer.id) }
        timers.start(id: timer.id)
        return .result(dialog: IntentDialog(stringLiteral: IntentPhrase.startedStepTimer(
            title: full.title, step: step, seconds: seconds)))
    }
}
