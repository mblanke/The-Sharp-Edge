import XCTest
@testable import TheSharpEdge

/// GF is load-bearing (CLAUDE.md §1). In local notebook mode `GlutenAudit` and
/// `Constraints` are the only check between a soy-sauce slip and a plate, so the
/// shared fixtures are their specification.
final class ConstraintsParityTests: XCTestCase {

    struct IngredientsArg: Decodable { let ingredients: [Ingredient] }
    struct RiskOut: Decodable, Equatable { let ingredient: String; let term: String; let why: String }

    func testGlutenScanMatchesTheServer() {
        forEachCase("gf_audit.scan_ingredients") { (id, args: IngredientsArg, expect: [RiskOut], _) in
            let got = GlutenAudit.scan(args.ingredients).map {
                RiskOut(ingredient: $0.ingredient, term: $0.term, why: $0.why)
            }
            XCTAssertEqual(got, expect, id)
        }
    }

    struct RecipeIn: Decodable { let gf: Bool?; let ingredients: [Ingredient] }
    struct EvalArgs: Decodable { let recipe: RecipeIn; let constraints: [String] }
    struct IssueOut: Decodable, Equatable {
        let constraint: String
        let ingredient: String?
        let term: String?
        let reason: String
        let severity: String
    }
    struct ResultOut: Decodable { let verdict: String; let issues: [IssueOut] }

    func testEvaluateMatchesTheServer() {
        forEachCase("constraints.evaluate") { (id, args: EvalArgs, expect: ResultOut, _) in
            let got = Constraints.evaluate(gf: args.recipe.gf ?? false,
                                           ingredients: args.recipe.ingredients,
                                           constraints: args.constraints)
            XCTAssertEqual(got.verdict.rawValue, expect.verdict, id)
            let issues = got.issues.map {
                IssueOut(constraint: $0.constraint, ingredient: $0.ingredient, term: $0.term,
                         reason: $0.reason, severity: $0.severity.rawValue)
            }
            XCTAssertEqual(issues, expect.issues, id)
        }
    }

    func testDinersAreNamedOnEachIssue() {
        let ings = [Ingredient(amount: 1, unit: "", name: "shrimp"), Ingredient(amount: 1, unit: "", name: "beef")]
        let r = Constraints.evaluate(gf: true, ingredients: ings, diners: [
            .init(name: "A", constraints: ["shellfish_free"]),
            .init(name: "B", constraints: ["vegetarian"]),
            .init(name: "C", constraints: ["shellfish_free", "keto"]),
        ])
        XCTAssertEqual(r.verdict, .fail)
        XCTAssertEqual(r.issues.first { $0.constraint == "shellfish_free" }?.diners, ["A", "C"])
        XCTAssertEqual(r.issues.first { $0.constraint == "vegetarian" }?.diners, ["B"])
    }

    struct ScannedExpect: Decodable, Equatable {
        let rules: Int
        let checked: Int
        let risks: [RiskOut]
    }

    /// "Nothing ran" and "nothing found" are different statements, and a cook with
    /// celiac should not be shown the same thing for both.
    func testScannedSaysWhatItChecked() {
        forEachCase("gf_audit.scanned") { (id, args: IngredientsArg, expect: ScannedExpect, _) in
            let got = GlutenAudit.scanned(args.ingredients)
            XCTAssertEqual(got.rules, expect.rules, id)
            XCTAssertEqual(got.checked, expect.checked, id)
            XCTAssertEqual(got.risks.map(\.ingredient), expect.risks.map(\.ingredient), id)
        }
    }

}
