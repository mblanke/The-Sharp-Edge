import XCTest
@testable import TheSharpEdge

/// The hand-over contract. `web/src/lib/handoff.ts` is the other half of it and its
/// own tests use these same strings — the two sides have to produce and accept
/// byte-identical links, or a recipe picked up on the other device starts over.
final class HandoffTests: XCTestCase {

    private func url(_ s: String) -> URL { URL(string: s)! }

    // MARK: - Building

    func testARecipeCarriesItsScale() {
        let payload = HandoffPayload(slug: "goulash", yield: 6)
        XCTAssertEqual(payload.query, "yield=6")
        XCTAssertEqual(payload.webPath, "/r/goulash")
        XCTAssertEqual(payload.appURL.absoluteString, "sharpedge://r/goulash?yield=6")
        XCTAssertEqual(payload.webURL(base: url("http://100.110.190.10:3010"))?.absoluteString,
                       "http://100.110.190.10:3010/r/goulash?yield=6")
    }

    func testACookCarriesItsStepAndItsTimers() {
        // The web's own round-trip case, from web/src/lib/handoff.test.ts.
        let payload = HandoffPayload(
            slug: "goulash", yield: 6, step: 3,
            timers: [
                TimerLine(id: "goulash#3", slug: "goulash", title: "Goulash", step: 3,
                          endAt: Date(timeIntervalSince1970: 1_726_600_000), left: 0),
                TimerLine(id: "goulash#5", slug: "goulash", title: "Goulash", step: 5,
                          endAt: nil, left: 540),
            ])
        XCTAssertEqual(payload.query, "yield=6&step=3&t=3%3A1726600000%2C5%3Ap540")
        XCTAssertEqual(payload.webPath, "/r/goulash/cook")
        XCTAssertEqual(payload.webURL(base: url("http://ipad.local:3010"))?.absoluteString,
                       "http://ipad.local:3010/r/goulash/cook?yield=6&step=3&t=3%3A1726600000%2C5%3Ap540")
    }

    func testTheAppLinkTheWebBuildsIsTheAppLinkWeBuild() {
        // web: appLink('goulash', { step: 1, timers: [{ step: 1, endAt: null, left: 90 }] }, true)
        let payload = HandoffPayload(
            slug: "goulash", yield: 1, step: 1,
            timers: [TimerLine(id: "goulash#1", slug: "goulash", title: "", step: 1, endAt: nil, left: 90)])
        // The web omits `yield` when it has none; ours is always a real number, and
        // the extra parameter is one the web's parser reads and the app's ignores.
        XCTAssertTrue(payload.appURL.absoluteString.hasSuffix("step=1&t=1%3Ap90"))
        XCTAssertTrue(payload.appURL.absoluteString.hasPrefix("sharpedge://cook/goulash?"))
    }

    func testATrailingSlashOnTheBaseDoesNotDoubleUp() {
        let payload = HandoffPayload(slug: "pancakes", yield: 2)
        XCTAssertEqual(payload.webURL(base: url("http://host:3010/"))?.absoluteString,
                       "http://host:3010/r/pancakes?yield=2")
    }

    // MARK: - Parsing

    func testRoundTripsThroughItsOwnURL() {
        let payload = HandoffPayload(
            slug: "goulash", yield: 6, step: 3,
            timers: [TimerLine(id: "goulash#3", slug: "goulash", title: "", step: 3,
                               endAt: Date(timeIntervalSince1970: 1_726_600_000), left: 0)])
        let back = HandoffPayload.parse(url: payload.appURL)
        XCTAssertEqual(back?.slug, "goulash")
        XCTAssertEqual(back?.yield, 6)
        XCTAssertEqual(back?.step, 3)
        XCTAssertEqual(back?.timers.map(\.step), [3])
        XCTAssertEqual(back?.timers.first?.endAt, Date(timeIntervalSince1970: 1_726_600_000))
    }

    func testReadsTheWebsLinks() {
        let fromWeb = HandoffPayload.parse(url: url("http://100.110.190.10:3010/r/goulash/cook?yield=6&step=3&t=3%3A1726600000%2C5%3Ap540"))
        XCTAssertEqual(fromWeb?.slug, "goulash")
        XCTAssertEqual(fromWeb?.yield, 6)
        XCTAssertEqual(fromWeb?.step, 3)
        XCTAssertEqual(fromWeb?.timers.map(\.step), [3, 5])
        XCTAssertNil(fromWeb?.timers[1].endAt, "a paused timer arrives paused")
        XCTAssertEqual(fromWeb?.timers[1].left, 540)

        // Unescaped colons and commas decode the same — a hand-typed link works.
        let plain = HandoffPayload.parse(url: url("http://host:3010/r/goulash/cook?step=2&t=1:1726600000"))
        XCTAssertEqual(plain?.timers.first?.endAt, Date(timeIntervalSince1970: 1_726_600_000))
        XCTAssertEqual(plain?.step, 2)
    }

    func testAPlainRecipeLinkIsAHandOverWithNothingExtra() {
        let payload = HandoffPayload.parse(url: url("sharpedge://r/mango-salsa"))
        XCTAssertEqual(payload?.slug, "mango-salsa")
        XCTAssertEqual(payload?.yield, 1)
        XCTAssertNil(payload?.step)
        XCTAssertEqual(payload?.timers, [])
    }

    func testAStepOnlyMeansSomethingInCookMode() {
        // /r/<slug>?step=3 is not a cook — the web builds the step into the cook path.
        XCTAssertNil(HandoffPayload.parse(url: url("sharpedge://r/goulash?yield=6&step=3"))?.step)
        XCTAssertEqual(HandoffPayload.parse(url: url("sharpedge://cook/goulash?step=3"))?.step, 3)
    }

    func testJunkIsDroppedEntryByEntryAndNeverLosesTheRecipe() {
        // The web's leniency case, one for one.
        let payload = HandoffPayload.parse(url: url("sharpedge://cook/goulash?yield=-2&step=x&t=a:b,3:,4:p-1,:12,5:0"))
        XCTAssertEqual(payload?.slug, "goulash", "a broken query still opens the recipe")
        XCTAssertEqual(payload?.yield, 1, "never below one serving")
        XCTAssertNil(payload?.step)
        XCTAssertEqual(payload?.timers, [])

        XCTAssertEqual(HandoffPayload.parse(url: url("sharpedge://cook/goulash?yield=0"))?.yield, 1)
        XCTAssertNil(HandoffPayload.parse(url: url("sharpedge://cook/goulash?step=0"))?.step)
    }

    func testLinksThatAreNotRecipesAreNotHandOvers() {
        XCTAssertNil(HandoffPayload.parse(url: url("sharpedge://plan")))
        XCTAssertNil(HandoffPayload.parse(url: url("sharpedge://shopping")))
        XCTAssertNil(HandoffPayload.parse(url: url("sharpedge://r/")))
        XCTAssertNil(HandoffPayload.parse(url: url("http://100.110.190.10:3010/library")))
    }

    // MARK: - Activities

    func testTheActivityCarriesThePayloadAndTheBareSlugBeside() throws {
        let payload = HandoffPayload(
            slug: "goulash", yield: 12, step: 4,
            timers: [TimerLine(id: "goulash#3", slug: "goulash", title: "Goulash", step: 3,
                               endAt: Date(timeIntervalSince1970: 1_726_600_000), left: 1800, total: 5400)])
        let activity = SpotlightIndex.activity(payload, title: "Goulash",
                                               webURL: payload.webURL(base: URL(string: "http://host:3010")))
        XCTAssertEqual(activity.userInfo?[HandoffPayload.slugKey] as? String, "goulash",
                       "an older build reads this key and only this key")
        XCTAssertTrue(activity.isEligibleForHandoff)

        let back = try XCTUnwrap(HandoffPayload.parse(activity: activity))
        XCTAssertEqual(back, payload, "including the timer's length, which the URL cannot carry")
    }

    func testAnActivityFromAnOlderBuildStillOpensTheRecipe() {
        let old = NSUserActivity(activityType: SpotlightIndex.activityType)
        old.userInfo = ["slug": "pancakes"]
        let payload = HandoffPayload.parse(activity: old)
        XCTAssertEqual(payload?.slug, "pancakes")
        XCTAssertEqual(payload?.yield, 1)
        XCTAssertEqual(payload?.timers, [])
    }

    func testAnActivityWithNothingButAWebURLFallsBackToIt() {
        let activity = NSUserActivity(activityType: SpotlightIndex.activityType)
        activity.webpageURL = url("http://host:3010/r/goulash?yield=8")
        XCTAssertEqual(HandoffPayload.parse(activity: activity)?.yield, 8)

        let empty = NSUserActivity(activityType: SpotlightIndex.activityType)
        XCTAssertNil(HandoffPayload.parse(activity: empty))
    }

    // MARK: - Where the web app is

    func testTheWebAppIsTheApiHostOnTheWebPort() {
        // CLAUDE.md §2: compose publishes web on 3010 and the API on 8010.
        XCTAssertEqual(HandoffWeb.base(apiBase: url("http://100.110.190.10:8010"))?.absoluteString,
                       "http://100.110.190.10:3010")
        // Anything else is left alone: a guess would be worse than no browser link.
        XCTAssertEqual(HandoffWeb.base(apiBase: url("https://kitchen.example:9000"))?.absoluteString,
                       "https://kitchen.example:9000")
        XCTAssertNil(HandoffWeb.base(apiBase: nil))
    }
}

/// `total` joined the query shape so a paused hand-over is not read as idle on arrival.
extension HandoffTests {

    func testAPausedTimerCarriesItsLength() {
        let payload = HandoffPayload(
            slug: "goulash", yield: 6, step: 4,
            timers: [TimerLine(id: "", slug: "goulash", title: "", step: 3,
                               endAt: nil, left: 540, total: 1200)])

        let query = payload.query

        // Percent-encoded because `URLSearchParams` encodes `:`, and the two sides emit
        // the same bytes on purpose — see `escape` in Handoff.swift.
        XCTAssertTrue(query.contains("t=3%3Ap540%3A1200"), query)
    }

    func testALengthSurvivesTheRoundTrip() {
        let lines = HandoffPayload.parseTimers("3:p540:1200", slug: "goulash")

        XCTAssertEqual(lines.count, 1)
        XCTAssertEqual(lines.first?.left, 540)
        XCTAssertEqual(lines.first?.total, 1200)
    }

    func testALinkFromBeforeTheLengthExistedStillOpens() {
        let lines = HandoffPayload.parseTimers("3:p540", slug: "goulash")

        XCTAssertEqual(lines.count, 1)
        XCTAssertEqual(lines.first?.left, 540)
        XCTAssertNil(lines.first?.total)
    }

    func testABadLengthCostsTheLengthAndNotTheTimer() {
        let lines = HandoffPayload.parseTimers("3:p540:nonsense", slug: "goulash")

        XCTAssertEqual(lines.count, 1)
        XCTAssertNil(lines.first?.total)
    }
}
