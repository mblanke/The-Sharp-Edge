import XCTest
@testable import TheSharpEdge

/// The file the widgets read. The widget process never sees the app's types, so the
/// JSON is the whole contract; a field that fails to round-trip is a widget that
/// silently shows "nothing planned" forever.
final class WidgetSnapshotTests: XCTestCase {
    private var url: URL!

    override func setUp() {
        super.setUp()
        url = FileManager.default.temporaryDirectory
            .appendingPathComponent("widget-snapshot-\(UUID().uuidString).json")
    }

    override func tearDown() {
        try? FileManager.default.removeItem(at: url)
        super.tearDown()
    }

    // Whole seconds: the file carries ISO-8601 dates, which have none.
    private let written = Date(timeIntervalSince1970: 1_700_000_000)
    private var sample: WidgetSnapshot {
        WidgetSnapshot(
            writtenAt: written,
            mode: "local",
            tonight: [PlanLine(slug: "goulash", title: "Goulash", meal: "dinner", date: "2026-09-17")],
            timers: [
                TimerLine(id: "goulash#4", slug: "goulash", title: "Goulash", step: 4,
                          endAt: written.addingTimeInterval(600), left: 600),
                TimerLine(id: "stirfry#0", slug: "stirfry", title: "Stir-fry", step: 0,
                          endAt: nil, left: 90),
            ])
    }

    func testRoundTripsThroughJSON() throws {
        let data = try WidgetSnapshot.encoder.encode(sample)
        let back = try WidgetSnapshot.decoder.decode(WidgetSnapshot.self, from: data)
        XCTAssertEqual(back, sample)
        XCTAssertNil(back.timers[1].endAt, "a paused timer stays paused")
    }

    func testWritesAndReadsTheFile() {
        XCTAssertTrue(WidgetSnapshot.write(sample, to: url))
        XCTAssertEqual(WidgetSnapshot.read(from: url), sample)
    }

    func testAMissingContainerReadsAsNothingAndWritesAsFalse() {
        XCTAssertNil(WidgetSnapshot.read(from: nil))
        XCTAssertFalse(WidgetSnapshot.write(sample, to: nil))
        XCTAssertFalse(WidgetSnapshot.update(at: nil) { $0.mode = "server" })
    }

    func testAMissingOrCorruptFileReadsAsNothing() throws {
        XCTAssertNil(WidgetSnapshot.read(from: url))
        try Data("not json".utf8).write(to: url)
        XCTAssertNil(WidgetSnapshot.read(from: url))
    }

    func testUpdateTouchesOneFieldAndKeepsTheOthers() {
        // The plan writes tonight; the timer store writes timers. Neither may erase
        // the other's field.
        XCTAssertTrue(WidgetSnapshot.update(at: url) { $0.tonight = sample.tonight })
        XCTAssertTrue(WidgetSnapshot.update(at: url) { $0.timers = sample.timers })
        let merged = WidgetSnapshot.read(from: url)
        XCTAssertEqual(merged?.tonight, sample.tonight)
        XCTAssertEqual(merged?.timers, sample.timers)
        XCTAssertFalse(WidgetSnapshot.update(at: url) { $0.timers = sample.timers },
                       "nothing changed, so nothing was written and no reload is due")
    }
}
