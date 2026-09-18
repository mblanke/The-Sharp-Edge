import XCTest
@testable import TheSharpEdge

/// The Live Activity's contract with the app: the content state is the whole
/// message from the timer store to the lock screen, so it has to round-trip, and the
/// bridge's mapping from a `CookTimer` has to be the timer's own wall clock.
@MainActor
final class LiveActivityTests: XCTestCase {
    private let now = Date(timeIntervalSince1970: 1_700_000_000)

    func testContentStateRoundTripsThroughJSON() throws {
        let states = [
            CookTimerAttributes.ContentState(endAt: now.addingTimeInterval(600), left: 600, fired: false),
            CookTimerAttributes.ContentState(endAt: nil, left: 90, fired: false),
            CookTimerAttributes.ContentState(endAt: now, left: 0, fired: true),
        ]
        for state in states {
            let data = try JSONEncoder().encode(state)
            let back = try JSONDecoder().decode(CookTimerAttributes.ContentState.self, from: data)
            XCTAssertEqual(back, state)
        }
        XCTAssertNil(try JSONDecoder().decode(CookTimerAttributes.ContentState.self,
                                              from: JSONEncoder().encode(states[1])).endAt,
                     "a paused timer stays paused across the boundary")
    }

    func testAttributesRoundTripThroughJSON() throws {
        let attrs = CookTimerAttributes(timerId: "goulash#3", slug: "goulash", title: "Goulash",
                                        step: 3, stepCount: 5, total: 5400)
        let data = try JSONEncoder().encode(attrs)
        let back = try JSONDecoder().decode(CookTimerAttributes.self, from: data)
        XCTAssertEqual(back.timerId, "goulash#3")
        XCTAssertEqual(back.slug, "goulash")
        XCTAssertEqual(back.title, "Goulash")
        XCTAssertEqual(back.step, 3)
        XCTAssertEqual(back.stepCount, 5)
        XCTAssertEqual(back.total, 5400)
    }

    func testTheBridgeMapsATimerOntoItsActivity() {
        let running = CookTimer(slug: "goulash", title: "Goulash", step: 3, stepCount: 5, total: 2400,
                                endAt: now.addingTimeInterval(1800), left: 2400)
        let attrs = LiveActivityBridge.attributes(for: running)
        XCTAssertEqual(attrs.timerId, running.id)
        XCTAssertEqual(attrs.step, 3)
        XCTAssertEqual(attrs.stepCount, 5)
        XCTAssertEqual(attrs.total, 2400)

        let state = LiveActivityBridge.state(for: running, at: now)
        XCTAssertEqual(state.endAt, now.addingTimeInterval(1800))
        XCTAssertEqual(state.left, 1800, "left is what is left now, not what was left when it started")
        XCTAssertFalse(state.fired)

        let paused = CookTimer(slug: "goulash", title: "Goulash", step: 3, total: 2400, endAt: nil, left: 90)
        let pausedState = LiveActivityBridge.state(for: paused, at: now)
        XCTAssertNil(pausedState.endAt)
        XCTAssertEqual(pausedState.left, 90)
    }

    func testTheCountdownReadsTheSameEverywhere() {
        XCTAssertEqual(TimerFormat.countdown(0), "0:00")
        XCTAssertEqual(TimerFormat.countdown(0.4), "0:01")
        XCTAssertEqual(TimerFormat.countdown(90), "1:30")
        XCTAssertEqual(TimerFormat.countdown(3661), "1:01:01")
        for s in [0, 0.4, 59.9, 90, 3599, 3661] as [TimeInterval] {
            XCTAssertEqual(CookTimerView.timeString(s), TimerFormat.countdown(s))
        }
    }
}
