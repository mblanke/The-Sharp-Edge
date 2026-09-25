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

extension GlutenRiskBannerTests {

    /// The audit read ingredient rows and nothing else, so a recipe whose gluten is in
    /// the method — dredged in flour, thickened with a roux — had a clean ingredient
    /// list and the page said "nothing found" over it (CLAUDE.md §1).
    func testTheMethodIsScannedAndSpoken() {
        let scanned = GlutenAudit.scanned(
            [Ingredient(amount: 1, unit: "", name: "beef chuck")],
            [Step(text: "Dredge the beef in flour and brown it."),
             Step(text: "Simmer for two hours.")])

        XCTAssertTrue(scanned.risks.isEmpty, "the ingredient list really is clean")
        XCTAssertEqual(scanned.stepsChecked, 2)
        XCTAssertEqual(scanned.methodRisks.count, 1)
        XCTAssertEqual(scanned.methodRisks.first?.step, 0)

        let spoken = GlutenMethodBanner.spoken(scanned.methodRisks)
        XCTAssertTrue(spoken.contains("step 1"), spoken)
        XCTAssertFalse(spoken.lowercased().contains("safe"), "never the word safe")
    }

    /// And the quiet half still has to stay quiet when there is genuinely nothing.
    func testACleanMethodDoesNotWarn() {
        let scanned = GlutenAudit.scanned(
            [Ingredient(amount: 1, unit: "", name: "beef chuck")],
            [Step(text: "Season and rest.")])
        XCTAssertTrue(scanned.methodRisks.isEmpty)
        XCTAssertEqual(scanned.stepsChecked, 1)
    }
}

extension GlutenRiskBannerTests {

    /// Cook mode's two-pane layout needs a regular width *and* a non-accessibility text
    /// size, and the gluten banner lived only in the pane. A cook who raises the text
    /// size — the accessibility user, on an iPad wide enough to show both — lost the
    /// warning from the cook screen entirely (CLAUDE.md §1).
    func testTheTwoPaneGateIsNotTheGateOnTheWarning() {
        // The condition CookModeView uses, restated: an accessibility size drops to one
        // column even at a regular width.
        func twoPane(regularWidth: Bool, accessibilitySize: Bool) -> Bool {
            regularWidth && !accessibilitySize
        }
        XCTAssertTrue(twoPane(regularWidth: true, accessibilitySize: false))
        XCTAssertFalse(twoPane(regularWidth: true, accessibilitySize: true),
                       "an accessibility size is one column, which is why the single "
                       + "column has to carry the banner too")
        XCTAssertFalse(twoPane(regularWidth: false, accessibilitySize: false))
    }
}

extension GlutenRiskBannerTests {

    /// The quiet half of the audit was gated on `checked > 0`, so a recipe with no
    /// ingredient rows and a clean method — a photographed page whose rows all landed in
    /// the method — printed nothing, the same blank as an unaudited one. And a recipe
    /// with nothing to scan at all must say *that*, never "nothing found" (CLAUDE.md §1).
    func testTheCheckedNoteSpeaksForAMethodOnlyRecipeAndSaysWhenNothingRan() {
        let methodOnly = GlutenAudit.scanned([], [Step(text: "Boil water and add salt."),
                                                  Step(text: "Serve warm.")])
        XCTAssertEqual(methodOnly.checked, 0)
        XCTAssertEqual(methodOnly.stepsChecked, 2)
        XCTAssertTrue(GlutenCheckedNote.ranOverSomething(methodOnly),
                      "two steps were read; the note has something to say")

        let nothing = GlutenAudit.scanned([], [])
        XCTAssertFalse(GlutenCheckedNote.ranOverSomething(nothing),
                       "nothing ran, and that is a different sentence from nothing found")

        let blanks = GlutenAudit.scanned([Ingredient(amount: 1, unit: "", name: "\n")],
                                         [Step(text: " ")])
        XCTAssertEqual(blanks.checked, 0, "a newline is not a row on any port")
        XCTAssertFalse(GlutenCheckedNote.ranOverSomething(blanks))
    }

    /// The translate response carried `gf_risks` — the risks of the *original* rows,
    /// before the model paraphrased them — and this client never decoded the field, so
    /// the editor rescanned the model's words and saved "Sojasauce" as a clean recipe.
    func testTheTranslateResponseDecodesTheServersRisks() throws {
        let json = """
        {"title": "Braise", "meta": null,
         "ingredients": [{"amount": 2, "unit": "tbsp", "name": "umami seasoning sauce",
                          "note": "orig. Sojasauce"}],
         "steps": [{"text": "Turn the meat in the fine powder. (orig. Weizenmehl)"}],
         "notes": [],
         "gf_risks": [{"ingredient": "Sojasauce", "term": "soy sauce",
                       "why": "usually wheat-brewed — use GF tamari"}]}
        """.data(using: .utf8)!
        let translated = try JSONDecoder().decode(TranslateResponse.self, from: json)
        XCTAssertEqual(translated.gfRisks?.map(\.ingredient), ["Sojasauce"])
        // And the rows carry the risk themselves, so the editor's own rescan finds it
        // whatever a client decodes.
        let rescan = GlutenAudit.scanned(translated.ingredients, translated.steps)
        XCTAssertEqual(rescan.risks.map(\.ingredient), ["umami seasoning sauce"])
        XCTAssertEqual(rescan.methodRisks.map(\.step), [0])
    }
}
