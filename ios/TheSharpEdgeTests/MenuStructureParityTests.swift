import XCTest
@testable import TheSharpEdge

/// `MenuStructure` lays a service out on the iPad with no server in the loop (local
/// notebook mode), so the shared fixtures are its specification, not a regression net.
final class MenuStructureParityTests: XCTestCase {

    struct NArg: Decodable { let n: Int }
    struct SlotOut: Decodable, Equatable {
        let type: String
        let portion: String
        let label: String?
    }

    private func slots(_ out: [SlotOut]) -> [MenuStructure.Slot] {
        out.map { MenuStructure.Slot(type: $0.type, portion: $0.portion, label: $0.label) }
    }

    func testDefaultStructureMatchesTheServer() {
        forEachCase("menu_structure.default_structure") { (id, args: NArg, expect: [SlotOut], _) in
            let got = try XCTUnwrap(MenuStructure.defaultStructure(args.n), id)
            XCTAssertEqual(got, slots(expect), id)
        }
    }

    struct PortionArgs: Decodable { let type: String; let n: Int }
    struct PortionExpect: Decodable { let portion: String; let factor: Double }

    func testPortionForMatchesTheServer() {
        forEachCase("menu_structure.portion_for") { (id, args: PortionArgs, expect: PortionExpect, tol) in
            let portion = try XCTUnwrap(MenuStructure.portionFor(args.type, n: args.n), id)
            XCTAssertEqual(portion, expect.portion, id)
            let factor = try XCTUnwrap(MenuStructure.portionFactor(portion), id)
            XCTAssertEqual(factor, expect.factor, accuracy: tol ?? 0.001, id)
        }
    }

    struct QuantifyArgs: Decodable {
        let n: Int
        let counts: [String: Int]
        let labels: [String: String]
    }

    func testQuantifyMatchesTheServer() {
        forEachCase("menu_structure.quantify") { (id, args: QuantifyArgs, expect: [SlotOut], _) in
            let got = MenuStructure.quantify(n: args.n, counts: args.counts, labels: args.labels)
            XCTAssertEqual(got, slots(expect), id)
        }
    }

    struct TypeOnly: Decodable { let type: String }
    struct ValidateArgs: Decodable { let n: Int; let slots: [TypeOnly] }
    struct IssueOut: Decodable, Equatable {
        let code: String
        let severity: String
        let index: Int?
    }

    func testValidateMatchesTheServer() {
        forEachCase("menu_structure.validate") { (id, args: ValidateArgs, expect: [IssueOut], _) in
            let input = args.slots.map { MenuStructure.Slot(type: $0.type, portion: "") }
            let got = MenuStructure.validate(n: args.n, slots: input).map {
                IssueOut(code: $0.code, severity: $0.severity.rawValue, index: $0.index)
            }
            // Messages are UI text and are not pinned across languages.
            XCTAssertEqual(got, expect, id)
        }
    }

    func testEveryDefaultIsValidAndRoundTripsThroughItsCounts() throws {
        for n in 1...MenuStructure.maxCourses {
            let base = try XCTUnwrap(MenuStructure.defaultStructure(n))
            XCTAssertEqual(base.count, n)
            XCTAssertTrue(MenuStructure.validate(n: n, slots: base).isEmpty, "\(n) courses")
            XCTAssertEqual(MenuStructure.quantify(n: n, counts: MenuStructure.countsOf(base)), base)
        }
        XCTAssertNil(MenuStructure.defaultStructure(0))
        XCTAssertNil(MenuStructure.defaultStructure(MenuStructure.maxCourses + 1))
    }
}
