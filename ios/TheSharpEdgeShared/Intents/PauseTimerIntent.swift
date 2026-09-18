#if canImport(ActivityKit)
import AppIntents

/// The Pause / Resume button on the lock-screen banner and in the Dynamic Island.
/// Performed in the app's process against `TimerCenter.shared` (see `TimerActions`).
struct PauseTimerIntent: LiveActivityIntent {
    static var title: LocalizedStringResource = "Pause or resume a timer"
    /// A raw timer id is nothing a person types into Shortcuts; `StartTimerIntent`
    /// is the discoverable one.
    static var isDiscoverable = false

    @Parameter(title: "Timer")
    var timerId: String

    init() {}
    init(timerId: String) { self.timerId = timerId }

    @MainActor
    func perform() async throws -> some IntentResult {
        TimerActions.toggle(timerId)
        return .result()
    }
}
#endif
