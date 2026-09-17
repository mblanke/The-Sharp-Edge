import XCTest
@testable import TheSharpEdge

/// `Substitutions` answers "what can I use instead" on the iPad with no server in the
/// loop (local notebook mode), so the shared fixtures are its specification.
final class SubstitutionsParityTests: XCTestCase {

    struct OptionOut: Decodable, Equatable {
        let name: String
        let ratio: String
        let note: String
        let avoid: [String]
    }
    struct MatchOut: Decodable { let term: String; let options: [OptionOut] }

    private func out(_ m: Substitutions.Match?) -> (String, [OptionOut])? {
        m.map { ($0.term, $0.options.map { OptionOut(name: $0.name, ratio: $0.ratio, note: $0.note, avoid: $0.avoid) }) }
    }

    private func assertMatch(_ got: Substitutions.Match?, _ expect: MatchOut?, _ id: String) {
        switch (out(got), expect) {
        case let (g?, w?):
            XCTAssertEqual(g.0, w.term, id)
            XCTAssertEqual(g.1, w.options, id)
        case (nil, nil): break
        default: XCTFail("\(id): got \(String(describing: got)) want \(String(describing: expect))")
        }
    }

    struct NameArgs: Decodable { let name: String }

    func testLookupMatchesTheServer() {
        forEachCase("substitutions.lookup") { (id, args: NameArgs, expect: MatchOut?, _) in
            assertMatch(Substitutions.lookup(args.name), expect, id)
        }
    }

    struct ConstrainedArgs: Decodable { let name: String; let constraints: [String] }

    func testForConstraintsMatchesTheServer() {
        forEachCase("substitutions.for_constraints") { (id, args: ConstrainedArgs, expect: MatchOut?, _) in
            assertMatch(Substitutions.forConstraints(args.name, constraints: args.constraints), expect, id)
        }
    }

    func testEquipmentMatchesTheServer() {
        forEachCase("substitutions.equipment") { (id, args: NameArgs, expect: MatchOut?, _) in
            assertMatch(Substitutions.equipmentLookup(args.name), expect, id)
        }
    }
}
