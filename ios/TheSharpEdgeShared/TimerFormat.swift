import Foundation

/// How a countdown reads: `m:ss`, or `h:mm:ss` from an hour. Rounded up, so the
/// display never shows zero before the timer is done. The app's countdowns and the
/// Live Activity's paused state go through the same function.
enum TimerFormat {
    static func countdown(_ seconds: TimeInterval) -> String {
        let s = Int(seconds.rounded(.up))
        if s >= 3600 { return String(format: "%d:%02d:%02d", s / 3600, (s % 3600) / 60, s % 60) }
        return String(format: "%d:%02d", s / 60, s % 60)
    }
}
