#if canImport(ActivityKit)
import AppIntents
import Foundation

/// The "+1 min" button on the lock-screen banner and in the Dynamic Island.
/// Performed in the app's process against `TimerCenter.shared` (see `TimerActions`).
struct ExtendTimerIntent: LiveActivityIntent {
    static var title: LocalizedStringResource = "Add time to a timer"
    static var isDiscoverable = false

    @Parameter(title: "Timer")
    var timerId: String

    @Parameter(title: "Minutes", default: 1)
    var minutes: Int

    init() {}
    init(timerId: String, minutes: Int = 1) {
        self.timerId = timerId
        self.minutes = minutes
    }

    @MainActor
    func perform() async throws -> some IntentResult {
        TimerActions.extend(timerId, TimeInterval(max(1, minutes) * 60))
        return .result()
    }
}
#endif
