import SwiftUI
import XCTest
@testable import TheSharpEdge

/// `shared/design/motion.json` is the design language's machine-readable half, and
/// `Motion` is the Swift copy of it — a build cannot read the JSON, so the numbers are
/// typed twice and this is what keeps them the same. Read from the source tree via
/// `#filePath`, like the parity fixtures, so it runs on the simulator.
///
/// A verb added to the JSON and not to Swift fails here, and so does one added to
/// Swift and not to the JSON: drift in either direction is the thing being caught.
final class MotionParityTests: XCTestCase {

    private struct Reduced: Decodable {
        let duration_ms: Double?
        let distance_px: Double?
        let stagger_ms: Double?
    }

    private struct Verb: Decodable {
        let use: String
        let duration_ms: Double
        let easing: String
        let distance_px: Double?
        let stagger_ms: Double?
        let warn_last_s: Double?
        let pulses: Int?
        let reduced: Reduced
    }

    private struct File: Decodable {
        let version: Int
        let verbs: [String: Verb]
    }

    private func load() throws -> File {
        let url = URL(fileURLWithPath: #filePath)     // …/ios/TheSharpEdgeTests/…
            .deletingLastPathComponent()
            .deletingLastPathComponent()             // …/ios
            .deletingLastPathComponent()             // repo root
            .appendingPathComponent("shared/design/motion.json")
        guard FileManager.default.fileExists(atPath: url.path) else {
            throw XCTSkip("motion.json not found at \(url.path) — run on a simulator, not a device")
        }
        return try JSONDecoder().decode(File.self, from: Data(contentsOf: url))
    }

    func testTheSixVerbsAreTheSixVerbs() throws {
        let file = try load()
        XCTAssertEqual(file.version, 1, "this test understands version 1")
        XCTAssertEqual(Set(file.verbs.keys), Set(Motion.verbs.keys),
                       "a verb exists on one side only — nothing else may animate")
        XCTAssertEqual(Motion.verbs.count, 6)
    }

    func testEveryDurationDistanceAndStaggerMatches() throws {
        for (name, json) in try load().verbs {
            let swift = try XCTUnwrap(Motion.verbs[name], name)
            XCTAssertEqual(swift.durationMS, json.duration_ms, "\(name) duration")
            XCTAssertEqual(swift.distancePX, json.distance_px ?? 0, "\(name) distance")
            XCTAssertEqual(swift.staggerMS, json.stagger_ms ?? 0, "\(name) stagger")
            XCTAssertEqual(swift.easing.css, json.easing, "\(name) easing")
        }
    }

    func testEveryReducedFormMatches() throws {
        for (name, json) in try load().verbs {
            let swift = try XCTUnwrap(Motion.verbs[name], name)
            // A reduced entry that omits a number keeps the full one — the JSON says
            // so by omission (ripple keeps its 450 ms flash, which is information).
            XCTAssertEqual(swift.reducedDurationMS, json.reduced.duration_ms ?? json.duration_ms,
                           "\(name) reduced duration")
            XCTAssertEqual(swift.reducedDistancePX, json.reduced.distance_px ?? json.distance_px ?? 0,
                           "\(name) reduced distance")
            XCTAssertEqual(swift.reducedStaggerMS, json.reduced.stagger_ms ?? json.stagger_ms ?? 0,
                           "\(name) reduced stagger")
        }
    }

    func testTheRingsOwnNumbersMatchToo() throws {
        let ring = try XCTUnwrap(try load().verbs["ring"])
        XCTAssertEqual(Motion.ringWarnSeconds, ring.warn_last_s)
        XCTAssertEqual(Motion.ringPulses, ring.pulses)
        // The threshold the ring actually draws with, not a second copy of it.
        XCTAssertEqual(TimerRing.lastMinute, Motion.ringWarnSeconds)
        XCTAssertTrue(TimerRing.isUrgent(remaining: Motion.ringWarnSeconds, done: false))
        XCTAssertFalse(TimerRing.isUrgent(remaining: Motion.ringWarnSeconds + 1, done: false))
    }

    func testTheCurveIsSpelledTheWayTheJSONSpellsIt() throws {
        let slide = try XCTUnwrap(try load().verbs["slide"])
        XCTAssertEqual(slide.easing, "cubic-bezier(0.2, 0.8, 0.2, 1)")
        XCTAssertEqual(Motion.slide.easing, .curve(0.2, 0.8, 0.2, 1))
        XCTAssertEqual(Motion.slide.easing.css, slide.easing)
    }

    func testTheStaggerIsPerRowAndNeverNegative() {
        // 20 ms apart, in the order the list is read.
        XCTAssertEqual(Motion.ripple.stagger, 0.02, accuracy: 0.0001)
        XCTAssertEqual(Motion.ripple.animation(index: 0), Motion.ripple.animation.delay(0))
        // A row index that should not happen must not delay by a negative amount.
        XCTAssertEqual(Motion.ripple.animation(index: -3), Motion.ripple.animation.delay(0))
    }

    func testTheAdvanceTransitionFollowsTheSwipe() {
        // Direction only changes which way it slides, so the numbers are what can be
        // asserted; the rest is SwiftUI's.
        XCTAssertEqual(Motion.advance.distancePX, 24)
        XCTAssertEqual(Motion.advance.reducedDistancePX, 0, "reduced motion crossfades in place")
        _ = Motion.advanceTransition(direction: 1)
        _ = Motion.advanceTransition(direction: -1)
    }
}

/// The tile the app draws is the tile the SVG draws: same grid, same four-fold
/// symmetry, same variants.
final class TileViewTests: XCTestCase {

    private func svg() throws -> String {
        let url = URL(fileURLWithPath: #filePath)
            .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
            .appendingPathComponent("shared/design/tile.svg")
        return try String(contentsOf: url, encoding: .utf8)
    }

    func testTheMotifIsDrawnOnTheSVGsOwnGrid() throws {
        XCTAssertTrue(try svg().contains("viewBox=\"0 0 120 120\""))
        XCTAssertEqual(TileMotif.side, 120)
    }

    func testEveryPathInTheSVGIsInTheSwift() throws {
        // The numbers, not the notation: if a path in the SVG moves, the Swift that
        // reproduces it has to move with it.
        let text = try svg()
        for fragment in ["M0 0H14A14 14 0 0 1 0 14Z",          // corner fleuron
                         "M0 21A21 21 0 0 0 21 0",              // its thin arc
                         "M60 5L64.5 12L60 19L55.5 12Z",        // mid-edge bud
                         "M60 60C54 52 53 40 60 30C67 40 66 52 60 60Z",   // axis petal
                         "M60 60C50 56 44 50 40 40C50 44 56 50 60 60Z"] { // diagonal petal
            XCTAssertTrue(text.contains(fragment), "tile.svg no longer contains \(fragment)")
        }
    }

    func testTheQuadrantIsRotatedFourTimesAboutTheCentre() {
        // The centre is a fixed point of every quarter turn — that is what "about the
        // centre" means, and it is what makes the four quadrants meet there.
        for quarter in 0..<4 {
            let centre = CGPoint(x: 60, y: 60).applying(TileFills.rotation(quarter: quarter, scale: 1))
            XCTAssertEqual(centre.x, 60, accuracy: 0.0001, "quarter \(quarter)")
            XCTAssertEqual(centre.y, 60, accuracy: 0.0001, "quarter \(quarter)")
        }

        // A quarter turn walks the top-left corner around the tile's four corners and
        // back: the motif is four-fold symmetric, so the corner fleurons meet as
        // rosettes when tiles sit edge to edge.
        let quarter = TileFills.rotation(quarter: 1, scale: 1)
        var corner = CGPoint.zero
        var visited: [CGPoint] = []
        for _ in 0..<4 {
            corner = corner.applying(quarter)
            visited.append(corner)
        }
        XCTAssertEqual(visited[0].x, 120, accuracy: 0.0001)
        XCTAssertEqual(visited[0].y, 0, accuracy: 0.0001)
        XCTAssertEqual(visited[3].x, 0, accuracy: 0.0001, "back where it started")
        XCTAssertEqual(visited[3].y, 0, accuracy: 0.0001)
    }

    func testThePathCoversTheWholeTileAndNothingOutsideIt() {
        let box = TileFills().path(in: CGRect(x: 0, y: 0, width: 120, height: 120)).boundingRect
        XCTAssertGreaterThanOrEqual(box.minX, -0.001)
        XCTAssertGreaterThanOrEqual(box.minY, -0.001)
        XCTAssertLessThanOrEqual(box.maxX, 120.001)
        XCTAssertLessThanOrEqual(box.maxY, 120.001)
        XCTAssertGreaterThan(box.width, 100, "the motif reaches the edges")
    }

    func testItScalesWithTheFrameItIsGiven() {
        let small = TileFills().path(in: CGRect(x: 0, y: 0, width: 60, height: 60)).boundingRect
        let large = TileFills().path(in: CGRect(x: 0, y: 0, width: 120, height: 120)).boundingRect
        XCTAssertEqual(large.width, small.width * 2, accuracy: 0.01)
    }

    func testTheVariantAViewDrawsIsTheOneTheSlugPicks() {
        // The seed is pinned by shared/fixtures/tile.tileSeed.json (TileParityTests);
        // this is the wiring from it to the view.
        for slug in ["goulash", "pancakes", "gf-reference", "mango-salsa"] {
            let variant = Tile.variant(slug)
            let view = TileView(slug: slug)
            XCTAssertEqual(view.rotation, Double(variant.rotate), slug)
            XCTAssertEqual(view.scale, variant.scale, slug)
        }
    }
}
