import Foundation

/// Two or three recipes merged into one timeline that ends together.
///
/// Every recipe walks backward from a shared "plates hit the table" moment, so the
/// entries interleave: start the braise now, the rice in forty minutes, the salad at the
/// end. A literal port of `api/app/services/orchestrate.py`, pinned case-for-case by
/// `shared/fixtures/orchestrate.*.json` (CLAUDE.md §14); the iPad plans a multi-recipe
/// cook in local notebook mode with no server.
///
/// Deliberately not ported: the clock label. Rendering a time is a locale question
/// `DateFormatter` already answers.
enum Orchestrate {

    /// An untimed step is assumed to be prep-sized.
    static let defaultStepSeconds = 180

    struct PlanStep: Equatable {
        var text: String
        var timerSeconds: Int?
    }

    struct PlanRecipe: Equatable {
        var slug: String
        var title: String
        var steps: [PlanStep]
    }

    struct Entry: Equatable {
        var slug: String
        var title: String
        var stepIndex: Int
        var text: String
        /// Seconds relative to the target moment; negative is before plating.
        var startOffset: Int
        var durationSeconds: Int
        /// True when the duration came from an explicit timer, including a zero one.
        var timed: Bool
    }

    struct Timeline: Equatable {
        var entries: [Entry]
        /// Seconds the whole cook takes — the longest recipe.
        var totalSeconds: Int
    }

    /// One duration per step; an explicit timer wins, including a zero.
    static func durations(_ steps: [PlanStep], defaultSeconds: Int = defaultStepSeconds) -> [Int] {
        steps.map { $0.timerSeconds ?? defaultSeconds }
    }

    static func plan(_ recipes: [PlanRecipe], defaultSeconds: Int = defaultStepSeconds) -> Timeline {
        var entries: [Entry] = []
        var totalSeconds = 0

        for recipe in recipes {
            let d = durations(recipe.steps, defaultSeconds: defaultSeconds)
            let recipeTotal = d.reduce(0, +)
            totalSeconds = max(totalSeconds, recipeTotal)
            var offset = -recipeTotal
            for (index, step) in recipe.steps.enumerated() {
                entries.append(Entry(slug: recipe.slug, title: recipe.title, stepIndex: index,
                                     text: step.text, startOffset: offset,
                                     durationSeconds: d[index], timed: step.timerSeconds != nil))
                offset += d[index]
            }
        }

        // Last occurrence wins, matching the reference: two recipes sharing a slug are a
        // caller error, and this at least keeps their steps adjacent.
        var order: [String: Int] = [:]
        for (i, r) in recipes.enumerated() { order[r.slug] = i }

        entries.sort { a, b in
            if a.startOffset != b.startOffset { return a.startOffset < b.startOffset }
            let oa = order[a.slug] ?? 0, ob = order[b.slug] ?? 0
            if oa != ob { return oa < ob }
            return a.stepIndex < b.stepIndex
        }
        return Timeline(entries: entries, totalSeconds: totalSeconds)
    }

    /// Index of the entry that should be underway, or nil before the first one starts.
    static func currentEntry(_ timeline: Timeline, targetMs: Int, nowMs: Int) -> Int? {
        let offset = Double(nowMs - targetMs) / 1000
        var current: Int? = nil
        for (i, entry) in timeline.entries.enumerated() where Double(entry.startOffset) <= offset {
            current = i
        }
        return current
    }
}
