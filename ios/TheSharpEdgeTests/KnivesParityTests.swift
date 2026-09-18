import XCTest
@testable import TheSharpEdge

/// `Knives` tells the iPad when a knife is due for the stones with no server in the
/// loop (local notebook mode), so the shared fixtures are its specification.
final class KnivesParityTests: XCTestCase {

    struct SteelArgs: Decodable { let steel: String? }

    func testSteelFamilyMatchesTheServer() {
        forEachCase("knives.steel_family") { (id, args: SteelArgs, expect: String, _) in
            XCTAssertEqual(Knives.steelFamily(args.steel), expect, id)
        }
    }

    struct KnifeIn: Decodable { let steel: String? }
    struct SessionIn: Decodable { let at: String; let kind: String }
    struct StatusArgs: Decodable {
        let knife: KnifeIn
        let sessions: [SessionIn]
        let today: String
        let cooks_since_sharpen: Int
    }
    struct StatusOut: Decodable {
        let family: String
        let interval_days: Int
        let sharpen_due: Bool
        let hone_due: Bool
        let days_since_sharpen: Int?
        let days_since_hone: Int?
        let next_sharpen_in_days: Int?
    }

    func testStatusMatchesTheServer() {
        forEachCase("knives.status") { (id, args: StatusArgs, expect: StatusOut, _) in
            let got = try XCTUnwrap(Knives.status(steel: args.knife.steel,
                                                  sessions: args.sessions.map { .init(at: $0.at, kind: $0.kind) },
                                                  today: args.today,
                                                  cooksSinceSharpen: args.cooks_since_sharpen), id)
            // Reason strings are UI text and are not pinned across languages.
            XCTAssertEqual(got.family, expect.family, id)
            XCTAssertEqual(got.intervalDays, expect.interval_days, id)
            XCTAssertEqual(got.sharpenDue, expect.sharpen_due, id)
            XCTAssertEqual(got.honeDue, expect.hone_due, id)
            XCTAssertEqual(got.daysSinceSharpen, expect.days_since_sharpen, id)
            XCTAssertEqual(got.daysSinceHone, expect.days_since_hone, id)
            XCTAssertEqual(got.nextSharpenInDays, expect.next_sharpen_in_days, id)
        }
    }

    func testBadTodayIsNil() {
        XCTAssertNil(Knives.status(steel: nil, sessions: [], today: "yesterday"))
    }
}
