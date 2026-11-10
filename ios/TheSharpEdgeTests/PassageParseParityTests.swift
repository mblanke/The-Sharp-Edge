import XCTest
@testable import TheSharpEdge

/// Holds the Swift line classifier to the server's answers. In a device-hosted notebook
/// this port is the only thing that reads a pasted recipe, so the fixture is its
/// specification (CLAUDE.md §14).
final class PassageParseParityTests: XCTestCase {

    private struct Args: Decodable {
        let text: String
        let fallbackTitle: String
        enum CodingKeys: String, CodingKey { case text; case fallbackTitle = "fallback_title" }
    }

    private struct Row: Decodable {
        let amount: Double
        let unit: String
        let name: String
        let section: String?
    }

    private struct StepExpect: Decodable {
        let text: String
        let timerSeconds: Int?
        enum CodingKeys: String, CodingKey { case text; case timerSeconds = "timer_seconds" }
    }

    private struct Expect: Decodable {
        let title: String
        let meta: String?
        let baseYield: Int
        let yieldWord: String
        let ingredients: [Row]
        let steps: [StepExpect]
        let notes: [String]
        enum CodingKeys: String, CodingKey {
            case title, meta, ingredients, steps, notes
            case baseYield = "base_yield"
            case yieldWord = "yield_word"
        }
    }

    func testPastedTextStructuresAsTheServerDoes() {
        var seen = 0
        forEachCase("passage_import.parse_passage") { (id, args: Args, expect: Expect, tolerance) in
            seen += 1
            let got = PassageParse.parse(args.text, fallbackTitle: args.fallbackTitle)
            XCTAssertEqual(got.title, expect.title, "title — case \(id)")
            XCTAssertEqual(got.meta, expect.meta, "meta — case \(id)")
            XCTAssertEqual(got.baseYield, expect.baseYield, "base_yield — case \(id)")
            XCTAssertEqual(got.yieldWord, expect.yieldWord, "yield_word — case \(id)")
            XCTAssertEqual(got.notes, expect.notes, "notes — case \(id)")

            XCTAssertEqual(got.ingredients.map(\.name), expect.ingredients.map(\.name),
                           "ingredient names — case \(id)")
            XCTAssertEqual(got.ingredients.map(\.unit), expect.ingredients.map(\.unit),
                           "units — case \(id)")
            XCTAssertEqual(got.ingredients.map(\.section), expect.ingredients.map(\.section),
                           "sections — case \(id)")
            for (mine, theirs) in zip(got.ingredients, expect.ingredients) {
                XCTAssertEqual(mine.amount, theirs.amount, accuracy: tolerance ?? 0.0001,
                               "amount of \(theirs.name) — case \(id)")
            }

            XCTAssertEqual(got.steps.map(\.text), expect.steps.map(\.text), "steps — case \(id)")
            XCTAssertEqual(got.steps.map(\.timerSeconds), expect.steps.map(\.timerSeconds),
                           "timers — case \(id)")
        }
        XCTAssertGreaterThan(seen, 5, "the fixture was read")
    }
}
