import XCTest
@testable import TheSharpEdge

/// GF is load-bearing (CLAUDE.md §1). In local notebook mode `GlutenAudit` and
/// `Constraints` are the only check between a soy-sauce slip and a plate, so the
/// shared fixtures are their specification.
final class ConstraintsParityTests: XCTestCase {

    struct IngredientsArg: Decodable { let ingredients: [Ingredient] }
    struct RiskOut: Decodable, Equatable { let ingredient: String; let term: String; let why: String }

    struct CodePointArg: Decodable { let code_point: UInt32 }

    /// Python has no `\p{Default_Ignorable_Code_Point}` and writes the ranges out by
    /// hand. This port asks Unicode directly, so these cases are what prove that
    /// transcription — the only reason a hand-written Unicode table is allowed in a
    /// module where GF is load-bearing (CLAUDE.md §1).
    func testSeparatorMatchesTheServer() {
        forEachCase("gf_audit.is_separator") { (id, args: CodePointArg, expect: Bool, _) in
            guard let scalar = Unicode.Scalar(args.code_point) else { return }
            XCTAssertEqual(GlutenAudit.isSeparator(scalar), expect, id)
        }
    }

    func testGlutenScanMatchesTheServer() {
        forEachCase("gf_audit.scan_ingredients") { (id, args: IngredientsArg, expect: [RiskOut], _) in
            let got = GlutenAudit.scan(args.ingredients).map {
                RiskOut(ingredient: $0.ingredient, term: $0.term, why: $0.why)
            }
            XCTAssertEqual(got, expect, id)
        }
    }

    struct RecipeIn: Decodable {
        let gf: Bool?
        let ingredients: [Ingredient]
        let steps: [Step]?
    }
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
                                           steps: args.recipe.steps ?? [],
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

    struct MethodRiskOut: Decodable, Equatable {
        let step: Int; let text: String; let term: String; let why: String
    }
    struct ScannedExpect: Decodable, Equatable {
        let rules: Int
        let checked: Int
        let risks: [RiskOut]
        let steps_checked: Int
        let method_risks: [MethodRiskOut]
        let label_checks: [String]
    }
    struct ScannedArgs: Decodable { let ingredients: [Ingredient]; let steps: [Step] }

    /// "Nothing ran" and "nothing found" are different statements, and a cook with
    /// celiac should not be shown the same thing for both. Nor is "nothing found" over
    /// eleven ingredients the same statement as "nothing found" over the dish.
    func testScannedSaysWhatItChecked() {
        forEachCase("gf_audit.scanned") { (id, args: ScannedArgs, expect: ScannedExpect, _) in
            let got = GlutenAudit.scanned(args.ingredients, args.steps)
            XCTAssertEqual(got.rules, expect.rules, id)
            XCTAssertEqual(got.checked, expect.checked, id)
            // The whole risk, not just its name: the old assertion compared `ingredient`
            // only, so a port could have disagreed about the rule it matched or the
            // reason it gave and still passed.
            XCTAssertEqual(got.risks.map { RiskOut(ingredient: $0.ingredient, term: $0.term,
                                                   why: $0.why) }, expect.risks, id)
            XCTAssertEqual(got.stepsChecked, expect.steps_checked, id)
            XCTAssertEqual(got.methodRisks.map { MethodRiskOut(step: $0.step, text: $0.text,
                                                               term: $0.term, why: $0.why) },
                           expect.method_risks, id)
            XCTAssertEqual(got.labelChecks, expect.label_checks, id)
        }
    }

}
