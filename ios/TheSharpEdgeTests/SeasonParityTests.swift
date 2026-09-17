import XCTest
@testable import TheSharpEdge

/// `Season` tells the planner what is good this month on the iPad with no server in
/// the loop (local notebook mode), so the shared fixtures are its specification.
final class SeasonParityTests: XCTestCase {

    struct InSeasonArgs: Decodable { let name: String; let month: Int; let region: String }

    func testInSeasonMatchesTheServer() {
        forEachCase("season.in_season") { (id, args: InSeasonArgs, expect: Bool?, _) in
            XCTAssertEqual(Season.inSeason(args.name, month: args.month, region: args.region), expect, id)
        }
    }

    struct ScoreArgs: Decodable { let ingredients: [Ingredient]; let month: Int; let region: String }
    struct ScoreOut: Decodable {
        let inCount: Int
        let out: Int
        let unknown: Int
        let out_names: [String]
        enum CodingKeys: String, CodingKey { case inCount = "in", out, unknown, out_names }
    }

    func testScoreMatchesTheServer() {
        forEachCase("season.score") { (id, args: ScoreArgs, expect: ScoreOut, _) in
            let got = Season.score(args.ingredients, month: args.month, region: args.region)
            XCTAssertEqual(got, Season.Score(inSeason: expect.inCount, out: expect.out,
                                             unknown: expect.unknown, outNames: expect.out_names), id)
        }
    }

    struct MonthArgs: Decodable { let month: Int; let region: String }

    func testWhatsGoodMatchesTheServer() {
        forEachCase("season.whats_good") { (id, args: MonthArgs, expect: [String], _) in
            XCTAssertEqual(Season.whatsGood(month: args.month, region: args.region), expect, id)
        }
    }
}
