import XCTest
@testable import TheSharpEdge

/// Cook mode's side pane on an iPad: which ingredients a step names.
final class StepIngredientsTests: XCTestCase {
    private let rows = ScalingEngine.scale([
        Ingredient(amount: 500, unit: "g", name: "beef chuck"),
        Ingredient(amount: 2, unit: "tbsp", name: "sweet paprika"),
        Ingredient(amount: 1, unit: "", name: "large onion"),
        Ingredient(amount: 0, unit: "", name: "salt"),
        Ingredient(amount: 200, unit: "ml", name: "crème fraîche"),
    ], baseYield: 4, targetYield: 4)

    func testFindsIngredientsNamedInTheStep() {
        let hit = StepIngredients.mentioned(in: "Brown the beef in batches, then soften the onion.", rows: rows)
        XCTAssertEqual(hit.map(\.name), ["beef chuck", "large onion"], "recipe order, not step order")
    }

    func testMatchesTheWholeNameOrItsFirstRealWordAndIgnoresAccents() {
        XCTAssertEqual(StepIngredients.mentioned(in: "Stir in the sweet paprika off the heat.", rows: rows).map(\.name),
                       ["sweet paprika"])
        XCTAssertEqual(StepIngredients.mentioned(in: "Finish with creme fraiche.", rows: rows).map(\.name),
                       ["crème fraîche"])
    }

    func testDescriptorsAndShortWordsDoNotMatchOnTheirOwn() {
        // "large" is a descriptor, "salt" is only four letters and does appear, "Serve" names nothing.
        XCTAssertEqual(StepIngredients.mentioned(in: "Cut into large pieces.", rows: rows).map(\.name), [])
        XCTAssertEqual(StepIngredients.mentioned(in: "Season with salt.", rows: rows).map(\.name), ["salt"])
        XCTAssertEqual(StepIngredients.mentioned(in: "Serve.", rows: rows), [])
        XCTAssertEqual(StepIngredients.mentioned(in: "", rows: rows), [])
    }
}
