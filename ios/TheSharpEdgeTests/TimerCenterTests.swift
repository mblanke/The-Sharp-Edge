import XCTest
@testable import TheSharpEdge

/// The timer math the cook acts on. Injected clock, scratch UserDefaults, no ticker,
/// and a spy in place of the notification centre.
@MainActor
final class TimerCenterTests: XCTestCase {
    private final class SpyNotifier: TimerNotifier {
        var scheduled: [(String, Date)] = []
        var cancelled: [String] = []
        var authorizations = 0
        func requestAuthorization() { authorizations += 1 }
        func schedule(_ timer: CookTimer, at fireDate: Date) { scheduled.append((timer.id, fireDate)) }
        func cancel(id: String) { cancelled.append(id) }
    }

    /// Records what the lock screen was told, so the banner's lifecycle is pinned
    /// without ActivityKit ever being touched.
    private final class SpyActivityBridge: TimerActivityBridge {
        enum Call: Equatable {
            case start(String)
            case update(String)
            case end(String, fired: Bool)
        }
        var calls: [Call] = []
        func start(_ timer: CookTimer) { calls.append(.start(timer.id)) }
        func update(_ timer: CookTimer) { calls.append(.update(timer.id)) }
        func end(_ timer: CookTimer, fired: Bool) { calls.append(.end(timer.id, fired: fired)) }
    }

    private var now = Date(timeIntervalSince1970: 1_000_000)
    private var defaults: UserDefaults!
    /// Stands in for `.standard`: the real one on this simulator may hold a list from
    /// an earlier build, which the migration would pull into every test.
    private var legacy: UserDefaults!
    private var spy: SpyNotifier!
    private var activity: SpyActivityBridge!
    private var suites: [String] = []

    override func setUp() {
        super.setUp()
        defaults = freshSuite()
        legacy = freshSuite()
        spy = SpyNotifier()
        activity = SpyActivityBridge()
    }

    override func tearDown() {
        suites.forEach { UserDefaults(suiteName: $0)?.removePersistentDomain(forName: $0) }
        super.tearDown()
    }

    private func freshSuite() -> UserDefaults {
        let name = "TimerCenterTests.\(UUID().uuidString)"
        suites.append(name)
        let d = UserDefaults(suiteName: name)!
        d.removePersistentDomain(forName: name)
        return d
    }

    private func makeCenter(snapshotURL: URL? = nil) -> TimerCenter {
        TimerCenter(clock: { self.now }, defaults: defaults, legacy: legacy, notifier: spy,
                    activity: activity, snapshotURL: snapshotURL, ticking: false)
    }

    func testLoadsFromTheInjectedSuiteAndMigratesTheOldStandardKeyOnce() throws {
        // An older build left a running timer under the old key in `.standard`.
        let old = [CookTimer(slug: "goulash", title: "Goulash", step: 4, total: 2400,
                             endAt: now.addingTimeInterval(1800), left: 2400)]
        legacy.set(try JSONEncoder().encode(old), forKey: TimerCenter.storageKey)

        let c = makeCenter()
        XCTAssertEqual(c.timer(slug: "goulash", step: 4)?.remaining(at: now), 1800)
        XCTAssertNotNil(defaults.data(forKey: TimerCenter.storageKey), "moved into the App Group suite")
        XCTAssertNil(legacy.data(forKey: TimerCenter.storageKey), "and removed from the old place")

        // Once the suite has a list of its own, a stale copy under the old key must
        // not win a second time — even if it is a longer list.
        c.remove(id: CookTimer.id(slug: "goulash", step: 4))
        legacy.set(try JSONEncoder().encode(old), forKey: TimerCenter.storageKey)
        let again = makeCenter()
        XCTAssertNil(again.timer(slug: "goulash", step: 4))
        XCTAssertNotNil(legacy.data(forKey: TimerCenter.storageKey), "left alone: nothing was migrated")
    }

    func testSavingPublishesTheWidgetSnapshotWithoutTouchingTonight() throws {
        let url = FileManager.default.temporaryDirectory
            .appendingPathComponent("timer-snapshot-\(UUID().uuidString).json")
        defer { try? FileManager.default.removeItem(at: url) }
        let tonight = [PlanLine(slug: "goulash", title: "Goulash", meal: "dinner", date: "2026-09-17")]
        WidgetSnapshot.write(WidgetSnapshot(writtenAt: now, mode: "local", tonight: tonight, timers: []), to: url)

        let c = makeCenter(snapshotURL: url)
        let t = c.ensure(slug: "goulash", title: "Goulash", step: 4, total: 2400)
        c.start(id: t.id)

        let snap = try XCTUnwrap(WidgetSnapshot.read(from: url))
        XCTAssertEqual(snap.timers.map(\.id), ["goulash#4"])
        XCTAssertEqual(snap.timers[0].endAt, now.addingTimeInterval(2400))
        XCTAssertEqual(snap.timers[0].step, 4)
        XCTAssertEqual(snap.tonight, tonight, "the plan's field is not the timer store's to erase")

        c.remove(id: t.id)
        XCTAssertEqual(WidgetSnapshot.read(from: url)?.timers, [])
    }

    func testCountsDownOnWallClockAndSurvivesPauseResume() {
        let c = makeCenter()
        let t = c.ensure(slug: "stirfry", title: "Stir-fry", step: 0, total: 90)
        XCTAssertTrue(t.isIdle(at: now))

        c.start(id: t.id)
        now += 30
        c.tick()
        XCTAssertEqual(c.timer(slug: "stirfry", step: 0)!.remaining(at: now), 60, accuracy: 0.001)

        c.pause(id: t.id)
        now += 600   // paused: nothing moves
        XCTAssertEqual(c.timer(slug: "stirfry", step: 0)!.remaining(at: now), 60, accuracy: 0.001)

        c.start(id: t.id)
        now += 60
        XCTAssertTrue(c.timer(slug: "stirfry", step: 0)!.isDone(at: now))
    }

    func testABackgroundGapIsSettledOnTheNextTick() {
        // The app was suspended for 40 minutes; the braise did not wait for it.
        let c = makeCenter()
        let t = c.ensure(slug: "goulash", title: "Goulash", step: 4, total: 2400)
        c.start(id: t.id)
        now += 2400 + 5
        let finished = c.tick()
        XCTAssertEqual(finished.map(\.id), [t.id])
        XCTAssertEqual(c.tick(), [], "a completion is announced exactly once")
    }

    func testARestartedTimerFiresAgain() {
        let c = makeCenter()
        let t = c.ensure(slug: "a", title: "A", step: 0, total: 10)
        c.start(id: t.id)
        now += 11
        XCTAssertEqual(c.tick().count, 1)
        c.reset(id: t.id)
        XCTAssertTrue(c.timer(slug: "a", step: 0)!.isIdle(at: now))
        c.start(id: t.id)
        now += 11
        XCTAssertEqual(c.tick().count, 1)
    }

    func testPersistsAcrossLaunches() {
        let first = makeCenter()
        let t = first.ensure(slug: "goulash", title: "Goulash", step: 4, total: 2400)
        first.start(id: t.id)

        now += 600
        let second = makeCenter()
        let restored = second.timer(slug: "goulash", step: 4)
        XCTAssertNotNil(restored)
        XCTAssertEqual(restored!.remaining(at: now), 1800, accuracy: 0.001)
        XCTAssertEqual(restored!.title, "Goulash")
    }

    func testSchedulesAndCancelsSystemNotifications() {
        let c = makeCenter()
        let t = c.ensure(slug: "a", title: "A", step: 2, total: 300)
        c.start(id: t.id)
        XCTAssertEqual(spy.authorizations, 1)
        XCTAssertEqual(spy.scheduled.count, 1)
        XCTAssertEqual(spy.scheduled[0].0, t.id)
        XCTAssertEqual(spy.scheduled[0].1, now.addingTimeInterval(300))

        c.pause(id: t.id)
        XCTAssertEqual(spy.cancelled, [t.id])
        c.start(id: t.id)
        XCTAssertEqual(spy.scheduled.count, 2)
        c.remove(id: t.id)
        XCTAssertEqual(spy.cancelled.count, 2)
        XCTAssertNil(c.timer(slug: "a", step: 2))
    }

    func testActiveHidesIdleTimers() {
        let c = makeCenter()
        c.ensure(slug: "a", title: "A", step: 0, total: 60)                 // idle
        c.start(id: c.ensure(slug: "a", title: "A", step: 1, total: 60).id) // running
        c.start(id: c.ensure(slug: "a", title: "A", step: 2, total: 60).id)
        now += 10
        c.pause(id: CookTimer.id(slug: "a", step: 2))                       // paused mid-way
        c.start(id: c.ensure(slug: "a", title: "A", step: 3, total: 5).id)
        now += 10                                                           // finished
        c.tick()
        XCTAssertEqual(c.active(at: now).map(\.step), [1, 2, 3])
    }

    func testADifferentDurationReplacesTheTimer() {
        let c = makeCenter()
        c.start(id: c.ensure(slug: "a", title: "A", step: 0, total: 60).id)
        let t = c.ensure(slug: "a", title: "A", step: 0, total: 90)
        XCTAssertEqual(t.total, 90)
        XCTAssertNil(t.endAt)
        XCTAssertEqual(c.timers.count, 1)
    }

    // MARK: - The lock screen

    func testTheLockScreenFollowsTheTimerThroughItsWholeLife() {
        let c = makeCenter()
        let t = c.ensure(slug: "goulash", title: "Goulash", step: 3, stepCount: 5, total: 600)
        XCTAssertEqual(activity.calls, [], "creating a timer is not starting one")

        c.start(id: t.id)
        XCTAssertEqual(activity.calls, [.start(t.id)])

        now += 60
        c.pause(id: t.id)
        c.start(id: t.id)
        XCTAssertEqual(activity.calls, [.start(t.id), .update(t.id), .update(t.id)],
                       "a resume continues the banner it paused; it does not raise a second one")

        c.extend(id: t.id, by: 60)
        XCTAssertEqual(activity.calls.last, .update(t.id))

        now += 601
        XCTAssertEqual(c.tick().map(\.id), [t.id])
        XCTAssertEqual(activity.calls.last, .end(t.id, fired: true),
                       "a finished timer's banner lingers saying done")
    }

    func testDismissingAndResettingTakeTheBannerDownAtOnce() {
        let c = makeCenter()
        let t = c.ensure(slug: "a", title: "A", step: 0, total: 300)
        c.start(id: t.id)
        c.reset(id: t.id)
        XCTAssertEqual(activity.calls.last, .end(t.id, fired: false))

        c.start(id: t.id)
        c.remove(id: t.id)
        XCTAssertEqual(activity.calls.last, .end(t.id, fired: false))
    }

    func testAFinishedTimerGivenMoreTimeGetsAFreshBanner() {
        let c = makeCenter()
        let t = c.ensure(slug: "a", title: "A", step: 0, total: 10)
        c.start(id: t.id)
        now += 11
        c.tick()
        XCTAssertEqual(activity.calls.last, .end(t.id, fired: true))

        c.extend(id: t.id, by: 60)
        XCTAssertEqual(activity.calls.last, .start(t.id), "the old banner is gone; this is a new one")
        XCTAssertEqual(c.timer(id: t.id)!.remaining(at: now), 60, accuracy: 0.001)
        XCTAssertFalse(c.timer(id: t.id)!.fired, "it will announce itself again")
    }

    // MARK: - Extending

    func testExtendingARunningTimerMovesItsEndAndItsNotification() {
        let c = makeCenter()
        let t = c.ensure(slug: "goulash", title: "Goulash", step: 4, total: 2400)
        c.start(id: t.id)
        now += 400
        c.extend(id: t.id, by: 60)

        let extended = c.timer(id: t.id)!
        XCTAssertEqual(extended.remaining(at: now), 2060, accuracy: 0.001)
        XCTAssertEqual(extended.span, 2460, "the ring drains against the longer timer")
        XCTAssertEqual(extended.total, 2400, "the step's own duration is unchanged")
        XCTAssertEqual(spy.scheduled.last?.1, now.addingTimeInterval(2060),
                       "the notification follows, or it fires a minute early")
        XCTAssertEqual(spy.cancelled.last, t.id, "the old one is withdrawn first")
    }

    func testExtendingAPausedTimerHoldsMoreAndStaysPaused() {
        let c = makeCenter()
        let t = c.ensure(slug: "a", title: "A", step: 0, total: 300)
        c.start(id: t.id)
        now += 100
        c.pause(id: t.id)
        c.extend(id: t.id, by: 120)

        let paused = c.timer(id: t.id)!
        XCTAssertFalse(paused.isRunning)
        XCTAssertEqual(paused.remaining(at: now), 320, accuracy: 0.001)
        now += 1000
        XCTAssertEqual(c.timer(id: t.id)!.remaining(at: now), 320, accuracy: 0.001)
    }

    func testAnExtendedTimerIsNeverMistakenForAnUntouchedOne() {
        // `isIdle` used to be "paused with everything left", which an extension
        // satisfies — so a timer given a minute would vanish from the tray.
        let c = makeCenter()
        let t = c.ensure(slug: "a", title: "A", step: 0, total: 300)
        XCTAssertTrue(t.isIdle(at: now))
        c.extend(id: t.id, by: 60)
        XCTAssertFalse(c.timer(id: t.id)!.isIdle(at: now))
        XCTAssertEqual(c.active(at: now).map(\.id), [t.id])

        c.reset(id: t.id)
        XCTAssertEqual(c.timer(id: t.id)!.extended, 0)
        XCTAssertTrue(c.timer(id: t.id)!.isIdle(at: now), "a reset puts it back to untouched")
    }

    func testExtendingIgnoresNonsenseAndUnknownTimers() {
        let c = makeCenter()
        let t = c.ensure(slug: "a", title: "A", step: 0, total: 300)
        c.extend(id: t.id, by: 0)
        c.extend(id: t.id, by: -60)
        c.extend(id: "nothing#0", by: 60)
        XCTAssertEqual(c.timer(id: t.id)!.left, 300)
        XCTAssertEqual(activity.calls, [])
    }

    func testAStepThatKnowsHowLongTheRecipeIsTellsTheLockScreen() {
        let c = makeCenter()
        // An older build stored no step count; opening cook mode teaches it one
        // without replacing the running timer.
        let t = c.ensure(slug: "goulash", title: "Goulash", step: 3, total: 600)
        c.start(id: t.id)
        XCTAssertEqual(c.timer(id: t.id)?.stepCount, 0)
        let again = c.ensure(slug: "goulash", title: "Goulash", step: 3, stepCount: 5, total: 600)
        XCTAssertEqual(again.stepCount, 5)
        XCTAssertTrue(again.isRunning, "still the same timer")
    }

    func testATimerSavedByAnEarlierBuildStillDecodes() throws {
        // The shipped shape had no stepCount and no extended.
        let json = """
        [{"slug":"goulash","title":"Goulash","step":4,"total":2400,"left":2400,"fired":false}]
        """
        defaults.set(Data(json.utf8), forKey: TimerCenter.storageKey)
        let c = makeCenter()
        let t = try XCTUnwrap(c.timer(slug: "goulash", step: 4))
        XCTAssertEqual(t.stepCount, 0)
        XCTAssertEqual(t.extended, 0)
        XCTAssertEqual(t.span, 2400)
    }

    // MARK: - Adopting another device's timers

    private func line(step: Int, endAt: Date? = nil, left: TimeInterval = 0,
                      total: TimeInterval? = nil, slug: String = "goulash") -> TimerLine {
        TimerLine(id: CookTimer.id(slug: slug, step: step), slug: slug, title: "", step: step,
                  endAt: endAt, left: left, total: total)
    }

    func testAdoptingATimerThisDeviceHasNeverSeen() {
        let c = makeCenter()
        c.adopt([line(step: 3, endAt: now.addingTimeInterval(1800), total: 5400)], title: "Goulash")

        let adopted = c.timer(slug: "goulash", step: 3)
        XCTAssertEqual(adopted!.remaining(at: now), 1800, accuracy: 0.001)
        XCTAssertEqual(adopted?.total, 5400, "so the ring drains against the braise, not against what is left of it")
        XCTAssertEqual(adopted?.title, "Goulash", "the URL cannot carry a title; the recipe can")
        XCTAssertTrue(adopted!.isRunning)
        XCTAssertEqual(spy.scheduled.map(\.0), ["goulash#3"], "and it will be heard here too")
        XCTAssertEqual(activity.calls, [.start("goulash#3")])
    }

    func testAPausedTimerArrivesPausedMidWayNotUntouched() {
        let c = makeCenter()
        c.adopt([line(step: 1, left: 90, total: 600)], title: "Goulash")

        let adopted = c.timer(slug: "goulash", step: 1)
        XCTAssertFalse(adopted!.isRunning)
        XCTAssertEqual(adopted!.remaining(at: now), 90, accuracy: 0.001)
        XCTAssertFalse(adopted!.isIdle(at: now), "it belongs in the tray")
        XCTAssertTrue(spy.scheduled.isEmpty, "nothing is scheduled for a paused timer")
    }

    func testTheTimerThatEndsLaterWins() {
        let c = makeCenter()
        let mine = c.ensure(slug: "goulash", title: "Goulash", step: 3, total: 5400)
        c.start(id: mine.id)                       // ends at now + 5400

        // The other device is behind: adopting it would cut 20 minutes off a braise.
        c.adopt([line(step: 3, endAt: now.addingTimeInterval(4200))])
        XCTAssertEqual(c.timer(id: mine.id)!.remaining(at: now), 5400, accuracy: 0.001)

        // The other device is ahead: that is the timer to believe.
        c.adopt([line(step: 3, endAt: now.addingTimeInterval(6000))])
        XCTAssertEqual(c.timer(id: mine.id)!.remaining(at: now), 6000, accuracy: 0.001)
        XCTAssertEqual(spy.scheduled.last?.1, now.addingTimeInterval(6000),
                       "the notification follows the timer that won")
    }

    func testARunningTimerIsNotStoppedByAPausedOneArriving() {
        let c = makeCenter()
        let mine = c.ensure(slug: "goulash", title: "Goulash", step: 3, total: 600)
        c.start(id: mine.id)

        c.adopt([line(step: 3, left: 120)])
        XCTAssertTrue(c.timer(id: mine.id)!.isRunning, "the oven does not care that the phone was paused")
        XCTAssertEqual(c.timer(id: mine.id)!.remaining(at: now), 600, accuracy: 0.001)
    }

    func testAPausedTimerHereTakesTheArrivingOne() {
        let c = makeCenter()
        let mine = c.ensure(slug: "goulash", title: "Goulash", step: 3, total: 600)
        c.start(id: mine.id)
        now += 100
        c.pause(id: mine.id)                       // 500 left here

        c.adopt([line(step: 3, left: 250)])        // 250 left there
        XCTAssertEqual(c.timer(id: mine.id)!.remaining(at: now), 250, accuracy: 0.001,
                       "between two paused timers the arriving one is the hand-over")
        XCTAssertFalse(c.timer(id: mine.id)!.isRunning)
    }

    func testAdoptingIsWrittenOnceAndPublishesTheSnapshot() throws {
        let url = FileManager.default.temporaryDirectory
            .appendingPathComponent("adopt-snapshot-\(UUID().uuidString).json")
        defer { try? FileManager.default.removeItem(at: url) }
        let c = makeCenter(snapshotURL: url)

        c.adopt([line(step: 3, endAt: now.addingTimeInterval(600), total: 900),
                 line(step: 5, left: 90, total: 300)], title: "Goulash")
        let snap = try XCTUnwrap(WidgetSnapshot.read(from: url))
        XCTAssertEqual(snap.timers.map(\.step), [3, 5])
        XCTAssertEqual(snap.timers.first?.total, 900, "the widget's ring needs the length too")

        // Adopting the same thing again changes nothing, so nothing is rewritten.
        let before = WidgetSnapshot.read(from: url)
        c.adopt([line(step: 5, left: 90, total: 300)])
        XCTAssertEqual(WidgetSnapshot.read(from: url)?.timers, before?.timers)
    }

    func testTheLinesHandedOverAreTheOnesActuallyRunning() {
        let c = makeCenter()
        c.ensure(slug: "goulash", title: "Goulash", step: 0, total: 600)          // idle
        c.start(id: c.ensure(slug: "goulash", title: "Goulash", step: 1, total: 600).id)
        c.start(id: c.ensure(slug: "goulash", title: "Goulash", step: 2, total: 5).id)
        c.start(id: c.ensure(slug: "stirfry", title: "Stir-fry", step: 0, total: 600).id)
        now += 10
        c.tick()                                                                  // step 2 is done

        let lines = c.handoffLines(slug: "goulash")
        XCTAssertEqual(lines.map(\.step), [1], "not the idle one, not the finished one, not another recipe's")
        XCTAssertEqual(lines.first?.total, 600)
        XCTAssertEqual(lines.first?.endAt, c.timer(slug: "goulash", step: 1)?.endAt)
    }

    func testTimeStringRoundsUpSoTheDisplayNeverShowsZeroEarly() {
        XCTAssertEqual(CookTimerView.timeString(0), "0:00")
        XCTAssertEqual(CookTimerView.timeString(0.4), "0:01")
        XCTAssertEqual(CookTimerView.timeString(90), "1:30")
        XCTAssertEqual(CookTimerView.timeString(3661), "1:01:01")
    }
}

final class CookVoiceControlTests: XCTestCase {
    func testParsesTheKitchenVocabulary() {
        XCTAssertEqual(CookVoiceCommand.parse("okay next"), .next)
        XCTAssertEqual(CookVoiceCommand.parse("Next step"), .next)
        XCTAssertEqual(CookVoiceCommand.parse("go back"), .back)
        XCTAssertEqual(CookVoiceCommand.parse("say that again"), .repeatStep)
        XCTAssertEqual(CookVoiceCommand.parse("please start the timer"), .timerStart)
        XCTAssertEqual(CookVoiceCommand.parse("stop timer"), .timerPause)
        XCTAssertEqual(CookVoiceCommand.parse("reset timer"), .timerReset)
        XCTAssertNil(CookVoiceCommand.parse("how much paprika"))
        XCTAssertNil(CookVoiceCommand.parse(""))
    }

    func testAStreamFiresEachUtteranceOnce() {
        var stream = CookVoiceStream()
        XCTAssertNil(stream.commands(in: "ne"))
        XCTAssertEqual(stream.commands(in: "next"), .next)
        XCTAssertNil(stream.commands(in: "next"), "the same partial must not fire twice")
        XCTAssertNil(stream.commands(in: "next and then"), "words after a command are not a new command")
        XCTAssertEqual(stream.commands(in: "next and then back"), .back)
        // the recogniser restarted with a shorter transcript
        XCTAssertEqual(stream.commands(in: "next"), .next)
    }
}
