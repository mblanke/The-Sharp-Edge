import Foundation

/// The sharp edge itself: when a knife is due for the stones.
///
/// A literal port of `api/app/services/knives.py`, pinned case-for-case by
/// `shared/fixtures/knives.*.json` (CLAUDE.md §14). A sharpening interval by steel
/// family, a fortnightly hone, and a cook count that brings the stones forward. Dates
/// are ISO calendar days.
enum Knives {

    static let sharpenIntervalDays: [String: Int] = ["carbon": 90, "stainless": 120, "powder": 180, "ceramic": 365]
    static let defaultSharpenIntervalDays = 120
    static let honeIntervalDays = 14
    static let cooksBetweenSharpenings = 40

    static let steelFamilies: [(String, [String])] = [
        ("powder", ["sg2", "r2", "zdp", "hap40", "srs", "powder", "magnacut", "s35vn", "s30v", "cpm"]),
        ("carbon", ["carbon", "white", "blue", "aogami", "shirogami", "1095", "52100", "52100"]),
        ("ceramic", ["ceramic", "zirconia"]),
        ("stainless", ["stainless", "vg10", "vg-10", "aus", "x50", "molybdenum", "inox", "ginsan", "g3", "aeb", "14c28n", "440"]),
    ]

    struct Session {
        var at: String
        var kind: String
    }

    struct Status: Equatable {
        var family: String
        var intervalDays: Int
        var sharpenDue: Bool
        var honeDue: Bool
        var daysSinceSharpen: Int?
        var daysSinceHone: Int?
        var nextSharpenInDays: Int?
        var reason: String
    }

    static func steelFamily(_ steel: String?) -> String {
        let s = (steel ?? "").trimmingCharacters(in: .whitespaces).lowercased()
        if s.isEmpty { return "unknown" }
        for (family, terms) in steelFamilies where terms.contains(where: { s.contains($0) }) { return family }
        return "unknown"
    }

    /// Days since the Unix epoch for an ISO calendar day, or nil.
    private static func dayNumber(_ day: String?) -> Int? {
        guard let day, day.count >= 10 else { return nil }
        let head = String(day.prefix(10))
        let parts = head.split(separator: "-").map(String.init)
        guard parts.count == 3, let y = Int(parts[0]), let m = Int(parts[1]), let d = Int(parts[2]),
              (1...12).contains(m), (1...31).contains(d) else { return nil }
        var comps = DateComponents()
        comps.year = y; comps.month = m; comps.day = d
        var cal = Calendar(identifier: .gregorian)
        cal.timeZone = TimeZone(identifier: "UTC")!
        guard let date = cal.date(from: comps), cal.component(.day, from: date) == d,
              cal.component(.month, from: date) == m else { return nil }
        return Int((date.timeIntervalSince1970 / 86_400).rounded(.down))
    }

    private static func last(_ sessions: [Session], kinds: [String]) -> Int? {
        var best: Int? = nil
        for s in sessions where kinds.contains(s.kind) {
            if let d = dayNumber(s.at), best == nil || d > best! { best = d }
        }
        return best
    }

    static func status(steel: String?, sessions: [Session], today: String, cooksSinceSharpen: Int = 0) -> Status? {
        guard let now = dayNumber(today) else { return nil }
        let family = steelFamily(steel)
        let interval = sharpenIntervalDays[family] ?? defaultSharpenIntervalDays
        let lastSharpen = last(sessions, kinds: ["sharpen"])
        let lastHone = last(sessions, kinds: ["hone", "strop", "sharpen"])
        let daysSharpen = lastSharpen.map { now - $0 }
        let daysHone = lastHone.map { now - $0 }
        let cooks = max(0, cooksSinceSharpen)

        var sharpenDue: Bool
        var reason: String
        if lastSharpen == nil {
            sharpenDue = true; reason = "never sharpened"
        } else if let ds = daysSharpen, ds >= interval {
            sharpenDue = true; reason = "\(ds) days since the stones"
        } else if cooks >= cooksBetweenSharpenings {
            sharpenDue = true; reason = "\(cooks) cooks since the stones"
        } else {
            sharpenDue = false; reason = ""
        }
        let honeDue = !sharpenDue && (daysHone == nil || daysHone! >= honeIntervalDays)
        if honeDue, reason.isEmpty { reason = daysHone != nil ? "due for a hone" : "never honed" }
        let byDate = daysSharpen.map { interval - $0 }
        let byCooks: Int? = (lastSharpen != nil && cooks > 0) ? cooksBetweenSharpenings - cooks : nil
        let candidates = [byDate, byCooks].compactMap { $0 }
        let nextIn = candidates.isEmpty ? nil : max(0, candidates.min()!)
        return Status(family: family, intervalDays: interval, sharpenDue: sharpenDue, honeDue: honeDue,
                      daysSinceSharpen: daysSharpen, daysSinceHone: daysHone,
                      nextSharpenInDays: nextIn, reason: reason)
    }
}
