import XCTest
@testable import TheSharpEdge

/// `MenuGrammar` checks a composed menu on the iPad with no server in the loop (local
/// notebook mode), so the shared fixtures are its specification.
final class MenuGrammarParityTests: XCTestCase {

    struct StepIn: Decodable { let text: String }
    struct DishIn: Decodable {
        let slug: String?
        let title: String?
        let category: String?
        let gf: Bool?
        let ingredients: [Ingredient]?
        let steps: [StepIn]?
        let make_ahead: Bool?

        var dish: MenuGrammar.Dish {
            MenuGrammar.Dish(slug: slug ?? "", title: title ?? "", category: category ?? "", gf: gf ?? false,
                             ingredients: ingredients ?? [], steps: (steps ?? []).map(\.text), makeAhead: make_ahead)
        }
    }
    struct FactsOut: Decodable {
        let protein: String?
        let technique: String?
        let heat: String
        let make_ahead: Bool
    }

    private func facts(_ f: FactsOut) -> MenuGrammar.Facts {
        MenuGrammar.Facts(protein: f.protein, technique: f.technique,
                          heat: MenuGrammar.Heat(rawValue: f.heat) ?? .none, makeAhead: f.make_ahead)
    }

    struct ClassifyArgs: Decodable { let recipe: DishIn }

    func testClassifyMatchesTheServer() {
        forEachCase("menu_grammar.classify") { (id, args: ClassifyArgs, expect: FactsOut, _) in
            XCTAssertEqual(MenuGrammar.classify(args.recipe.dish), facts(expect), id)
        }
    }

    struct SlotIn: Decodable { let type: String; let portion: String; let label: String? }
    struct CourseIn: Decodable { let slot: SlotIn; let recipe: DishIn }
    struct DinerIn: Decodable { let name: String; let constraints: [String] }
    struct EquipmentIn: Decodable { let ovens: Int?; let burners: Int? }
    struct CheckArgs: Decodable {
        let courses: [CourseIn]
        let diners: [DinerIn]
        let equipment: EquipmentIn
        let make_ahead: String
    }
    struct IssueOut: Decodable, Equatable { let code: String; let severity: String; let index: Int? }
    struct CheckOut: Decodable { let score: Int; let issues: [IssueOut]; let courses: [FactsOut] }

    func testCheckMatchesTheServer() {
        forEachCase("menu_grammar.check") { (id, args: CheckArgs, expect: CheckOut, _) in
            let courses = args.courses.map {
                MenuGrammar.Course(slot: MenuStructure.Slot(type: $0.slot.type, portion: $0.slot.portion, label: $0.slot.label),
                                   recipe: $0.recipe.dish)
            }
            let diners = args.diners.map { Constraints.Diner(name: $0.name, constraints: $0.constraints) }
            let equipment = MenuGrammar.Equipment(ovens: args.equipment.ovens ?? 1, burners: args.equipment.burners ?? 4)
            let got = MenuGrammar.check(courses, diners: diners, equipment: equipment, makeAhead: args.make_ahead)
            XCTAssertEqual(got.score, expect.score, id)
            // Messages are UI text and are not pinned across languages.
            let issues = got.issues.map { IssueOut(code: $0.code, severity: $0.severity.rawValue, index: $0.index) }
            XCTAssertEqual(issues, expect.issues, id)
            XCTAssertEqual(got.courses, expect.courses.map(facts), id)
        }
    }

    struct ServingsArgs: Decodable { let portion: String; let diners: Int }

    func testServingsForMatchesTheServer() {
        forEachCase("menu_grammar.servings_for") { (id, args: ServingsArgs, expect: Int, _) in
            XCTAssertEqual(MenuGrammar.servingsFor(args.portion, diners: args.diners), expect, id)
        }
    }
}
