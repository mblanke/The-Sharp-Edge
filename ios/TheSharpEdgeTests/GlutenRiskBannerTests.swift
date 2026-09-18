import XCTest
@testable import TheSharpEdge

/// `GlutenAudit` was ported, fixture-pinned and held to the server case for case — and
/// read by nothing but `Constraints`. These cover the part that puts it on screen.
final class GlutenRiskBannerTests: XCTestCase {

    private func ing(_ name: String, note: String? = nil) -> Ingredient {
        Ingredient(amount: 1, unit: "", name: name, note: note, section: nil)
    }

    func testTheWarningNamesEveryFlaggedIngredient() {
        let risks = GlutenAudit.scan([
            ing("soy sauce"),
            ing("olive oil"),
            ing("pearl barley"),
        ])
        XCTAssertEqual(GlutenRiskBanner.shortNames(risks), ["soy sauce", "pearl barley"])
    }

    func testPreparationAfterACommaIsDropped() {
        // Matches the web's `name.split(',')[0]` so the two warnings read alike.
        let risks = GlutenAudit.scan([ing("soy sauce, low sodium")])
        XCTAssertEqual(GlutenRiskBanner.shortNames(risks), ["soy sauce"])
    }

    func testTheSameIngredientIsNamedOnce() {
        let risks = GlutenAudit.scan([ing("soy sauce, dark"), ing("soy sauce, light")])
        XCTAssertEqual(GlutenRiskBanner.shortNames(risks), ["soy sauce"])
    }

    func testACleanRecipeSaysNothing() {
        let risks = GlutenAudit.scan([ing("gluten-free tamari"), ing("rice")])
        XCTAssertTrue(risks.isEmpty)
        XCTAssertTrue(GlutenRiskBanner.shortNames(risks).isEmpty)
    }

    /// The invisible-character case that failed a celiac on the iPad once already: a
    /// trailing zero-width space suppressed the word boundary in ICU, so `\bbarley\b`
    /// matched on the server and not here. It is found now — and the warning names it
    /// without the invisible, so a cook reads "pearl barley" and not a ghost character.
    func testAnInvisibleCharacterIsStillFoundAndNamedCleanly() {
        let risks = GlutenAudit.scan([ing("pearl barley\u{200b}")])
        XCTAssertEqual(risks.count, 1, "an invisible character must not hide gluten")
        XCTAssertEqual(GlutenRiskBanner.shortNames(risks), ["pearl barley"])
    }
}
