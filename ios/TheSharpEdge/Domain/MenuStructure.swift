import Foundation

/// The shape of a multi-course menu before any dish is chosen.
///
/// A literal port of `api/app/services/menu_structure.py`, pinned case-for-case by
/// `shared/fixtures/menu_structure.*.json` (CLAUDE.md §14). In local notebook mode the
/// iPad lays a service out with no server in the loop, so this file *is* the rule.
///
/// The course vocabulary is in classical service order; `defaultStructure(n)` proposes
/// a service for a course count, `quantify` rebuilds the ordered slots from per-type
/// counts, and `validate` reports issues so a screen can point at the stepper that
/// caused them. Portions are part of the structure: an amuse-bouche is one bite
/// whatever the menu, and a soup at seven courses is a cup.
enum MenuStructure {

    static let maxCourses = 16

    /// Course types in service order. The position *is* the order rule.
    static let courseTypes: [String] = [
        "amuse", "appetizer", "soup", "salad", "fish",
        "intermezzo", "main", "cheese", "dessert", "mignardises",
    ]

    static let courseLabels: [String: String] = [
        "amuse": "Amuse-bouche",
        "appetizer": "Appetizer",
        "soup": "Soup",
        "salad": "Salad",
        "fish": "Fish",
        "intermezzo": "Intermezzo",
        "main": "Main",
        "cheese": "Cheese",
        "dessert": "Dessert",
        "mignardises": "Mignardises",
    ]

    /// Portion classes and the multiplier applied to a dish's base yield per diner.
    static let portionFactors: [String: Double] = [
        "bite": 0.15,
        "cup": 0.5,
        "small": 0.5,
        "half": 0.6,
        "full": 1.0,
    ]

    private static let rank: [String: Int] = Dictionary(
        uniqueKeysWithValues: courseTypes.enumerated().map { ($1, $0) })

    struct Slot: Equatable, Codable, Hashable {
        var type: String
        var portion: String
        var label: String? = nil
    }

    struct Issue: Equatable {
        enum Severity: String { case error, warning }
        var code: String
        var severity: Severity
        var message: String
        var index: Int? = nil
    }

    static func isCourseType(_ type: String) -> Bool { rank[type] != nil }

    // MARK: Portions

    /// The portion class of a course of this type in an n-course menu; nil for an
    /// unknown type.
    static func portionFor(_ type: String, n: Int) -> String? {
        switch type {
        case "amuse", "intermezzo", "mignardises": return "bite"
        case "soup": return n >= 5 ? "cup" : "full"
        case "appetizer", "salad", "fish", "cheese": return n >= 5 ? "small" : "full"
        case "main": return n >= 7 ? "half" : "full"
        case "dessert": return n >= 5 ? "small" : "full"
        default: return nil
        }
    }

    static func portionFactor(_ portion: String) -> Double? { portionFactors[portion] }

    // MARK: Structure

    private static func ordered(_ counts: [String: Int]) -> [String] {
        var out: [String] = []
        for t in courseTypes {
            let k = max(0, counts[t] ?? 0)
            out.append(contentsOf: Array(repeating: t, count: k))
        }
        return out
    }

    private static func baseTypes(_ n: Int) -> [String] {
        switch n {
        case 1: return ["main"]
        case 2: return ["main", "dessert"]
        case 3: return ["appetizer", "main", "dessert"]
        case 4: return ["appetizer", "soup", "main", "dessert"]
        case 5: return ["amuse", "appetizer", "salad", "main", "dessert"]
        case 6: return ["amuse", "appetizer", "soup", "salad", "main", "dessert"]
        case 7: return ["amuse", "appetizer", "soup", "salad", "fish", "main", "dessert"]
        case 8: return ["amuse", "appetizer", "soup", "salad", "fish", "main", "cheese", "dessert"]
        case 9: return ["amuse", "appetizer", "soup", "salad", "fish", "intermezzo", "main",
                        "cheese", "dessert"]
        default:
            // Beyond ten courses a tasting menu repeats its small courses before the
            // main: an extra appetizer, then an extra fish, alternating.
            var counts: [String: Int] = [:]
            for t in courseTypes { counts[t] = 1 }
            let extra = n - 10
            for i in 0..<max(0, extra) {
                counts[i % 2 == 0 ? "appetizer" : "fish", default: 0] += 1
            }
            return ordered(counts)
        }
    }

    /// The classical service for an n-course menu, 1 ≤ n ≤ maxCourses; nil outside it.
    static func defaultStructure(_ n: Int) -> [Slot]? {
        guard n >= 1, n <= maxCourses else { return nil }
        return baseTypes(n).map { Slot(type: $0, portion: portionFor($0, n: n) ?? "full") }
    }

    /// Per-type counts, every type present (zero when absent).
    static func countsOf(_ slots: [Slot]) -> [String: Int] {
        var counts: [String: Int] = [:]
        for t in courseTypes { counts[t] = 0 }
        for s in slots where rank[s.type] != nil { counts[s.type, default: 0] += 1 }
        return counts
    }

    /// Rebuild the ordered slot list from per-type counts. Unknown types are ignored
    /// and the total is not forced to `n` — `validate` reports that. Labels key by
    /// "type" or "type#k" (0-based occurrence).
    static func quantify(n: Int, counts: [String: Int], labels: [String: String] = [:]) -> [Slot] {
        var slots: [Slot] = []
        for t in courseTypes {
            let k = max(0, counts[t] ?? 0)
            for i in 0..<k {
                var label = labels["\(t)#\(i)"]
                if label == nil, k == 1 { label = labels[t] }
                if label?.isEmpty == true { label = nil }
                slots.append(Slot(type: t, portion: portionFor(t, n: n) ?? "full", label: label))
            }
        }
        return slots
    }

    /// Everything wrong with a structure, in document order. Empty means valid.
    static func validate(n: Int, slots: [Slot]) -> [Issue] {
        var issues: [Issue] = []
        if n < 1 || n > maxCourses {
            issues.append(Issue(code: "count-range", severity: .error,
                                message: "A menu has between 1 and \(maxCourses) courses."))
        }
        for (i, s) in slots.enumerated() where rank[s.type] == nil {
            issues.append(Issue(code: "unknown-type", severity: .error,
                                message: "Unknown course type: \(s.type).", index: i))
        }
        let known = slots.enumerated().filter { rank[$0.element.type] != nil }
        if slots.count != n {
            issues.append(Issue(code: "count", severity: .error,
                                message: "\(slots.count) courses laid out for a \(n)-course menu."))
        }
        if known.count > 1 {
            for i in 1..<known.count {
                let cur = known[i].element.type, prev = known[i - 1].element.type
                if (rank[cur] ?? 0) < (rank[prev] ?? 0) {
                    issues.append(Issue(
                        code: "order", severity: .error,
                        message: "\(courseLabels[cur] ?? cur) cannot follow \(courseLabels[prev] ?? prev).",
                        index: known[i].offset))
                    break
                }
            }
        }
        let mains = known.filter { $0.element.type == "main" }.count
        if mains > 1, n < 9 {
            issues.append(Issue(code: "too-many-mains", severity: .error,
                                message: "One main course unless the menu runs to nine or more."))
        }
        if !known.isEmpty, mains == 0 {
            issues.append(Issue(code: "no-main", severity: .warning, message: "No main course."))
        }
        if n >= 3, !known.isEmpty, !known.contains(where: { $0.element.type == "dessert" }) {
            issues.append(Issue(code: "no-dessert", severity: .warning, message: "No dessert."))
        }
        return issues
    }
}
