import XCTest
@testable import TheSharpEdge

/// The tile seed's reference lives in TypeScript (web/src/lib/tile.ts); this port must
/// agree with it so a recipe's tile looks the same in the widget as on the web.
final class TileParityTests: XCTestCase {

    struct SlugArg: Decodable { let slug: String }

    func testTileSeedMatchesTheWebReference() {
        forEachCase("tile.tileSeed") { (id, args: SlugArg, expect: UInt32, _) in
            XCTAssertEqual(Tile.seed(args.slug), expect, id)
        }
    }

    func testVariantIsStableAndInRange() {
        XCTAssertEqual(Tile.variant("goulash"), Tile.variant("goulash"))
        XCTAssertTrue(Tile.variants.contains(Tile.variant("gf-reference")))
    }
}
