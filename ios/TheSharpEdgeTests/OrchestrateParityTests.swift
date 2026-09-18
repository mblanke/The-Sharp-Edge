import XCTest
@testable import TheSharpEdge

/// `Orchestrate` plans a multi-recipe cook on the iPad with no server in the loop (local
/// notebook mode), so the shared fixtures are its specification. The reference lived in
/// TypeScript first; these cases are what hold all three to one timeline.
final class OrchestrateParityTests: XCTestCase {

    struct StepIn: Decodable {
        let text: String
        let timer_seconds: Int?
    }
    struct RecipeIn: Decodable {
        let slug: String
        let title: String
        let steps: [StepIn]

        var recipe: Orchestrate.PlanRecipe {
            Orchestrate.PlanRecipe(slug: slug, title: title,
                                   steps: steps.map { .init(text: $0.text, timerSeconds: $0.timer_seconds) })
        }
    }
    struct EntryOut: Decodable, Equatable {
        let slug: String
        let title: String
        let step_index: Int
        let text: String
        let start_offset: Int
        let duration_seconds: Int
        let timed: Bool
    }
    struct TimelineOut: Decodable { let entries: [EntryOut]; let total_seconds: Int }
    struct PlanArgs: Decodable { let recipes: [RecipeIn]; let default_seconds: Int }

    private func flatten(_ t: Orchestrate.Timeline) -> [EntryOut] {
        t.entries.map {
            EntryOut(slug: $0.slug, title: $0.title, step_index: $0.stepIndex, text: $0.text,
                     start_offset: $0.startOffset, duration_seconds: $0.durationSeconds, timed: $0.timed)
        }
    }

    func testPlanMatchesTheServer() {
        forEachCase("orchestrate.plan") { (id, args: PlanArgs, expect: TimelineOut, _) in
            let got = Orchestrate.plan(args.recipes.map(\.recipe), defaultSeconds: args.default_seconds)
            XCTAssertEqual(got.totalSeconds, expect.total_seconds, id)
            XCTAssertEqual(flatten(got), expect.entries, id)
        }
    }

    struct CurrentArgs: Decodable { let recipes: [RecipeIn]; let target_ms: Int; let now_ms: Int }

    func testCurrentEntryMatchesTheServer() {
        forEachCase("orchestrate.current_entry") { (id, args: CurrentArgs, expect: Int, _) in
            let timeline = Orchestrate.plan(args.recipes.map(\.recipe))
            // The fixture uses -1 for "nothing underway yet"; Swift uses nil.
            let got = Orchestrate.currentEntry(timeline, targetMs: args.target_ms, nowMs: args.now_ms)
            XCTAssertEqual(got ?? -1, expect, id)
        }
    }
}
