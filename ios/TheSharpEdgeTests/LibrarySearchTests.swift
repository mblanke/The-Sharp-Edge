import XCTest
@testable import TheSharpEdge

/// Two-stage library search (docs/next-version.md, slice 3).
final class LibrarySearchTests: XCTestCase {
    func testFastStageAsksTheServerToSkipRerank() throws {
        let endpoints = Endpoints(base: URL(string: "http://atlas.test")!)
        let fast = try XCTUnwrap(endpoints.search(q: "beurre blanc", topK: 20, fast: true))
        let full = try XCTUnwrap(endpoints.search(q: "beurre blanc", topK: 20))
        XCTAssertTrue(fast.absoluteString.contains("fast=true"))
        XCTAssertFalse(full.absoluteString.contains("fast"))
    }

    @MainActor
    func testSearchEndsOnTheFinalResultNotRefining() async {
        let store = LibraryStore()
        store.query = "beurre blanc"
        await store.search(SampleDataSource())
        XCTAssertFalse(store.isRefining)
        XCTAssertFalse(store.isSearching)
        XCTAssertFalse(store.groups.isEmpty)
    }

    @MainActor
    func testLocalNotebookStillReportsThatSearchNeedsAServer() async {
        // The fast stage fails silently; the full stage's error must still reach the cook.
        let store = LibraryStore()
        store.query = "beurre blanc"
        await store.search(LocalDataSource(store: LocalStore(directory: FileManager.default.temporaryDirectory
            .appendingPathComponent("library-search-\(UUID().uuidString)"))))
        XCTAssertNotNil(store.searchError)
        XCTAssertFalse(store.isRefining)
    }
}
