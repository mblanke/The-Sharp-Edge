import Foundation

/// What an App Intent runs against.
///
/// An intent can be performed with no window on screen — Siri, the Shortcuts app, a
/// Home Screen tile — so it cannot reach for a view's environment. It gets the
/// notebook the app is currently showing (server or local, cached copy included) and
/// the one timer store, through this seam, which tests replace.
@MainActor
enum IntentContext {
    /// Built once per process and kept: an environment carries the config, the local
    /// notebook and the offline state, and rebuilding it per phrase would drop the
    /// disk cache's warm state and republish the widget snapshot each time.
    private static var environment: AppEnvironment?

    /// Overridden by tests. In the app it is the environment's current data source,
    /// which is `CachingDataSource` in server mode — so "add goulash to my list"
    /// still names the right recipe on a train.
    static var makeDataSource: () -> DataSource = {
        let env = environment ?? AppEnvironment()
        environment = env
        return env.dataSource
    }

    static var dataSource: DataSource { makeDataSource() }

    /// The store a spoken "start a 12 minute timer" lands in.
    static var timers: TimerCenter { TimerCenter.active }

    /// Where `OpenRecipeIntent` leaves its route and where the recent cards are
    /// cached — the App Group suite in the app, a scratch suite in tests.
    static var defaults: UserDefaults = AppGroup.defaults

    #if DEBUG
    /// Puts everything back, so one test's scratch notebook is not the next one's.
    static func reset() {
        environment = nil
        makeDataSource = { AppEnvironment().dataSource }
        defaults = AppGroup.defaults
        TimerCenter.forTesting = nil
    }
    #endif
}

/// The words an intent answers with. Pulled out of the intents themselves so they can
/// be asserted without building an `IntentResult`.
enum IntentPhrase {
    /// "a 12-minute timer" — the hyphenated adjective is singular however many
    /// minutes it is.
    static func startedTimer(minutes: Int, label: String?) -> String {
        guard let label, !label.trimmingCharacters(in: .whitespaces).isEmpty else {
            return "Started a \(minutes)-minute timer."
        }
        return "Started a \(minutes)-minute timer for \(label)."
    }

    static func startedStepTimer(title: String, step: Int, seconds: Int) -> String {
        "Started the step \(step) timer for \(title) — \(TimerFormat.spoken(TimeInterval(seconds)))."
    }

    static func addedToList(title: String, lines: Int) -> String {
        let lineWord = lines == 1 ? "line" : "lines"
        return "Added \(title). The list has \(lines) \(lineWord)."
    }

    static func noTimerOnStep(title: String, step: Int) -> String {
        "Step \(step) of \(title) has no timer."
    }
}
