import XCTest
@testable import TheSharpEdge

/// The kitchen lists in local notebook mode (docs/next-version.md, slice 4).
final class KitchenTests: XCTestCase {
    private func local() -> LocalDataSource {
        LocalDataSource(store: LocalStore(directory: FileManager.default.temporaryDirectory
            .appendingPathComponent("kitchen-\(UUID().uuidString)")))
    }

    func testDeletingADinerMarksItAndSurvivesAReopen() async throws {
        let directory = FileManager.default.temporaryDirectory.appendingPathComponent("kitchen-\(UUID().uuidString)")
        let source = LocalDataSource(store: LocalStore(directory: directory))
        let sam = try await source.saveDiner(id: nil, DinerIn(name: "Sam", constraints: ["celiac", "not-a-thing"]))
        XCTAssertEqual(sam.constraints, ["celiac"], "unknown constraints are dropped, as the server does")
        try await source.deleteDiner(sam.id)

        let reopened = LocalDataSource(store: LocalStore(directory: directory))
        let live = try await reopened.diners()
        XCTAssertTrue(live.isEmpty)
        // The row is still on disk, marked — a later sync can merge a deletion, not a hole.
        let raw = await LocalStore(directory: directory).diners()
        XCTAssertEqual(raw.count, 1)
        XCTAssertNotNil(raw.first?.removedAt)
    }

    func testHouseholdBeforeGuestsThenByName() async throws {
        let source = local()
        _ = try await source.saveDiner(id: nil, DinerIn(name: "zoe", household: true))
        _ = try await source.saveDiner(id: nil, DinerIn(name: "Alex", household: false))
        _ = try await source.saveDiner(id: nil, DinerIn(name: "Ben", household: true))
        let names = try await source.diners().map(\.name)
        XCTAssertEqual(names, ["Ben", "zoe", "Alex"])
    }

    func testPantryMergesNamesAndARemovedItemComesBack() async throws {
        let source = local()
        var items = try await source.pantryAdd(["Eggs", "egg", "  butter "])
        XCTAssertEqual(items.map(\.name), ["butter", "Eggs"], "one item per merge key")
        try await source.pantryRemove(Pantry.key("eggs"))
        let afterRemove = try await source.pantry().map(\.name)
        XCTAssertEqual(afterRemove, ["butter"])
        items = try await source.pantryAdd(["eggs"])
        XCTAssertEqual(items.map(\.name), ["butter", "eggs"])
    }

    func testGearNeedsANameAndAKnownKind() async throws {
        let source = local()
        do {
            _ = try await source.saveGear(id: nil, GearIn(kind: "spaceship", name: "x"))
            XCTFail("an unknown kind must be refused")
        } catch {}
        let pot = try await source.saveGear(id: nil, GearIn(kind: "pot", name: "Stockpot", capacityMl: 8000))
        XCTAssertEqual(pot.asDomain.capacityMl, 8000)
        let names = try await source.gear().map(\.name)
        XCTAssertEqual(names, ["Stockpot"])
    }

    func testServerShapeDecodes() throws {
        let json = #"[{"id":"7c9e6679-7425-40de-944b-e07fc1f90ae7","kind":"pot","name":"Dutch oven","capacity_ml":5500,"width_mm":null,"depth_mm":null,"count":1,"gf_dedicated":true,"notes":null}]"#
        let gear = try JSONCoding.decoder.decode([Gear].self, from: Data(json.utf8))
        XCTAssertEqual(gear.first?.gfDedicated, true)
        XCTAssertNil(gear.first?.removedAt)
    }
}

/// The recipe page reads the kitchen (slice 4).
final class RecipeKitchenTests: XCTestCase {
    @MainActor
    func testASmallPotClampsTheStepperButNeverBelowTheRecipe() async throws {
        let source = SampleDataSource()
        let slug = try await source.listRecipes().first { !$0.noscale }!.slug
        let store = RecipeDetailStore()
        await store.load(source, slug: slug)
        let unclamped = store.maxYield
        XCTAssertEqual(unclamped, store.base * 4)

        let pot = try await source.saveGear(id: nil, GearIn(kind: "pot", name: "Tiny pot", capacityMl: 50))
        addTeardownBlock { try? await source.deleteGear(pot.id) }   // sample rows are static: never leak the pot
        await store.load(source, slug: slug)
        XCTAssertEqual(store.maxYield, store.base, "a 50 ml pot holds less than the recipe: stop at the recipe as written")
        XCTAssertNotNil(store.ceiling?.limiting)
    }

    @MainActor
    func testACeliacAtTheTableGetsAVerdict() async throws {
        let source = SampleDataSource()   // seeds one celiac household diner
        let slug = try await source.listRecipes().first { $0.category != "Reference" }!.slug
        let store = RecipeDetailStore()
        await store.load(source, slug: slug)
        XCTAssertNotNil(store.verdict, "a constraint at the table must produce an answer, never silence")
    }

    func testWhatCanIMakePutsTheFewestMissingFirst() async throws {
        let source = SampleDataSource()
        _ = try await source.pantryAdd(["salt"])
        addTeardownBlock { try? await source.pantryRemove(Pantry.key("salt")) }
        let ranked = try await source.whatCanIMake()
        XCTAssertFalse(ranked.isEmpty)
        XCTAssertEqual(ranked.map(\.missing), ranked.map(\.missing).sorted())
    }
}

/// Weights, baker's % and swaps on the recipe page (slice 4d).
final class RecipeDensityTests: XCTestCase {
    @MainActor
    func testACeliacTableIsNeverOfferedASwapItAvoids() async throws {
        let source = SampleDataSource()   // one celiac diner
        let store = RecipeDetailStore()
        await store.load(source, slug: try await source.listRecipes().first!.slug)
        let all = try XCTUnwrap(Substitutions.lookup("bread flour"))
        XCTAssertTrue(all.options.contains { $0.avoid.contains("celiac") }, "the test needs a gluten option to filter")
        let safe = try XCTUnwrap(store.swaps(for: "bread flour"))
        XCTAssertFalse(safe.options.contains { $0.avoid.contains("celiac") })
    }

    @MainActor
    func testGramsReplaceMeasuresTheTableCanWeigh() async throws {
        let source = SampleDataSource()
        let store = RecipeDetailStore()
        await store.load(source, slug: try await source.listRecipes().first!.slug)
        let before = store.scaledRows.map(\.display)
        store.weights = true
        let after = store.scaledRows
        XCTAssertEqual(after.count, before.count)
        for (row, old) in zip(after, before) where row.ingredient.amount == 0 {
            XCTAssertEqual(row.display, old, "to taste stays an em dash")
        }
    }
}

/// The slice 4 acceptance line, in local notebook mode: no server in the loop.
final class LocalKitchenAcceptanceTests: XCTestCase {
    private var directory: URL!
    private var store: LocalStore!
    private var source: LocalDataSource!

    override func setUp() async throws {
        directory = FileManager.default.temporaryDirectory.appendingPathComponent("accept-\(UUID().uuidString)")
        store = LocalStore(directory: directory)
        source = LocalDataSource(store: store)
        _ = try await source.createRecipe(RecipeCreate(
            slug: "stew", title: "Stew", category: "Soups & Stews", baseYield: 4, yieldWord: "servings",
            status: "active",
            ingredients: [Ingredient(amount: 2, unit: "lb", name: "beef chuck"),
                          Ingredient(amount: 4, unit: "cup", name: "beef broth")],
            steps: [Step(text: "Drain the beans."), Step(text: "Simmer.")], notes: []))
        // Needs arrive by import from a server; write them the way the import does.
        var r = try await store.recipe("stew")
        r.versions[0].equipment = [EquipmentNeed(kind: "tool", name: "colander", stepIndex: 0)]
        await store.save(r)
    }

    override func tearDown() async throws { try? FileManager.default.removeItem(at: directory) }

    @MainActor
    func testACeliacIsWarnedAboutASharedColanderAndNotAGFOne() async throws {
        _ = try await source.saveDiner(id: nil, DinerIn(name: "Sam", constraints: ["celiac"]))
        let colander = try await source.saveGear(id: nil, GearIn(kind: "tool", name: "colander"))
        // An edit on the iPad must not erase the needs: they are the warning's only input.
        _ = try await source.updateRecipe("stew", RecipeUpdate(
            ingredients: [Ingredient(amount: 2, unit: "lb", name: "beef chuck")],
            steps: [Step(text: "Drain the beans."), Step(text: "Simmer.")], notes: []))

        let page = RecipeDetailStore()
        await page.load(source, slug: "stew")
        XCTAssertEqual(page.sharedGear.map(\.name), ["colander"])
        XCTAssertEqual(page.sharedGear.first?.stepIndex, 0)

        var dedicated = GearIn(kind: "tool", name: "colander")
        dedicated.gfDedicated = true
        _ = try await source.saveGear(id: colander.id, dedicated)
        await page.load(source, slug: "stew")
        XCTAssertTrue(page.sharedGear.isEmpty)
    }

    @MainActor
    func testThePantryRanksItAndASmallPotClampsIt() async throws {
        _ = try await source.pantryAdd(["beef chuck"])
        let ranked = try await source.whatCanIMake()
        XCTAssertEqual(ranked.first?.slug, "stew")
        XCTAssertEqual(ranked.first?.missingNames, ["beef broth"])

        _ = try await source.saveGear(id: nil, GearIn(kind: "pot", name: "Milk pan", capacityMl: 500))
        let page = RecipeDetailStore()
        await page.load(source, slug: "stew")
        XCTAssertLessThan(try XCTUnwrap(page.ceiling?.maxFactor), 1, "a litre of broth does not fit 500 ml")
        XCTAssertEqual(page.maxYield, page.base, "never below the recipe as written")
    }

    @MainActor
    func testNoSwapsWhenTheTableCannotBeRead() async throws {
        let page = RecipeDetailStore()
        await page.load(source, slug: "stew")
        XCTAssertNotNil(page.swaps(for: "bread flour"))
        page.kitchenUnknown = true
        XCTAssertNil(page.swaps(for: "bread flour"), "an unfiltered list could offer a celiac wheat")
    }
}

/// Slice 5, in local notebook mode: the draft queue and the GF gate the server also runs.
final class LocalDraftGateTests: XCTestCase {
    private var directory: URL!
    private var source: LocalDataSource!

    override func setUp() async throws {
        directory = FileManager.default.temporaryDirectory.appendingPathComponent("drafts-\(UUID().uuidString)")
        source = LocalDataSource(store: LocalStore(directory: directory))
        _ = try await source.createRecipe(RecipeCreate(
            slug: "teriyaki", title: "Teriyaki", category: "Entrées", baseYield: 4, yieldWord: "servings",
            gf: true, status: "draft",
            ingredients: [Ingredient(amount: 2, unit: "tbsp", name: "soy sauce")],
            steps: [Step(text: "Simmer.")], notes: []))
    }

    override func tearDown() async throws { try? FileManager.default.removeItem(at: directory) }

    private func goingLive(_ name: String, gf: Bool = true) -> RecipeUpdate {
        RecipeUpdate(gf: gf, status: "active", ingredients: [Ingredient(amount: 2, unit: "tbsp", name: name)],
                     steps: [Step(text: "Simmer.")], notes: [])
    }

    func testTheQueueCountsHiddenGluten() async throws {
        let drafts = try await source.drafts()
        XCTAssertEqual(drafts.map(\.slug), ["teriyaki"])
        XCTAssertEqual(drafts.first?.gfRisks, 1)
        let live = try await source.listRecipes()
        XCTAssertFalse(live.contains { $0.slug == "teriyaki" }, "drafts stay out of the index")
    }

    func testAGFDraftWithHiddenGlutenCannotGoLive() async throws {
        do {
            _ = try await source.updateRecipe("teriyaki", goingLive("soy sauce"))
            XCTFail("the gate let a flagged GF draft go live")
        } catch let APIError.server(status, detail) {
            XCTAssertEqual(status, 422)
            XCTAssertTrue(detail?.contains("soy sauce") == true)
        }
        let still = try await source.recipe("teriyaki")
        XCTAssertEqual(still.status, "draft", "nothing written")

        let fixed = try await source.updateRecipe("teriyaki", goingLive("gluten-free tamari"))
        XCTAssertEqual(fixed.status, "active")
    }

    func testNoRouteAroundTheGate() async throws {
        // untag, go live, retag
        _ = try await source.updateRecipe("teriyaki", goingLive("soy sauce", gf: false))
        await assertGated { _ = try await self.source.updateRecipe("teriyaki", self.goingLive("soy sauce")) }
        // straight to live on create
        await assertGated {
            _ = try await self.source.createRecipe(RecipeCreate(
                slug: "glaze", title: "Glaze", gf: true, status: "active",
                ingredients: [Ingredient(amount: 2, unit: "tbsp", name: "soy sauce")]))
        }
    }

    func testALiveGFRecipeStillEditsFreely() async throws {
        _ = try await source.updateRecipe("teriyaki", goingLive("gluten-free tamari"))
        let edited = try await source.updateRecipe("teriyaki", goingLive("soy sauce"))
        XCTAssertEqual(edited.status, "active")
    }

    private func assertGated(_ body: () async throws -> Void, line: UInt = #line) async {
        do { try await body(); XCTFail("the GF gate let it through", line: line) }
        catch let APIError.server(status, _) { XCTAssertEqual(status, 422, line: line) }
        catch { XCTFail("unexpected \(error)", line: line) }
    }
}
