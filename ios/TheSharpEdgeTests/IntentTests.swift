import XCTest
@testable import TheSharpEdge

/// What Siri and Shortcuts can do to the notebook. Every intent runs against a
/// scratch timer store, a scratch defaults suite and the sample notebook, so a phrase
/// under test never starts a real timer or writes the real shopping list.
@MainActor
final class IntentTests: XCTestCase {
    private var defaults: UserDefaults!
    private var suiteName: String!
    private var timers: TimerCenter!
    private var source: SampleDataSource!
    /// A notebook with nothing in it — the Shortcuts process with no server to ask.
    private var emptyNotebook: URL!

    override func setUp() {
        super.setUp()
        suiteName = "IntentTests.\(UUID().uuidString)"
        defaults = UserDefaults(suiteName: suiteName)!
        defaults.removePersistentDomain(forName: suiteName)
        timers = TimerCenter(clock: { Date(timeIntervalSince1970: 1_000_000) },
                             defaults: defaults, legacy: defaults,
                             notifier: SilentNotifier(), snapshotURL: nil, ticking: false)
        source = SampleDataSource()
        emptyNotebook = FileManager.default.temporaryDirectory
            .appendingPathComponent("intent-notebook-\(UUID().uuidString)", isDirectory: true)
        let sample = source!
        IntentContext.defaults = defaults
        IntentContext.makeDataSource = { sample }
        TimerCenter.forTesting = timers
    }

    override func tearDown() {
        IntentContext.reset()
        defaults.removePersistentDomain(forName: suiteName)
        try? FileManager.default.removeItem(at: emptyNotebook)
        super.tearDown()
    }

    private struct SilentNotifier: TimerNotifier {
        func requestAuthorization() {}
        func schedule(_ timer: CookTimer, at fireDate: Date) {}
        func cancel(id: String) {}
    }

    // MARK: - Finding a recipe by what somebody said

    func testTheQueryFindsRecipesByTitleAndCategory() async throws {
        let query = RecipeQuery()
        let byTitle = try await query.entities(matching: "goulash")
        XCTAssertEqual(byTitle.map(\.id), ["goulash"])

        let byCategory = try await query.entities(matching: "salads")
        XCTAssertTrue(byCategory.contains { $0.id == "watermelon-feta" })
        XCTAssertFalse(byCategory.contains { $0.id == "goulash" })

        let nothing = try await query.entities(matching: "unicorn")
        XCTAssertEqual(nothing.map(\.id), [])
    }

    func testMatchingFoldsAccentsAndCase() async throws {
        // "Celeriac Purée" — spoken and typed titles rarely carry the accent.
        let hits = try await RecipeQuery().entities(matching: "PUREE")
        XCTAssertEqual(hits.map(\.id), ["celeriac-puree"])
    }

    func testEntitiesByIdentifierRoundTripThroughTheSlug() async throws {
        let entities = try await RecipeQuery().entities(for: ["goulash", "pancakes"])
        XCTAssertEqual(Set(entities.map(\.id)), ["goulash", "pancakes"])
        XCTAssertEqual(entities.first { $0.id == "goulash" }?.title,
                       "Gluten-Free Hungarian Beef Goulash")
    }

    func testASlugTheNotebookNoLongerListsStillResolvesFromTheCache() async throws {
        // A shortcut built a year ago names a recipe that has since been archived.
        // Dropping it silently would leave the shortcut broken with no explanation.
        RecentCards.write([RecipeCard(slug: "gurkensalat", title: "Gurkensalat", category: "Salads",
                                      meta: nil, baseYield: 4, yieldWord: "servings",
                                      gf: true, noscale: false, status: "archived")],
                          to: defaults)
        let entities = try await RecipeQuery().entities(for: ["gurkensalat"])
        XCTAssertEqual(entities.map(\.title), ["Gurkensalat"])
    }

    func testSuggestionsComeFromTheCacheSoThePickerWorksWithTheAppClosed() async throws {
        let cards = try await source.listRecipes()
        RecentCards.write(cards, to: defaults)
        // No notebook to read: this is the Shortcuts process, with no server reachable.
        let empty = LocalDataSource(store: LocalStore(directory: emptyNotebook))
        IntentContext.makeDataSource = { empty }

        let suggested = try await RecipeQuery().suggestedEntities()
        XCTAssertEqual(suggested.map(\.id), cards.map(\.slug))
    }

    func testTheCachedListIsTitlesAndCategoriesOnly() throws {
        // The on-device caches stay free of recipe bodies: a server-mode list can hold
        // recipes drafted from copyrighted books (CLAUDE.md §1).
        RecentCards.write(SampleData.cards, to: defaults)
        let raw = try XCTUnwrap(defaults.data(forKey: RecentCards.key))
        let text = String(decoding: raw, as: UTF8.self)
        XCTAssertTrue(text.contains("Goulash"))
        XCTAssertFalse(text.lowercased().contains("paprika"), "no ingredients in the cache")
        XCTAssertFalse(text.lowercased().contains("simmer"), "no method in the cache")
    }

    // MARK: - Opening a recipe

    func testOpeningARecipeLeavesARouteForTheApp() async throws {
        let intent = OpenRecipeIntent(recipe: RecipeEntity(id: "goulash", title: "Goulash",
                                                           category: "Soups & Stews"))
        _ = try await intent.perform()
        XCTAssertEqual(defaults.string(forKey: PendingRoute.key), "sharpedge://r/goulash")

        XCTAssertEqual(PendingRoute.take(from: defaults), .recipe("goulash"))
        XCTAssertNil(PendingRoute.take(from: defaults),
                     "consumed, or every app switch would yank the cook back to it")
    }

    func testAPendingRouteThatThisBuildCannotParseIsDiscarded() {
        defaults.set("sharpedge://sous-vide/goulash", forKey: PendingRoute.key)
        XCTAssertNil(PendingRoute.take(from: defaults))
        XCTAssertNil(defaults.string(forKey: PendingRoute.key), "and not left to try again forever")
    }

    // MARK: - Timers

    func testStartingAnAdHocTimerRunsItInPlace() async throws {
        _ = try await StartTimerIntent(minutes: 12, label: "rice").perform()

        let running = timers.active()
        XCTAssertEqual(running.count, 1)
        XCTAssertEqual(running.first?.slug, StartTimerIntent.adhocSlug)
        XCTAssertEqual(running.first?.title, "rice")
        XCTAssertEqual(running.first?.total, 720)
        XCTAssertTrue(running.first!.isRunning)
    }

    func testEachAdHocTimerGetsItsOwnIdSoTwoCanRunAtOnce() async throws {
        _ = try await StartTimerIntent(minutes: 3, label: "eggs").perform()
        _ = try await StartTimerIntent(minutes: 10, label: "pasta").perform()

        XCTAssertEqual(timers.active().count, 2, "the second must not replace the first")
        XCTAssertEqual(Set(timers.active().map(\.id)).count, 2)
        XCTAssertEqual(Set(timers.active().map(\.title)), ["eggs", "pasta"])
    }

    func testAnUnnamedTimerIsStillATimer() async throws {
        _ = try await StartTimerIntent(minutes: 1).perform()
        XCTAssertEqual(timers.active().first?.title, "Timer")
    }

    func testTheSpokenAnswerSaysWhatWasStarted() {
        XCTAssertEqual(IntentPhrase.startedTimer(minutes: 12, label: "rice"),
                       "Started a 12-minute timer for rice.")
        XCTAssertEqual(IntentPhrase.startedTimer(minutes: 1, label: nil),
                       "Started a 1-minute timer.")
        XCTAssertEqual(IntentPhrase.startedTimer(minutes: 10, label: "   "),
                       "Started a 10-minute timer.")
    }

    func testAStepTimerTakesTheRecipesOwnDuration() async throws {
        let goulash = RecipeEntity(id: "goulash", title: "Goulash", category: "Soups & Stews")
        _ = try await StartRecipeStepTimerIntent(recipe: goulash, step: 4).perform()

        // Step 4 as a cook reads it is index 3 — the hour-and-a-half simmer.
        let timer = try XCTUnwrap(timers.timer(slug: "goulash", step: 3))
        XCTAssertEqual(timer.total, 5400)
        XCTAssertEqual(timer.stepCount, 5, "so the lock screen can say step 4 of 5")
        XCTAssertTrue(timer.isRunning)
    }

    func testAStepWithNoTimerSaysSoRatherThanStartingNothing() async throws {
        let goulash = RecipeEntity(id: "goulash", title: "Goulash", category: "Soups & Stews")
        _ = try await StartRecipeStepTimerIntent(recipe: goulash, step: 2).perform()
        XCTAssertEqual(timers.active(), [])
        XCTAssertEqual(IntentPhrase.noTimerOnStep(title: "Goulash", step: 2),
                       "Step 2 of Goulash has no timer.")

        // And a step number past the end of the recipe is the same answer, not a crash.
        _ = try await StartRecipeStepTimerIntent(recipe: goulash, step: 99).perform()
        XCTAssertEqual(timers.active(), [])
    }

    func testDurationsAreSpokenNotSetOnAClockFace() {
        XCTAssertEqual(TimerFormat.spoken(5400), "1 hour 30 minutes")
        XCTAssertEqual(TimerFormat.spoken(480), "8 minutes")
        XCTAssertEqual(TimerFormat.spoken(90), "1 minute 30 seconds")
        XCTAssertEqual(TimerFormat.spoken(3600), "1 hour")
        XCTAssertEqual(TimerFormat.spoken(45), "45 seconds")
    }

    // MARK: - The shopping list

    func testAddingToTheListGoesThroughTheSameMergeTheButtonUses() async throws {
        let goulash = RecipeEntity(id: "goulash", title: "Goulash", category: "Soups & Stews")

        // As written: the recipe's own 6 servings.
        try await source.clearShopping(checkedOnly: false)
        _ = try await AddToShoppingIntent(recipe: goulash).perform()
        let asWritten = try await source.shoppingList()
        XCTAssertFalse(asWritten.isEmpty)
        let beef = try XCTUnwrap(asWritten.first { $0.name.contains("beef") })

        // Twice the servings, twice the beef — through the shared arithmetic, not
        // through anything this intent does itself.
        try await source.clearShopping(checkedOnly: false)
        _ = try await AddToShoppingIntent(recipe: goulash, servings: 12).perform()
        let doubled = try await source.shoppingList()
        let moreBeef = try XCTUnwrap(doubled.first { $0.name.contains("beef") })
        XCTAssertEqual(moreBeef.amount, beef.amount * 2, accuracy: 0.001)
        XCTAssertEqual(moreBeef.unit, beef.unit)
        XCTAssertFalse(moreBeef.display.isEmpty)

        XCTAssertEqual(IntentPhrase.addedToList(title: "Goulash", lines: doubled.count),
                       "Added Goulash. The list has \(doubled.count) lines.")
        XCTAssertEqual(IntentPhrase.addedToList(title: "Goulash", lines: 1),
                       "Added Goulash. The list has 1 line.")
    }
}
