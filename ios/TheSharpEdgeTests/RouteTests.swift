import XCTest
@testable import TheSharpEdge

/// The `sharpedge://` grammar the widgets, the Live Activity and Shortcuts speak.
/// Pinned because a link that parses to nil opens the app on the welcome screen with
/// no hint of what was asked for.
final class RouteTests: XCTestCase {
    private func parse(_ s: String) -> Route? { Route.parse(URL(string: s)!) }

    func testParsesEveryRoute() {
        XCTAssertEqual(parse("sharpedge://r/goulash"), .recipe("goulash"))
        XCTAssertEqual(parse("sharpedge://cook/goulash?step=3"), .cook("goulash", step: 3))
        XCTAssertEqual(parse("sharpedge://cook/goulash"), .cook("goulash", step: nil))
        XCTAssertEqual(parse("sharpedge://plan"), .plan)
        XCTAssertEqual(parse("sharpedge://shopping"), .shopping)
        XCTAssertEqual(parse("sharpedge://pantry"), .pantry)
    }

    func testSchemeAndHostAreCaseInsensitiveButTheSlugIsNot() {
        XCTAssertEqual(parse("SharpEdge://R/cucumber-salad-thai"), .recipe("cucumber-salad-thai"))
    }

    func testUnknownHostsAndOtherSchemesAreNil() {
        XCTAssertNil(parse("sharpedge://settings"))
        XCTAssertNil(parse("sharpedge://recipe/goulash"))
        XCTAssertNil(parse("https://r/goulash"))
        XCTAssertNil(parse("http://100.110.190.10:3010/r/goulash"))
    }

    func testARouteThatNeedsASlugRefusesToGoWithout() {
        XCTAssertNil(parse("sharpedge://r"))
        XCTAssertNil(parse("sharpedge://r/"))
        XCTAssertNil(parse("sharpedge://cook/?step=2"))
    }

    func testAStepBelowOneOrNotANumberIsDropped() {
        XCTAssertEqual(parse("sharpedge://cook/goulash?step=0"), .cook("goulash", step: nil))
        XCTAssertEqual(parse("sharpedge://cook/goulash?step=-2"), .cook("goulash", step: nil))
        XCTAssertEqual(parse("sharpedge://cook/goulash?step=four"), .cook("goulash", step: nil))
    }

    func testURLsRoundTrip() {
        let routes: [Route] = [.recipe("goulash"), .cook("goulash", step: 3), .cook("stirfry", step: nil),
                               .plan, .shopping, .pantry]
        for route in routes {
            XCTAssertEqual(Route.parse(route.url), route, "\(route.url)")
        }
    }

    func testCookURLIsOneBasedLikeTheWebTray() {
        // The timer store keeps 0-based step indexes; a cook reads "Step 3".
        XCTAssertEqual(Route.cookURL("goulash", stepIndex: 2).absoluteString, "sharpedge://cook/goulash?step=3")
        XCTAssertEqual(Route.cookURL("goulash", stepIndex: nil).absoluteString, "sharpedge://cook/goulash")
        XCTAssertEqual(Route.recipeURL("mango-salsa").absoluteString, "sharpedge://r/mango-salsa")
    }
}
