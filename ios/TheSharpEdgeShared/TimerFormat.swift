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

    /// The same length said out loud, for an intent's answer. "1:30:00" is a clock
    /// face, not something Siri should read to somebody holding a pan.
    static func spoken(_ seconds: TimeInterval) -> String {
        let total = Int(seconds.rounded())
        let hours = total / 3600, minutes = (total % 3600) / 60, secs = total % 60
        var parts: [String] = []
        if hours > 0 { parts.append("\(hours) hour\(hours == 1 ? "" : "s")") }
        if minutes > 0 { parts.append("\(minutes) minute\(minutes == 1 ? "" : "s")") }
        if secs > 0 && hours == 0 { parts.append("\(secs) second\(secs == 1 ? "" : "s")") }
        return parts.isEmpty ? "no time" : parts.joined(separator: " ")
    }
}
