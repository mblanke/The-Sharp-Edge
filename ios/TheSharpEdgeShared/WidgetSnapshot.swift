import Foundation

/// One line of the meal plan, as the widget shows it. `date` is `YYYY-MM-DD` in the
/// cook's own calendar (the plan's own convention), so a snapshot written yesterday
/// cannot be mistaken for tonight.
struct PlanLine: Codable, Equatable {
    var slug: String
    var title: String
    var meal: String
    var date: String
}

/// One cook timer, as the widget shows it. Mirrors `CookTimer` without importing it:
/// the widget process never sees the app's types.
struct TimerLine: Codable, Equatable {
    var id: String
    var slug: String
    var title: String
    /// 0-based step index.
    var step: Int
    /// Set while running; nil while paused.
    var endAt: Date?
    /// Seconds left at `writtenAt` (exact while paused, informative while running).
    var left: TimeInterval
    /// The timer's full length, for the ring to drain against. Optional because a
    /// snapshot or a hand-over link written by an older build has none — the query does
    /// carry it now (`step:endAt:total`), which is what stopped a paused hand-over
    /// arriving with `total == left` and being read as idle.
    var total: TimeInterval?
}

/// Everything the widgets know, in one JSON file in the App Group container. The app
/// writes it whenever the plan or the timers change; the widget only ever reads.
/// Each writer touches its own field through `update`, so the plan does not erase
/// the timers and vice versa.
struct WidgetSnapshot: Codable, Equatable {
    var writtenAt: Date
    /// `server` or `local` — which notebook the app is showing.
    var mode: String
    var tonight: [PlanLine]
    var timers: [TimerLine]

    static let empty = WidgetSnapshot(writtenAt: .distantPast, mode: "", tonight: [], timers: [])

    static let filename = "widget-snapshot.json"

    /// Where the file lives, or nil when this process has no shared container.
    static var url: URL? { AppGroup.containerURL?.appendingPathComponent(filename) }

    static let encoder: JSONEncoder = {
        let e = JSONEncoder()
        e.dateEncodingStrategy = .iso8601
        e.outputFormatting = [.sortedKeys]
        return e
    }()

    static let decoder: JSONDecoder = {
        let d = JSONDecoder()
        d.dateDecodingStrategy = .iso8601
        return d
    }()

    /// Nil when there is no container, no file yet, or the file is unreadable — every
    /// one of which the widget renders as "nothing planned", never as an error.
    static func read(from url: URL? = WidgetSnapshot.url) -> WidgetSnapshot? {
        guard let url, let data = try? Data(contentsOf: url) else { return nil }
        return try? decoder.decode(WidgetSnapshot.self, from: data)
    }

    /// Returns false when there is nowhere to write; never throws.
    @discardableResult
    static func write(_ snapshot: WidgetSnapshot, to url: URL? = WidgetSnapshot.url) -> Bool {
        guard let url, let data = try? encoder.encode(snapshot) else { return false }
        return (try? data.write(to: url, options: .atomic)) != nil
    }

    /// Read-modify-write of one field. Returns true only when something changed and
    /// was written, so callers can reload the widget timelines exactly then.
    @discardableResult
    static func update(at url: URL? = WidgetSnapshot.url,
                       _ mutate: (inout WidgetSnapshot) -> Void) -> Bool {
        guard url != nil else { return false }
        let before = read(from: url) ?? .empty
        var after = before
        mutate(&after)
        guard after.tonight != before.tonight || after.timers != before.timers
                || after.mode != before.mode else { return false }
        after.writtenAt = Date()
        return write(after, to: url)
    }

    /// `YYYY-MM-DD` in the current calendar, the same shape `PlanLine.date` carries.
    static func isoDay(_ date: Date = Date()) -> String {
        let f = DateFormatter()
        f.calendar = Calendar(identifier: .iso8601)
        f.locale = Locale(identifier: "en_US_POSIX")
        f.timeZone = .current
        f.dateFormat = "yyyy-MM-dd"
        return f.string(from: date)
    }
}
