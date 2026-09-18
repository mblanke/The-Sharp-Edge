import Foundation

/// What the Live Activity's buttons can ask of the app.
///
/// `PauseTimerIntent` and `ExtendTimerIntent` are `LiveActivityIntent`s: the widget
/// extension has to compile them (a `Button(intent:)` needs the type), but the system
/// performs them in the **app's** process. The app points these at `TimerCenter.shared`
/// at launch; in the widget process nothing is installed and nothing is ever called.
@MainActor
enum TimerActions {
    /// Pause a running timer, resume a paused one.
    static var toggle: @MainActor (String) -> Void = { _ in }
    /// Add seconds to a timer.
    static var extend: @MainActor (String, TimeInterval) -> Void = { _, _ in }
}
